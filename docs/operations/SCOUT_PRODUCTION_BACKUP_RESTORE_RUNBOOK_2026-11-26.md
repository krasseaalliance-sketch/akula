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
