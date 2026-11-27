# Scout production database backup and rollback rehearsal

Status: the command mechanics were rehearsed locally against a disposable
PostgreSQL 16 instance. This document is a template, not production
authorization. The production Compose overlay is missing, so the app-side
database cutover command is intentionally not guessed here.

## Pre-deploy custom-format backup

Run from the database host. Set `DB_CONTAINER`, `PGUSER`, `PGDATABASE`, and
`BACKUP_FILE` from the approved deployment configuration; do not put their
secret values in shell history or this repository. Store the artifact on
encrypted, access-controlled storage with enough free space.

```bash
set -euo pipefail
umask 077
: "${DB_CONTAINER:?required}"
: "${PGUSER:?required}"
: "${PGDATABASE:?required}"
: "${BACKUP_FILE:?required}"

docker exec "$DB_CONTAINER" pg_dump \
  --username "$PGUSER" --dbname "$PGDATABASE" \
  --format=custom --no-owner --no-privileges \
  > "$BACKUP_FILE"
test -s "$BACKUP_FILE"
docker exec -i "$DB_CONTAINER" pg_restore --list < "$BACKUP_FILE" >/dev/null
sha256sum "$BACKUP_FILE" > "$BACKUP_FILE.sha256"
sha256sum --check "$BACKUP_FILE.sha256"
```

Keep the previous backend/frontend image IDs and the exact environment/config
revision alongside the backup. Do not start the migration unless the dump is
non-empty, its archive listing succeeds, and its checksum verifies.

## Rollback: restore to a clean sibling database, then cut over

`0084` has no downgrade. Restore the pre-deploy archive into a newly created
database; validate it before changing any app connection. Example variables
below are placeholders, not observed production values:

```bash
set -euo pipefail
: "${DB_CONTAINER:?required}"
: "${PGUSER:?required}"
: "${ROLLBACK_DB:?required; must be a new database name}"
: "${BACKUP_FILE:?required}"

docker exec "$DB_CONTAINER" createdb --username "$PGUSER" "$ROLLBACK_DB"
docker exec -i "$DB_CONTAINER" pg_restore \
  --clean --if-exists --no-owner --no-privileges --exit-on-error \
  --username "$PGUSER" --dbname "$ROLLBACK_DB" \
  < "$BACKUP_FILE"
```

Verify the restored revision, representative schema inventory, and an
application read-only health check against the sibling database. Then, under
the approved maintenance/cutover procedure, point the previously approved
backend configuration at that database and use the prior backend/frontend
image IDs. Keep the upgraded database intact and isolated until the rollback
is accepted; do not delete either database as part of the initial cutover.

The existing production overlay that supplies the app database configuration
is missing. Therefore the actual connection-switch operation, container
restart order, and rollback smoke check are **not** yet a runnable production
procedure.

## Why not restore over the upgraded database?

On the local production-schema rehearsal, `pg_restore --clean --if-exists`
against the *same upgraded database* failed while dropping `workspaces_pkey`,
because the newly added `yachts_workspace_id_fkey` depended on it. The command
was not atomic and must not be treated as a successful rollback. A custom dump
cannot drop objects that did not exist when the archive was created, and
`--clean` is not a schema-wide reset. The clean-sibling restore succeeded and
returned the verified `0083_core_vision_memory` marker plus the synthetic
pre-migration marker, without the eight `0084`-created Yacht tables.

This rehearsal used schema-only production DDL plus synthetic local data; it
did not contain or inspect production rows. No production backup, restore,
migration, or connection cutover was performed.

## Full backup rollback rehearsal — 2026-11-27 (isolated VPS Docker network)

The existing verified custom-format backup was replayed only into temporary
containers on an internal Docker network (`scout-rollback-rehearsal-20261127091108-net`).
The production PostgreSQL container was used only to validate the archive
listing; the archive bytes were streamed into the temporary PostgreSQL 16
container. No production database connection was configured in either app
container. Candidate and previous backends used newly generated temporary
credentials, `APP_MODE=DRY_RUN`, `PUBLICATION_MODE=DRY_RUN`, disabled Telegram
send/connect/discovery/history/live-read, disabled OpenAI, and
`HUNTER_OUTBOUND_DISABLED=true`. No ports were published.

Evidence: backup SHA-256 remained
`46e5a81e32702508f690e6eef792174ac82b3e7c06b1fbea4dd9bc7acb6ad2dc`
(153,987,398 bytes); restored pre-migration clone reported revision
`0083_core_vision_memory` and 153 public base tables. Candidate backend image
`sha256:9ae22d722411d8a76778c1996b00df678dbc0d7eddf396c0e73fe88fa2535fa6`
ran `alembic upgrade head` in 4.7 seconds; the restored clone then reported
`0084_reconcile_prod_schema` and 161 public base tables. Candidate `/ready`
returned HTTP 200 against that migrated clone and isolated Redis.

For rollback rehearsal, the same archive was restored into a separate clean
`scout_rollback` database in 44.7 seconds. It reported
`0083_core_vision_memory` and 153 public base tables. Previous backend image
`sha256:91dd1de400474ade6c8430e09b198c89e150be847452488322c63dd61fca78a5`
then returned HTTP 200 from `/ready` against that sibling DB. Total rehearsal
time, including two restores, migration, app checks and cleanup, was 108.3
seconds. Thus 44.7 seconds is the measured archive-to-restored-DB time for the
rollback sibling; end-to-end production cutover RTO was **not measured**.

The temporary PostgreSQL, Redis and backend containers, uniquely labeled
volume/network, and mode-0600 temporary environment files were removed by
exact names and verified absent. The original backup was retained. No
production container, database, file, migration, or connection was changed.
This proves archive restore plus previous-backend readiness in isolation; it
does not rehearse switching the production service configuration.

Reproduction command shape (use fresh unique names and a newly generated
mode-0600 env file; never reuse production credentials):

```bash
docker network create --internal "$NET"
docker volume create "$VOL"
docker run -d --name "$PG_CONTAINER" --network "$NET" --env-file "$DB_ENV_FILE" \
  -v "$VOL:/var/lib/postgresql/data" "$POSTGRES_16_IMAGE_ID"
docker exec "$PG_CONTAINER" createdb -U "$TEST_PGUSER" scout_candidate
docker exec -i "$PG_CONTAINER" sh -c \
  'PGPASSWORD="$POSTGRES_PASSWORD" pg_restore --no-owner --no-privileges --exit-on-error -U "$POSTGRES_USER" -d scout_candidate' \
  < "$BACKUP_FILE"
docker run --rm --network "$NET" --env-file "$SAFE_APP_ENV_FILE" \
  "$CANDIDATE_BACKEND_IMAGE_ID" alembic upgrade head
# Start isolated Redis and candidate API (do not publish ports). The app env
# must point DATABASE_URL at scout_candidate and REDIS_URL at this Redis;
# also set fresh >=32-char auth secrets and the outbound-disabled flags listed
# above. /ready returns only readiness, not application rows.
docker run -d --name "$REDIS_CONTAINER" --network "$NET" \
  "$REDIS_IMAGE_ID" redis-server --save "" --appendonly no
docker run -d --name "$CANDIDATE_API" --network "$NET" \
  --env-file "$SAFE_APP_ENV_FILE" "$CANDIDATE_BACKEND_IMAGE_ID"
docker exec "$CANDIDATE_API" python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/ready').status)"
# Check alembic_version and public-table count without selecting business rows.
docker exec "$PG_CONTAINER" createdb -U "$TEST_PGUSER" scout_rollback
docker exec -i "$PG_CONTAINER" sh -c \
  'PGPASSWORD="$POSTGRES_PASSWORD" pg_restore --no-owner --no-privileges --exit-on-error -U "$POSTGRES_USER" -d scout_rollback' \
  < "$BACKUP_FILE"
# Point a second safe app env at scout_rollback, then run previous backend:
docker run -d --name "$PREVIOUS_API" --network "$NET" \
  --env-file "$PREVIOUS_APP_ENV_FILE" "$PREVIOUS_BACKEND_IMAGE_ID"
docker exec "$PREVIOUS_API" python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/ready').status)"
# After verifying labels/names belong to this rehearsal, remove only its exact
# containers, then its exact volume and network; retain the backup archive.
docker rm -f "$PREVIOUS_API" "$CANDIDATE_API" "$REDIS_CONTAINER" "$PG_CONTAINER"
docker volume rm "$VOL"
docker network rm "$NET"
```

## Pioneer QA account isolation requirement

`POST /api/customer/pioneer01/qa-accounts` requires an authenticated Creator
and creates a PIONEER membership in that Creator's active workspace; it sets
no Telegram recipient and records `telegram_suppressed=true`. It does not
create a separate QA tenant. Therefore no production QA account was created:
before using this endpoint for production smoke, the owner must provide a
dedicated Creator-authorized QA session and approve an isolated workspace with
synthetic-only campaign data, or provide a separately approved sandbox route.
Do not attach a QA user to a workspace containing live customer opportunities.
