# Scout release gate — 2026-11-26

## Decision

**DEPLOYED — post-deploy Pioneer QA pending.** The owner accepted a
forward-only frontend rollout; no frontend rollback capability is claimed.
Migration `0084` and the candidate containers are active. Do not claim the
release fully verified until the authorized Pioneer smoke test passes.

Earlier sections record the inspections and rehearsals performed at those
times. Dated addenda below record later artifact delivery and release actions;
the current decision and remaining post-deploy gate are stated first here.

## Local isolated staging evidence

The isolated Compose project is `scout-stage-e-20261126`; its PostgreSQL and
Redis volumes are separate from existing projects, and service ports bind only
to loopback. Runtime safety flags were verified in the backend container:
`APP_MODE=DRY_RUN`, `PUBLICATION_MODE=DRY_RUN`, outbound Hunter disabled, and
Telegram sending, connecting, discovery, history sync, and live reads disabled.

The worktree started at commit
`39d1b74b1d34438ec21cb2097b17741d4bfbf8b4`; staging images were built from the
worktree after local, uncommitted migration and staging-config fixes, so these
digests are not images of that commit alone:

- Backend: `sha256:9b115181b68174faa4b6ad0a090b626c4e29fe3e461863cc6b506de1939efcba`
- Frontend: `sha256:2db41b028eda7eb2260f1fc8667c595af1670bce7e9fe3c51180b9d2095dfd87`
- Staging PostgreSQL reached Alembic head `0083_core_vision_memory`.
- Local endpoints `/ready`, `/scout/login`, `/scout/cabinet/pioneer01`, and
  `/scout/customer?scope=pioneer01` returned HTTP 200.
- Full backend suite: `179 passed, 1 skipped` (`python -m pytest -q`,
  `backend/`; 452.83 s).
- Frontend tests: `55 passed`; `npm run typecheck` passed.
- QA used synthetic `example.test` accounts only. Creator-authenticated QA
  Pioneer creation returned role `PIONEER` and `telegram_suppressed=true`;
  Pioneer login succeeded. Creator access and prospect-signal endpoints
  returned 403 to Pioneer. Its overview showed role `PIONEER`, zero campaigns,
  and zero opportunity/prospect counts. No stored `PROSPECT_SIGNAL` record was
  present, so this does not prove row-level filtering with a signal fixture.
- Browser-based authenticated Pioneer UI was not exercised: the local
  computer-use kernel could not initialize. Static UI tests and unauthenticated
  route responses passed; do not report the authenticated UI flow as verified.

### Local migration defects found and corrected for staging

1. Revision `0003_telegram_engine` created `telegram_message_records` before its
   FK target `telegram_sync_batches` on PostgreSQL. The table was added to the
   migration's ORM-driven `NEW_TABLES`; a regression test was added.
2. Revision `0067_yacht_booking` used `tstzrange` for `start_at`/`end_at`, which
   are timezone-naive columns. PostgreSQL rejected the exclusion constraint
   because that expression is not immutable. It now uses `tsrange`, with a
   targeted regression test. Full local PostgreSQL upgrade then reached `0083`.
3. Staging Compose omitted required `AUTH_PROXY_SECRET` and `OPS_HEALTH_SECRET`
   settings for `APP_ENV=staging`. The staging service now receives them through
   required `STAGING_AUTH_PROXY_SECRET` and `STAGING_OPS_HEALTH_SECRET` inputs.
   Values used for this run were generated ephemerally and are not recorded.

The full backend run emitted 2,513 warnings (primarily existing deprecations).
Targeted Ruff on the touched migration/test files still reports import-order
and nested-context findings in unchanged lines; these were not mass-fixed.

## Production facts from read-only inspection

- Nginx routes `/scout/` to `127.0.0.1:3001`.
- Active Scout frontend container: `constructive-asmet-local-scout-frontend-1`,
  image `sha256:b76fd58a26e951d18311a4f412c8c354a231dc8e73ccbf1850c89f2a9943506c`.
- Active backend container image:
  `sha256:91dd1de400474ade6c8430e09b198c89e150be847452488322c63dd61fca78a5`.
- Production DB reports Alembic revision `0083_core_vision_memory`, but the
  active backend image contains migrations only through `0082`. `alembic
  current` in that image cannot resolve the database's `0083` revision.
- The active Compose invocation depends on `/tmp/rd-deploy.9G8LLe1X/runtime.yml`,
  which is absent. The main Compose file is under `/opt/constructive-asmet`;
  the Scout source worker was observed in the separate release directory
  `/opt/constructive-asmet/releases/codex-current-20261031-142746`.

These facts mean the currently active stack is mixed and its exact Compose
configuration cannot be reconstructed from the files present on the host.
The production database/image mismatch is a hard migration/release blocker.

## Safe release/rollback procedure status

There is **no executable production deploy or rollback command in this note**.
Existing repository runbooks are explicitly staging-only or target a different
release. Copying their commands to production would guess at Compose files,
service dependencies, volumes, migration order, and rollback compatibility.

Before a production runbook can be approved, the production owner must:

1. Restore the exact active Compose files/overlays and runtime release manifest
   from the deployment source of truth (including the missing overlay), without
   exposing secrets.
2. Reconcile the production DB revision with a backend image that contains the
   corresponding `0083` migration, and verify the complete migration graph on a
   production-equivalent database backup/clone.
3. Identify the exact Scout-only image build and dependency boundary so a Scout
   release cannot unintentionally alter Constructive/Core services.
4. Record the verified database backup ID/checksum, current and candidate image
   digests, health checks, traffic cutover, and a tested application rollback
   that does not assume an unsafe Alembic downgrade.
5. Run the authorized QA Pioneer flow with a dedicated QA identity and verify
   the authenticated UI plus Creator-only API separation. This staging run did
   not complete browser-authenticated QA.

Until then: preserve the running production containers and database state;
perform no deploy, migration, restart, or rollback.

## Commands and outcomes

All commands below ran in the isolated local worktree/project, not on the
production host:

| Check | Command/action | Result |
| --- | --- | --- |
| Initial candidate image build | `docker compose -p scout-stage-e-20261126 --env-file .env.staging.example -f deploy/staging/docker-compose.staging.yml build backend frontend` | Exit 0 |
| Backend rebuild after migration fixes | `docker compose -p scout-stage-e-20261126 --env-file .env.staging.example -f deploy/staging/docker-compose.staging.yml build backend` | Exit 0; backend image digest recorded above |
| Local PostgreSQL schema | Compose backend startup ran `alembic upgrade head`; read `alembic_version` in the project DB | `0083_core_vision_memory` |
| Backend tests | `python -m pytest -q` from `backend/` | Exit 0; 179 passed, 1 skipped |
| Frontend UI tests | `npm run test` from `frontend/` | Exit 0; 55 passed |
| Frontend types | `npm run typecheck` from `frontend/` | Exit 0 |
| Scout web routes | HTTP GET to local `/scout/login`, `/scout/cabinet/pioneer01`, `/scout/customer?scope=pioneer01` | Each returned 200 |
| Git whitespace | `git diff --check` | Exit 0 |

The staging Compose project remains isolated from production. The local
computer-use/browser kernel failed to initialize, so the authenticated visual
Pioneer flow remains a QA limitation; no credential was saved or disclosed.

## Follow-up verification — 2026-11-26

This section supersedes the earlier statement that the production `0083`
schema itself was still unknown. It does **not** change the release decision:
the exact active Compose invocation remains unreproducible, and no production
change was made.

### Synthetic staging feed-filter check

The isolated staging database contains exactly one synthetic
`ACTIVE_DEMAND` and one synthetic `PROSPECT_SIGNAL` fixture for this check.
The new local regression test calls the Pioneer campaign-feed function and
asserts that only the active-demand opportunity is returned. This proves the
tested feed-function filtering behavior, not an authenticated browser session
or an end-to-end HTTP response. The earlier authenticated API check still
showed the Creator-only access and prospect endpoints return 403 to a Pioneer
user. No real customer or lead records were queried.

The authenticated browser flow remains unverified. The computer-use helper
failed before browser startup with `failed to write kernel assets: Системе не
удается найти указанный путь. (os error 3)`. This does not establish a Chromium
flags or binary-path problem; neither was changed.

### Production schema and Compose inspection (read-only)

Within the active production backend, a read-only transaction confirmed
`alembic_version = 0083_core_vision_memory`. The production
`core_vision_memory` table metadata matches local revision
`0083_core_vision_memory`: columns `organization_id varchar(36) NOT NULL`,
`fingerprint varchar(64) NOT NULL`, and `analysis json NOT NULL`; composite
primary key `(organization_id, fingerprint)`; foreign key from
`organization_id` to `constructive_organizations.id` with `ON DELETE CASCADE`.
Only schema metadata and the Alembic revision were inspected, not application
rows. Therefore the previously reported database-vs-migration-schema mismatch
is resolved for this table. The active backend image is still older and does
not contain revision 0083, so it cannot interpret that revision; a candidate
backend must include the revision before any coordinated release.

Read-only Compose/container metadata showed that the active project references
the main Compose file, a temporary runtime overlay path
`/tmp/rd-deploy.9G8LLe1X/runtime.yml` that is now absent, and a release-specific
Compose file. The Scout source worker is associated with a separate release
directory. The Scout frontend serves on `127.0.0.1:3001` on the project
network. Because the temporary overlay is missing and the active services are
not described by one self-contained checked-in configuration, no production
override was synthesized. Mount and network metadata were inspected; secret
values and environment values were not read or recorded.

### Follow-up test

| Check | Command | Result |
| --- | --- | --- |
| Pioneer feed excludes prospective signal when active demand exists | `python -m pytest tests/test_stage4_customer_product.py::test_pioneer_campaign_feed_excludes_prospect_signal_when_active_demand_exists -q` | 1 passed |
| Focused customer-product and migration suite | `python -m pytest tests/test_stage4_customer_product.py tests/test_migrations_clean_upgrade.py tests/test_yacht_booking_migration.py -q` from `backend/` | Exit 0; 27 passed, 470 warnings in 340.71 s |

The focused combined rerun completed successfully after the new regression
test was added. It covered the customer-product, clean-migration, and yacht
migration test modules; it is not a fresh full-backend-suite run.

### Gate decision

**NO-GO for production remains.** Locally, one synthetic prospect signal is
excluded by the tested Pioneer feed function, and the production 0083 table
schema matches the local migration. Still unresolved: restore the authoritative
active Compose overlay/runtime manifest; build and verify a backend image
including revision 0083; run the authenticated Pioneer UI flow with a
dedicated QA account; and verify production candidate fingerprints. No deploy,
restart, migration, or outbound action was performed.

## Follow-up verification — direct Playwright and API check

### Production container inventory; no canonical Compose generated

Using the configured read-only SSH alias, Docker metadata was inspected for
the seven active services carrying the `constructive-asmet-local` Compose
project label: frontend, Scout frontend, backend, database, Redis, ASMeT, and
Scout source worker. They share the `constructive-asmet-local_default` Docker
network. The Scout frontend publishes only `127.0.0.1:3001 -> 3000`; the host
Nginx service is active and is not a Docker container in this project. The
backend, ASMeT, and source worker share the Telegram-session volume. Entrypoint,
command, mount, port, network, Compose working-directory/config-file labels,
and environment **names only** were inspected; no environment values were
printed or saved.

The inventory confirms a split source of truth: six services refer to
`/opt/constructive-asmet/docker-compose.constructive-local.yml` and the now
missing `/tmp/rd-deploy.9G8LLe1X/runtime.yml`; the source worker refers to
`/opt/constructive-asmet/releases/codex-current-20261031-142746/docker-compose.constructive-local.yml`.
Consequently I did not create `docker-compose.prod.yml` or `.env.prod.example`:
container runtime metadata does not recover the missing overlay's intent or
values, and a hand-reconstructed file would be an unverified deployment
configuration. Production was not modified. `docker compose config` was not
run against a fabricated production file.

### Local Playwright and authentication-flow result

Playwright 1.51.1 was invoked via `npx` without changing package manifests, and
its matching Chromium build 1161 was installed in the user-level Playwright
cache. Direct Chromium screenshot smoke check of
`http://127.0.0.1:13000/scout/login`, waiting for the username field, exited 0.
The temporary screenshot was deleted. This proves the browser can render the
login route, not the authenticated Pioneer flow.

Code/API inspection found the reason a meaningful authenticated UI run cannot
currently complete: the login form checks only `response.ok` and redirects; it
does not persist or forward the returned access token. The API client sends
scope/product headers and same-origin credentials but no bearer token, while
the backend's protected endpoints require `Authorization: Bearer ...`. The
frontend attempts `/api/auth/refresh` after 401, but that route is absent from
the backend OpenAPI paths (the login route is present). Thus the earlier
statement that Pioneer login succeeded refers to direct API login only; it is
not proof of a browser-persisted session. No QA credential was used in the
browser and no production/user session was touched.

### API-level prospect filtering and local cleanup

The regression check now calls the real FastAPI endpoint
`GET /api/customer/campaigns/{campaign_id}/opportunities` with a synthetic
Pioneer bearer identity and both synthetic tracks in the same campaign. It
returns HTTP 200 with only the `ACTIVE_DEMAND` record; the
`PROSPECT_SIGNAL` ID is absent. This is an in-process API test against a
SQLite fixture, not a production or staging HTTP request.

The four previously reported Ruff findings in the touched migration/test files
were corrected (import ordering and two equivalent combined context managers).
Fresh targeted checks:

| Check | Command | Result |
| --- | --- | --- |
| Direct browser route smoke | `npx --yes playwright@1.51.1 screenshot --browser chromium --viewport-size='1280,900' --wait-for-selector='input[autocomplete="username"]' --timeout=15000 http://127.0.0.1:13000/scout/login <temp-file>` | Exit 0; username field rendered |
| API prospect filter and customer/yacht regressions | `python -m pytest tests/test_stage4_customer_product.py tests/test_yacht_booking_migration.py -q` from `backend/` | Exit 0; 16 passed, 439 warnings |
| Ruff on touched migrations/tests | `python -m ruff check migrations/versions/0003_telegram_engine.py migrations/versions/0067_yacht_booking.py tests/test_migrations_clean_upgrade.py tests/test_stage4_customer_product.py tests/test_yacht_booking_migration.py` from `backend/` | Exit 0; all checks passed |

The remaining production blockers are unchanged: restore the authoritative
Compose source/overlay, verify a candidate backend image containing migration
0083, implement and test browser session persistence/refresh, and run the
authenticated Pioneer UI check using a dedicated QA account. Release status
remains **NO-GO**; no deploy, migration, container restart, real source read,
or outbound message was performed.

## Follow-up — browser session, full schema comparison, and observed topology

This section supersedes the earlier statement that browser-session persistence
was unimplemented. The verification used the isolated local `scout-stage-e-20261126`
stack and synthetic-only account/campaign/opportunity fixtures; production was
not changed.

### Authentication and Pioneer UI

The browser form now posts through the Scout BFF. The BFF keeps access and
refresh tokens in product/slot-scoped HttpOnly cookies, exposes only the CSRF
cookie to browser JavaScript, forwards the access cookie as a Bearer header,
rotates refresh tokens through `/api/auth/refresh`, and clears the session on
logout. Backend login/refresh/logout now issue and validate revocable sessions.

Direct Playwright against local frontend `127.0.0.1:13001` and local staging
backend `127.0.0.1:18000` confirmed the form login returned 200, set
`scout_pioneer01_session` and `scout_pioneer01_refresh` as HttpOnly cookies,
and loaded the Pioneer cabinet. The authenticated API returned role `PIONEER`;
the opportunity feed contained one synthetic `ACTIVE_DEMAND` and no
`PROSPECT_SIGNAL`; the active-demand card rendered in the UI. During this
browser run, a Creator-only “Пользователи” access-management link was visible.
It is now rendered only for `CREATOR`, with a regression test. The final
conditional change passed UI tests/typecheck, but the browser flow was not
re-run after that last presentation-only change. Creator API controls remain
server-protected.

No real account, production session, source cycle, or outbound action was used.
The synthetic Pioneer, owner, workspace, campaign, and opportunities were
removed from the isolated staging database after the test. The local staging
backend container was temporarily restarted with the candidate `api.py` and
`schemas.py` so the BFF could exercise the new session contract; no production
container was restarted.

### Verification results

| Check | Command / method | Result |
| --- | --- | --- |
| Frontend Scout/Pioneer UI regression | `node --test tests/scout-home.test.mjs` from `frontend/` | 46 passed, 0 failed |
| Frontend types | `npm run typecheck` from `frontend/` | exit 0 |
| Frontend optimized build | `npm run build` from `frontend/` | Exit 0; Next.js 15.5.29 generated 24 routes. Existing `<img>` and hook-dependency warnings remain; no build error |
| Backend auth + customer/Pioneer regressions | `python -m pytest tests/test_auth_sessions_api.py tests/test_stage4_customer_product.py -q` from `backend/` | 13 passed |
| Backend Ruff | `python -m ruff check app/api.py app/schemas.py tests/test_auth_sessions_api.py` from `backend/` | all checks passed |
| Production schema | `pg_dump --schema-only --no-owner --no-privileges --no-comments`, with `PGOPTIONS=default_transaction_read_only` on production | Completed read-only; inventory differs from local staging |

### Production vs local staging schema

The production database has 153 public tables; the isolated staging database
has 161. Eight booking/yacht tables exist only in staging; no production-only
table was found. Three same-name tables differ in column/default definitions:
`asmet_vision_jobs`, `telegram_message_records`, and `telegram_sync_batches`.
The extracted index/constraint/other declaration comparison found 36
staging-only declarations and one production-only declaration (an index on
`constructive_bank_bridge_instances`). Staging also declares `btree_gist`.
The schema-only dumps therefore do **not** match. This is a verified blocker,
not evidence that either schema is safe to migrate over; production migrations
were not run.

### Runtime topology

The seven observed containers, image digests, ports, mounts, Compose source
labels, and declared health dependencies are recorded in
`SCOUT_PRODUCTION_TOPOLOGY_2026-11-26.md`. Six services reference the main
Compose file; the source worker references a separate release checkout. The
temporary runtime overlay `/tmp/rd-deploy.9G8LLe1X/runtime.yml` is missing, so
no reproducible unified Compose or safe restart order is asserted.

## Follow-up — schema drift classification and release gate (2026-11-26)

This is a local code/documentation review. No production or staging database
was modified, no migration was run against a server, and no service was
restarted or deployed.

### Schema drift classification

The previously recorded schema-only comparison reported 153 public tables in
production and 161 in local staging. The eight staging-only tables are
`yachts`, `captains`, `yacht_captain_assignments`, `booking_requests`,
`booking_events`, `booking_notifications`, `booking_payment_records`, and
`booking_action_tokens`. Migration `0067_yacht_booking` creates these tables;
the Yacht branch then adds booking columns in `0068_yacht_booking_prepayment`
and `0069_yacht_booking_payment_id`, and merges into the main revision graph
at `0073_merge_event_and_yacht_heads`. The backend also registers the Yacht
router. These are therefore not Scout/Auth tables, but the codebase does
contain routes that depend on them; the diff alone does not prove whether the
feature is in production scope or used there.

The migration `0067_yacht_booking` has an early return when `yachts` already
exists. That guard can leave sibling tables absent if a partially pre-existing
schema is encountered. It is a concrete migration weakness, but there is no
evidence here that this was the cause of the production drift. A recorded
revision `0083` together with absent tables is a schema-history inconsistency
to investigate, not proof that Alembic stamped the revision without applying
all migrations.

The three same-name table differences recorded previously are defaults:
`asmet_vision_jobs` (`status`, `attempts`),
`telegram_message_records` (`forwarded`, `service_message`), and
`telegram_sync_batches` (`sync_type`, `status`, counters). In the local
migration sources, `0066_asmet_vision_jobs` explicitly adopts an existing
table and returns without reconciling its defaults; `0063_telegram_raw_history_batches`
adds missing fields/indexes conditionally. The production/staging defaults
must be checked against actual insert paths before deciding whether any
default alteration is required.

The prior diff summary also reported 36 staging-only declarations and one
production-only index (`ix_constructive_bank_bridge_instance_key_hash`). The
per-declaration inventory is not present in the checked-in evidence, so this
record does not claim those differences have been individually classified or
that an 0084 migration would make the schemas identical. No 0084 migration was
created: adding all Yacht tables would enable/alter a separate product area,
and reconstructing all 36 declarations without the exact diff would be
speculative. The test suite still verifies the existing Yacht migration path;
it does not validate a production-schema reconciliation migration.

### Local checks in this pass

| Check | Command | Result |
| --- | --- | --- |
| Frontend tests, including Creator-only access-entry test | `npm test` (`frontend/`) | 58 passed, 0 failed |
| Backend auth, Pioneer customer flow and Yacht migration regressions | `python -m pytest tests/test_auth_sessions_api.py tests/test_stage4_customer_product.py tests/test_yacht_booking_migration.py -q` (`backend/`) | 17 passed; deprecation warnings only |

The frontend source-level test confirms the access-management entry is
conditional on `CREATOR`; an authenticated browser run after that final UI
change was not performed because there is no dedicated QA identity available
in this pass. No real user session was used. The local auth/API tests do not
prove the complete browser flow.

### Release and rollback gate

**NO-GO.** Before any release, the owner must decide whether Yacht Booking is
part of the production release scope, obtain and retain a complete
per-table/per-column/per-index schema diff, verify the production Alembic
history against the actual schema, and test any proposed reconciliation on a
disposable copy of the production schema plus a clean staging schema. The
missing runtime Compose overlay and split source-worker checkout documented
in `SCOUT_PRODUCTION_TOPOLOGY_2026-11-26.md` remain independent blockers.

No executable production deploy/rollback command is published here: the
authoritative runtime overlay and worker release source are unavailable, and
assembling commands from observed container metadata would be unsafe. The
release operator must first recover or explicitly replace those sources,
then validate the exact backup, migration, service restart, smoke-check, and
rollback procedure against an isolated environment. Production deployment,
database backup/restore, migrations, and container restarts remain unperformed.

### Gate decision

**NO-GO for production release.** Local browser login and track filtering now
have direct evidence, but the final Creator-nav hiding change has only static
UI-test/typecheck coverage. Production still serves the old Scout frontend
digest `sha256:b76fd58a26e951d18311a4f412c8c354a231dc8e73ccbf1850c89f2a9943506c`;
no production Pioneer fingerprints or authorized Pioneer flow were checked.
The staging/production schema mismatch and unavailable runtime overlay are
independent release blockers. No production deploy, service restart, migration,
or data write occurred.

## Follow-up — reconciliation candidate, worker source, and local Pioneer QA (2026-11-26)

This follow-up supersedes the earlier statement above that no `0084` candidate
had been created. The migration and its tests are local changes in this
worktree; it has **not** been run against production.

### Schema-only comparison and `0084` rehearsal

Read-only `pg_dump --schema-only --no-owner --no-privileges --no-comments`
snapshots were taken from production and the local staging database. The
production snapshot contained no row data. Before reconciliation, the snapshots
had 153 versus 161 public tables. The eight staging-only Yacht Booking tables
were `yachts`, `captains`, `yacht_captain_assignments`, `booking_requests`,
`booking_events`, `booking_notifications`, `booking_payment_records`, and
`booking_action_tokens`. The full comparison also confirmed the previously
reported default differences: production lacked `PENDING`/`0` defaults for
`asmet_vision_jobs.status`/`attempts`; production had `false` defaults on
`telegram_message_records.forwarded`/`service_message` that staging lacked;
and production had defaults on the `telegram_sync_batches` type, status, and
counters that staging lacked. Bank-bridge uniqueness naming/index
representation also differed.

Added `backend/migrations/versions/0084_reconcile_prod_schema.py`. It reuses
the existing `0067` Yacht DDL when all eight Yacht tables are absent, refuses
to guess if only part of that branch exists, applies the `0068`/`0069` booking
columns/index, reconciles the observed PostgreSQL constraint/default drift,
and intentionally refuses downgrade because dropping these objects could
lose data. This is not Scout-only: it adds Yacht schema and normalizes a
Constructive bank-bridge index as well. Product ownership/release scope for
those areas must be explicitly accepted before production use.

The migration was applied to fresh disposable PostgreSQL databases restored
from both schema-only snapshots, with the starting Alembic revision set to the
independently verified `0083` marker. Both copies reached
`0084_reconcile_prod_schema`; direct second and third invocations of the
upgrade function also succeeded on both. Afterward both had 161 public tables,
2,165 columns, 761 index rows, and 759 constraints. Column signatures,
defaults, index names/definitions, and constraint names/counts compared equal
except for PostgreSQL's rendered text for the `booking_requests` status CHECK
and Yacht overlap EXCLUDE predicate: the allowed status values/predicate are
the same, but `pg_get_constraintdef` emits different array/cast formatting.
This establishes alignment of the observed catalog objects, not byte-identical
DDL or validation against production rows. The unique bank-bridge constraint
already exists in production and is renamed in place before recreating its
matching unique index; no source rows were copied or inspected.

The first rehearsal attempt against a schema-only dump failed because
`pg_dump --schema-only` omits the Alembic version row. The disposable copy was
initialized with the verified `0083` marker and the migration then passed; no
production history was changed.

### Source worker configuration

Read-only inspection confirmed the worker's actual Compose source at
`/opt/constructive-asmet/releases/codex-current-20261031-142746/docker-compose.constructive-local.yml`,
working directory `/opt/constructive-asmet/releases/codex-current-20261031-142746`,
and environment-file label
`/opt/constructive-asmet/.env.constructive.local` (values were not read). The
sanitized observed service record is in
`docs/operations/SCOUT_SOURCE_WORKER_OBSERVED_CONFIG_2026-11-26.md`. Runtime
inspection showed container ID `d00e16379dfb…`, image ID
`sha256:bb3ed4d08aad…`, command `python -m app.scout_source_service`, restart
policy `unless-stopped`, dependencies on healthy `backend` and `db`, the
shared Telegram-session volume, and the shared default network. No ports were
published. The missing temporary main-stack overlay remains unavailable; this
record is evidence, **not** an executable deployment Compose file or a complete
restart/rollback procedure.

### Local synthetic Pioneer browser QA

On the disposable local PostgreSQL copy only, a Creator and a QA Pioneer were
created through local APIs; the QA endpoint confirmed role `PIONEER` and
`telegram_suppressed=true`. Synthetic `ACTIVE_DEMAND` and `PROSPECT_SIGNAL`
rows were inserted only into that disposable database. Direct Playwright login
through `/scout/login?scope=pioneer01` completed and redirected through the
Pioneer slot to `/scout/customer?scope=pioneer01`. The browser observed two
HttpOnly slot cookies, overview/feed HTTP 200, only `ACTIVE_DEMAND` in the
Pioneer feed response, the synthetic active-demand card visible, zero
prospect-signal cards, no Creator-only “Пользователи” entry, no Creator
prospect-signal summary, and zero page errors. This is local QA evidence only;
it does not establish production fingerprints or production behavior. The
local dev server did log one HTTP 500 from a duplicate `/api/support/thread`
request while creating a lazy support thread; the required login/feed/role
assertions passed, but this ancillary endpoint race was not fixed in this
pass and should be handled separately. A local brand image request also
returned 404; it did not affect the tested flow.

### Checks and release decision

| Check | Command / method | Result |
| --- | --- | --- |
| Reconciliation/backend tests | `python -m pytest tests/test_schema_reconcile_0084.py tests/test_yacht_booking_migration.py tests/test_stage4_customer_product.py -q` (`backend/`) | 18 passed; deprecation warnings only |
| Ruff for changed Python files | `python -m ruff check migrations/versions/0084_reconcile_prod_schema.py tests/test_schema_reconcile_0084.py` (`backend/`) | All checks passed |
| PostgreSQL schema-copy rehearsal | Alembic `upgrade head` on both fresh schema-only copies; direct migration invocation repeated | Both at `0084`; repeat invocation passed |
| Pioneer browser QA | Direct Playwright against local Next/FastAPI and synthetic local DB | Passed as detailed above |

**NO-GO for production release.** The schema migration is a locally rehearsed
candidate, not a production change; its scope includes Yacht Booking and
Constructive, and its downgrade is deliberately unsupported. Production rows
were not inspected, no production migration/deploy/restart occurred, the
main-stack runtime overlay and a verified rollback procedure remain missing,
and no production Pioneer fingerprints or authorized flow were checked. The
separate worker source is now identified, but it does not close the whole-stack
deployment gap. Local QA is not production release approval.

## Infrastructure follow-up — Compose and backup/restore rehearsal (2026-11-26)

No production resource was modified. The Compose sources and their environment
file were inspected only through `docker compose config --quiet`; no resolved
environment values were printed. The root main Compose file at
`/opt/constructive-asmet/docker-compose.constructive-local.yml` validated
successfully (`exit 0`), and the worker release Compose file also validated
successfully (`exit 0`). The exact runtime invocation including the labeled
`/tmp/rd-deploy.9G8LLe1X/runtime.yml` failed (`exit 1`) because that overlay is
absent (`test -f` exit `1`). Consequently no combined canonical Compose or
production `.env.example` was fabricated: the two valid source files do not
prove the effective configuration of containers labeled as using an
additional overlay. Existing service/image/port/mount observations remain in
the topology and worker records; they are not a substitute for that overlay.

The backup/restore procedure is documented in
`docs/operations/SCOUT_PRODUCTION_BACKUP_RESTORE_RUNBOOK_2026-11-26.md`.
On a disposable PostgreSQL 16 container, a schema-only production snapshot
was loaded locally, tagged with the independently verified `0083` revision,
and given one synthetic marker row. A custom-format `pg_dump -Fc` archive was
created and its archive listing validated. `alembic upgrade head` reached
`0084_reconcile_prod_schema`.

The proposed in-place rollback command `pg_restore --clean --if-exists` was
then tested against that same upgraded database. It failed at
`workspaces_pkey`, because a newly created Yacht foreign key depended on it;
the operation was not atomic and the database was left partially processed.
This confirms that in-place `pg_restore --clean` is unsafe for this migration.
Restoring the same archive into a clean sibling database succeeded: it
reported `0083_core_vision_memory`, had 153 production tables plus the one
synthetic marker table (154 total), zero of the eight `0084`-created Yacht
tables, and preserved the synthetic pre-migration marker. No production rows
were in the schema-only source, and no row data from production was read.

Thus the archive mechanics are verified locally, but a real rollback still
requires an approved database-name/connection cutover and the previous image
IDs. Those operations depend on the missing runtime overlay and were not
tested on production. The updated gate remains **NO-GO**.

### Local race and asset fixes

Added a regression test that reproduces a concurrent lazy support-thread
insert conflict. `support_api._thread` now uses a nested transaction and
returns the concurrently created unique row rather than propagating HTTP 500.
The missing `/brand/scout-blue.png` reference was replaced across Scout UI
surfaces with the existing `frontend/public/brand/scout-master-1254.png` asset,
and an asset-existence regression test was added. These fixes are local and
have not been deployed.

Verification addendum — final local checks (2026-11-26)

- `frontend`: `npm test` passed (59/59); `npm run typecheck` exited 0; `npm run build` exited 0 and generated 22 routes. Build used the checked-in lockfile. Existing Next `<img>` warnings remain non-blocking.
- `backend`: `python -m pytest tests/test_support_thread_race.py tests/test_schema_reconcile_0084.py tests/test_yacht_booking_migration.py tests/test_stage4_customer_product.py -q` passed (19 tests; deprecation warnings only).
- `ruff check app/support_api.py tests/test_support_thread_race.py` reports one `BLE001` at `app/support_api.py:114`: the existing broad catch around optional Telegram forwarding. It intentionally records notification failure instead of breaking local support. It was not broadened or suppressed in this change.
- No full production Compose file could be validated: the observed main and worker Compose files validate individually, but the effective main invocation refers to a missing runtime overlay. No speculative overlay was created. Production remains unchanged and release gate remains **NO-GO**.
## Read-only runtime Compose and Windows launcher follow-up (2026-11-27)

### VPS inspection — no production mutation

A fresh read-only Docker inspection of project `constructive-asmet-local` found seven running containers. The Docker labels for `frontend` and `backend` list both `/opt/constructive-asmet/docker-compose.constructive-local.yml` and the missing `/tmp/rd-deploy.9G8LLe1X/runtime.yml`. The latter is still absent, and `docker compose config` using those exact inputs exits 1. The base Compose config can be rendered with the server environment file, but that is not the effective config for those two running services.

The other observed config-file labels differ by service: `db`, `scout-frontend`, and `asmet` list the main Compose file; `redis` lists the main file plus `/opt/constructive-asmet/docker-compose.remote.yml`; `scout-source-worker` lists `/opt/constructive-asmet/releases/codex-current-20261031-142746/docker-compose.constructive-local.yml`. This is not one uniform Compose invocation. The observed network is `constructive-asmet-local_default`; the Scout frontend is bound to loopback port 3001. Runtime mounts include the PostgreSQL data volume, Redis data volume, and shared Telegram-session volume. No environment values were printed.

Comparison of the live container environments with the available base configuration identified differing keys (names only): `JWT_SECRET` for backend/ASMeT, `AUTH_PROXY_SECRET` for Scout frontend, and `TELEGRAM_OPERATOR_NOTIFICATIONS_ENABLED` plus `TELEGRAM_REAL_CONNECT_ENABLED` for the source worker. Docker inspect exposes effective container settings, but not the missing Compose interpolation/source provenance. Since the available env/config does not reproduce those live values, generating `${VAR}` references and claiming an exact match would be unsupported. No persistent override was created; full Compose equivalence remains unproven and the gate stays **NO-GO**. No containers or production files were changed.

### Windows launcher diagnosis

The requested file is `E:\Codex\Akula\tools\scout-radar-launcher.ps1`, not the server Compose file. In the supplied screenshot ADB reports that its daemon started on port 60437; that only starts ADB's local server, not Scout. The following `adb devices` branch found no connected Android device/emulator and displayed the script's device-required warning. The script was UTF-8 without BOM, which Windows PowerShell 5.1 parsed as legacy ANSI and rendered the Russian message as mojibake.

The launcher now uses the APK when ADB reports a connected device and opens the Scout web cabinet when there is no device or the ADB executable is absent. The script is UTF-8 with BOM. The existing debug APK's generated `BuildConfig.SCOUT_SERVER_URL` is `https://human-interface.ru/scout`, and its `MainActivity` loads that URL in a WebView, so the APK itself is backed by the same server cabinet. Windows PowerShell 5.1 parser check and APK dry-run both exited 0. A real install/launch on an Android device was not run. The launcher file lives in the separate E: checkout and was not included in this release-branch commit.

### Runtime overlay reconstruction follow-up — 2026-11-27

A temporary, server-local Compose candidate was evaluated against the seven active containers. The comparison included the main Compose file and the separately observed `docker-compose.remote.yml` input for Redis. Images, effective environments (including image defaults), commands/entrypoints, mounts, networks, and restart policies matched the inspected containers. The candidate did **not** match published ports for `backend`, `db`, and `redis`; a follow-up read-only query intended to detail those mappings timed out while opening its SSH connection. Therefore the required 100% runtime parity is not established.

The candidate override and a mode-600 temporary environment file existed only under `/tmp/scout-rt-preview-tzbteme_`; the environment file held runtime values and was not printed. That exact temporary directory was subsequently removed and its absence confirmed. No `/opt/constructive-asmet/.env.prod.runtime` or persistent `docker-compose.prod.override.yml` was created or overwritten. No container was restarted, no migration or deployment was run, and no production file was changed. The release gate remains **NO-GO** pending a successful read-only port comparison and a verified persistent configuration. The frontend/backend release commit is also not present in the server's root checkout, so deployment provenance still needs a separate verified path.

### Runtime ports, persistent configuration, and release handoff — 2026-11-27

The port check was corrected to compare published host bindings rather than treating Docker's exposed ports with `null` bindings as published ports. In the live `backend`, `db`, and `redis` containers, `NetworkSettings.Ports` reports exposed container ports `8000/tcp`, `5432/tcp`, and `6379/tcp`, respectively, with zero host bindings; `HostConfig.PortBindings` is empty for all three. The base Compose config published backend as `127.0.0.1:8000`, while the active runtime had no publication. `docker-compose.remote.yml` contains no `!override`, `!reset`, or `!replace` tag. The versioned override uses Compose `!override []` to remove the backend publication without disturbing the base file.

The local versioned file `docker-compose.prod.override.yml` now also points build contexts at `./releases/scout-2026-11-27` (backend root and frontend subdirectory), so a source archive extracted there is the build input rather than the older root checkout. It retains the observed service image names and backend command, and references runtime-only environment values through service-scoped variable names; no values are committed.

On the VPS, `/opt/constructive-asmet/.env.prod.runtime` was created with mode `0600` and `/opt/constructive-asmet/docker-compose.prod.override.yml` with mode `0644`. The runtime file starts from the existing protected Compose interpolation file and adds the five service-scoped live values used by the override; no secret values were emitted. The committed local override SHA-256 is `22a2fab5eaf871c3453b194c39a3dd86e0bca667d797a40017bdfccd36db10d9`; the server copy has SHA-256 `ad79a1bb4bbd1075e81c29a1aada5c7f73bf32436a3f1179f4b7d6b397100481` because Windows `git archive` emitted CRLF line endings. With Compose `5.6.1`, both the required base-plus-override invocation and the Redis base-plus-remote-plus-override invocation validated all seven active services: images, effective environment, command/entrypoint, published ports, mounts, networks, restart policy, and user labels had zero differences against container inspection. The env-file interpolation round-trip also matched. No service was restarted and the database was not changed.

The configuration/handoff sub-gate is now **GO**. The committed source archive for `e0fa876cf6717108898dfb2e74dacb19789521a9` was verified by embedded Git archive commit ID and SHA-256 `27286d7a4cb7ad5dcd96bdc69fb60c110d0c40591b5be84ebfb4827c0e3bc5a2` (499 files), then extracted to `/opt/constructive-asmet/releases/scout-2026-11-27`. The upload archive was removed after verification. All configured build contexts now resolve to that release directory; no build was run.

The overall production release is **still NO-GO**: this pass did not run a production backup, migration, image build, container replacement, or Pioneer/APK smoke test, and the production Alembic/schema/rollback prerequisites and authorized Pioneer QA remain separate release checks. After a separately approved release step, the verified command sequence is:

```sh
cd /opt/constructive-asmet
umask 077
mkdir -p /opt/constructive-asmet/backups
backup_dir=$(mktemp -d /opt/constructive-asmet/backups/pre-scout.XXXXXX)
chmod 700 "$backup_dir"
backup="$backup_dir/database.dump"
docker compose --project-name constructive-asmet-local --env-file .env.prod.runtime -f docker-compose.constructive-local.yml -f docker-compose.prod.override.yml exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$backup"
test -s "$backup"
sha256sum "$backup"
docker compose --project-name constructive-asmet-local --env-file .env.prod.runtime -f docker-compose.constructive-local.yml -f docker-compose.prod.override.yml exec -T db pg_restore --list < "$backup" > /dev/null
docker compose --project-name constructive-asmet-local --env-file .env.prod.runtime -f docker-compose.constructive-local.yml -f docker-compose.prod.override.yml build backend scout-frontend
docker compose --project-name constructive-asmet-local --env-file .env.prod.runtime -f docker-compose.constructive-local.yml -f docker-compose.prod.override.yml run --rm --no-deps backend alembic upgrade head
docker compose --project-name constructive-asmet-local --env-file .env.prod.runtime -f docker-compose.constructive-local.yml -f docker-compose.prod.override.yml up -d --no-deps backend scout-frontend
```

Stop before migration if the backup is empty, its checksum/listing fails, the Alembic revision/schema check is not as expected, or any service plan differs. Rollback is by restoring the archive into a clean sibling database and switching the connection configuration; do **not** use in-place `pg_restore --clean`. Then perform the dedicated authenticated Pioneer web QA and APK/launcher smoke test. A successful `docker compose config` is not deployment or runtime proof.

### Authorized pre-deploy attempt — 2026-11-27 (not deployed)

The requested pre-deploy backup and candidate image builds completed, but the production migration/restart gate was not cleared. Read-only preflight confirmed PostgreSQL Alembic revision `0083_core_vision_memory`; backend and database containers were healthy. The then-running backend container `0a1fe3436505f26418496b0ea15d873e083f89a0b3c98f22774510cc9f5261cb` still used image `sha256:91dd1de400474ade6c8430e09b198c89e150be847452488322c63dd61fca78a5`; Scout frontend container `82cb028b222da561f57d3863e2ff5d0469b83e5242a1690acc778e98701db2e8` still used `sha256:b76fd58a26e951d18311a4f412c8c354a231dc8e73ccbf1850c89f2a9943506c`.

The binary custom-format backup passed `pg_restore --list` (exit 0): `/opt/constructive-asmet/backups/pre-scout-20261127T084128Z/database.dump`, 153,987,398 bytes, SHA-256 `46e5a81e32702508f690e6eef792174ac82b3e7c06b1fbea4dd9bc7acb6ad2dc`, file mode `0600`, parent directory mode `0700`. No row contents or secrets were emitted. Compose builds for `backend` and `scout-frontend` exited 0 with candidate image IDs `sha256:9ae22d722411d8a76778c1996b00df678dbc0d7eddf396c0e73fe88fa2535fa6` and `sha256:fb4c6da6f531f67e68c1d33c1bdca2b146cbd230e099543e102b7bad0eaffded`, respectively. The builds changed image tags only; no running container was replaced.

No migration, container restart/recreation, production HTTP smoke, authenticated Pioneer QA, or Android device launch was performed. The overall Release Gate remains **NO-GO / NOT DEPLOYED**: the dedicated authorized Pioneer QA identity/session is still unavailable, and rollback by restoring production data into a clean sibling database then switching the production connection has not been rehearsed end-to-end. Per the existing stop conditions, execution stopped before `alembic upgrade head` and `compose up`. The production DB remains at `0083_core_vision_memory`.

### Isolated full-backup rollback rehearsal — 2026-11-27 (not deployed)

The verified backup `/opt/constructive-asmet/backups/pre-scout-20261127T084128Z/database.dump` (153,987,398 bytes; SHA-256 `46e5a81e32702508f690e6eef792174ac82b3e7c06b1fbea4dd9bc7acb6ad2dc`) passed archive-list validation and was streamed into temporary PostgreSQL 16 databases on a Docker `--internal` network. Candidate and previous backend containers had no published ports, used newly generated throwaway credentials, and had all Telegram/OpenAI/outbound modes disabled. They were not connected to the production network or database.

The restored pre-migration clone reported `0083_core_vision_memory` / 153 public tables. Candidate backend image `sha256:9ae22d722411d8a76778c1996b00df678dbc0d7eddf396c0e73fe88fa2535fa6` upgraded only that clone to `0084_reconcile_prod_schema` / 161 tables in 4.7 seconds; candidate `/ready` returned HTTP 200. A second clean sibling restore completed in 44.7 seconds, remained at `0083_core_vision_memory` / 153 tables, and previous backend image `sha256:91dd1de400474ade6c8430e09b198c89e150be847452488322c63dd61fca78a5` returned HTTP 200 against it. Total isolated rehearsal, including two restores, migration, readiness checks and cleanup: 108.3 seconds. This is not an end-to-end production cutover RTO; the production connection-switch procedure was not exercised.

All uniquely labeled rehearsal containers, volume, network and temporary mode-0600 env files were removed and absence verified; the original backup was retained. Production DB, containers, files and migration state were not changed. No application data or secrets were printed.

Pioneer QA remains a blocker. The local `/api/customer/pioneer01/qa-accounts` implementation requires an authenticated Creator and attaches the PIONEER membership to that Creator's active workspace; it suppresses Telegram, but does not create an isolated tenant. No production QA user/session was created. A dedicated Creator-authorized QA session and an approved synthetic-only workspace (or a separate sandbox) are still required before the authorized Pioneer flow can be checked without exposing live opportunities. Therefore overall Release Gate remains **NO-GO / NOT DEPLOYED**.

### Isolated Pioneer QA tenant and updated frontend candidate — 2026-11-27

An isolated QA tenant was created in the existing local Compose project
`scout-stage-e-20261126`, not in production. The staging backend reported
`APP_ENV=staging`, `APP_MODE=DRY_RUN`, `PUBLICATION_MODE=DRY_RUN`,
`HUNTER_OUTBOUND_DISABLED=true`, and Telegram send/connect/discovery/history/
live-read flags disabled. No real source cycle, source read, payment, or outbound
message was run.

- Creator workspace: `1a63536f-e5d5-46ad-b403-f3733ace785f`.
- Synthetic campaign: `4ae92fda-662e-4fda-bb3d-480cc832a71d`.
- A Creator account and a PIONEER QA account were created in that workspace;
  `qa-accounts` reported `telegram_suppressed=true`.
- Two synthetic opportunities were seeded and marked as QA fixtures. The
  trial fixture only sets `trial_ends_at` and `qa_synthetic_fixture`; it does
  not claim that a real first scan completed.
- The Pioneer-authenticated API returned role `PIONEER` and one visible
  `ACTIVE_DEMAND`; the synthetic `PROSPECT_SIGNAL` was absent from the Pioneer
  feed. Creator access listed the QA Pioneer in the isolated workspace.
- Local candidate frontend image:
  `sha256:b9315ac03001636740bfd19951dc45a7271cca83af6eb066d1fd488c3992cf39`.
  Its BFF login returned HTTP 200 and three cookies (two `HttpOnly`). Using
  those issued cookies against the isolated preview returned HTTP 200 for the
  Pioneer overview and feed. The preview ran over local HTTP, so the secure
  cookies were explicitly forwarded by the test client; automatic browser
  cookie handling was not verified in this pass. The temporary preview
  container was removed after the check; the existing staging services remain
  running.

This closes the **isolated synthetic QA tenant and API-filtering check only**;
it is not production QA and does not authorize a production release. The
overall gate remains **NO-GO / NOT DEPLOYED** for independently documented
reasons:

1. The recorded production DB revision is `0083_core_vision_memory`, while
   the active production backend image contains migrations only through
   `0082`; `0084` has not been applied in production.
2. The clean-sibling restore was rehearsed, but switching the production
   connection to that sibling and back was not exercised end-to-end.
3. The verified source archive recorded above is commit
   `e0fa876cf6717108898dfb2e74dacb19789521a9`. The current local branch is
   `59a063a146c77a1bc62103f3ef343abd8f591fce`; the latest lime-removal UI
   commits are not in the recorded archive. The newly built frontend image is
   local and has not been transferred to production. Exact deployment
   provenance for this candidate is therefore unconfirmed.
4. No production migration, container switch, or production smoke test has
   occurred. Use the isolated QA tenant only as the planned synthetic smoke
   profile after a separately approved cutover; do not describe it as a
   production session.

### Artifact delivery and rollback review — 2026-11-27

The source archive and candidate images were delivered to
`/opt/constructive-asmet/releases/artifacts/scout-29228ea` and re-verified
read-only. The archive commit marker is
`29228eaa0a2c18e0b83a192ba22f9c3d2a8829e7`; source archive SHA-256 is
`c29cee072b496d6b97049ca5f2c40900b0413977727f53224bed2a840e4bbb79`.
The frontend candidate image is
`sha256:b9315ac03001636740bfd19951dc45a7271cca83af6eb066d1fd488c3992cf39`;
the backend candidate image is
`sha256:9ae22d722411d8a76778c1996b00df678dbc0d7eddf396c0e73fe88fa2535fa6`.
The backend candidate contains revisions `0083` and `0084`, as previously
verified. No running service was switched or restarted during artifact delivery.

The isolated database rehearsal recorded above already exercised candidate
backend readiness against a database restored from the backup and migrated in
the private rehearsal network; `/ready` returned HTTP 200. The previous backend
also returned HTTP 200 against a separate restored pre-migration sibling
database. This proves isolated application connectivity/readiness, not a
production connection-string change or production cutover.

The active production backend remains on
`sha256:91dd1de400474ade6c8430e09b198c89e150be847452488322c63dd61fca78a5`;
the active Scout frontend remains container
`82cb028b222da561f57d3863e2ff5d0469b83e5242a1690acc778e98701db2e8` on
`sha256:b76fd58a26e951d18311a4f412c8c354a231dc8e73ccbf1850c89f2a9943506c`.
Both were observed running after artifact delivery. The old frontend image is
not available in the server image store, and `docker commit --pause=false` of
the running container failed because parent content digest
`sha256:c9c46f9ed78a2bbe97ecdebe50cf39cc1dda181a1127af87eb1fe843570a0ce1` is
missing. Therefore `docker stop` followed by `docker start` is **not** a
verified rollback procedure. Do not stop or remove that container until a
separate rollback path is proven; no frontend rollback image was created.

At the time of this artifact-delivery review, the overall production Release
Gate remained **NO-GO**: artifact delivery and isolated database readiness did
not prove a production connection switch, a recoverable frontend rollback, or
an authorized production Pioneer smoke test. At that point production
containers and database were unchanged; no migration, traffic switch, or
production QA session had been run.

### Owner risk acceptance and controlled rollout authorization — 2026-11-27

The owner explicitly accepts **Frontend Forward-Only** for this rollout. The
old frontend image `sha256:b76fd58a…` was already unavailable in the server
image store before this release; a snapshot attempt failed on missing parent
content. The frontend is treated as a stateless presentation layer for this
release, and no restoration of the old frontend image is promised. This is an
accepted risk, not evidence that `docker stop`/`docker start` is a working
rollback. The backend/database rollback rehearsal remains limited to isolated
restored clones as described above.

Evidence for this decision: the delivered frontend candidate is
`sha256:b9315ac03001636740bfd19951dc45a7271cca83af6eb066d1fd488c3992cf39`;
the backend candidate is
`sha256:9ae22d722411d8a76778c1996b00df678dbc0d7eddf396c0e73fe88fa2535fa6`.
The frontend test suite was run in this worktree on 2026-11-27 and passed
61/61. The previously recorded staging BFF/API check passed for a synthetic
Pioneer tenant; it is not production QA, and automatic secure-cookie behavior
was not established by that local HTTP preview.

**GO scope:** one controlled production migration from `0083` to `0084`, then
switch the backend and Scout frontend to the exact candidate image IDs above,
after a fresh verified backup and a final Compose/image preflight. Keep the
current production database intact; do not restore over it. If migration,
container health, or `/ready` fails, stop forward changes and report the
observed state. Do not attempt an unverified frontend rollback.

**Mandatory post-deploy gate:** immediately verify production `/ready`, login
and cabinet HTTP status, then run the authorized Pioneer smoke test for slot
cookies, Creator-only access denial, and exclusion of `PROSPECT_SIGNAL`. Until
that authorized test passes, report the rollout as deployed but not fully
verified. No production Pioneer session or smoke result is implied by staging.

### Production rollout result — 2026-11-27

The owner-approved GO commit was `6dc48f8` (`docs: accept forward-only Scout
frontend rollout risk`). Before migration, a fresh custom-format database
backup was created at
`/opt/constructive-asmet/backups/pre-scout-rollout-20261127T112516Z/database.dump`;
size 154,221,009 bytes, mode `0600`, parent mode `0700`, SHA-256
`f582c1ee6c39cc779c0570a9ef1151190263b0db74b97f36ebc813f5c8dad127`.
`pg_restore --list` passed. The failed initial backup attempt left only an
empty zero-byte stub; that exact file and its empty directory were removed.

The candidate backend first failed startup because the production Compose
override did not pass the newly required `OPS_HEALTH_SECRET`; startup validation
reported the missing/short setting. The versioned override now maps
`RUNTIME__BACKEND__OPS_HEALTH_SECRET`, and a new random 64-character value was
stored only in `/opt/constructive-asmet/.env.prod.runtime` (mode `0600`); its
value was not printed or committed. Compose validation passed and reported the
mapped value length as 64. No unrelated services or orphan containers were
removed.

Using candidate backend image
`sha256:9ae22d722411d8a76778c1996b00df678dbc0d7eddf396c0e73fe88fa2535fa6`,
the pre-migration database revision was confirmed as `0083_core_vision_memory`;
`alembic upgrade head` completed and `alembic current` reported
`0084_reconcile_prod_schema (head)`. Compose then started the candidate backend
and frontend images:

- Backend container `f1191254cd6289c93442bfc318447b67ddb7bad58d00cf48ca468b85d07591e6`,
  image `sha256:9ae22d722411d8a76778c1996b00df678dbc0d7eddf396c0e73fe88fa2535fa6`,
  state `running`, health `healthy`.
- Scout frontend container `939a0f59b8208d16b2be8f6ca732602494a3bd4002fbbcc26de4e3dfbddf88a0`,
  image `sha256:b9315ac03001636740bfd19951dc45a7271cca83af6eb066d1fd488c3992cf39`,
  state `running`.
- Direct backend `/ready`: HTTP 200. Public `/scout/login` and `/scout/cabinet`
  unauthenticated route checks: HTTP 200 each.

The prior frontend container `82cb028b…` was replaced by Compose recreation and
is no longer present; this is within the owner's explicitly accepted
forward-only risk. Do not claim it can be restarted or rolled back. Backend and
database rollback evidence remains the isolated rehearsal plus the fresh
pre-deploy backup, not a production restore/cutback exercise.

**Current state: deployed, not fully verified.** No authorized production
Pioneer session was used. The mandatory remaining post-deploy smoke must verify
slot-cookie login, Creator-only denial, and that `PROSPECT_SIGNAL` is not
returned or rendered. Production QA evidence must be recorded separately; the
staging tenant is not production evidence.

### Production Pioneer QA partial result and workspace-label fix — 2026-11-27

A synthetic production Creator workspace and QA Pioneer account were created
through the public Scout BFF/API; no existing user session was used. Workspace
ID: `77274c73-3d71-4669-8410-83a26c0c4521`; organization ID:
`e9a10f51-d15f-4bef-a769-034a5dc8023f`; Pioneer user ID:
`8a025f18-8f16-4917-9a95-dd40e986cdb8`. The QA account creation endpoint
returned HTTP 201 with `telegram_suppressed=true`. Generated credentials were
not printed or committed. They were generated only in the temporary QA
process and were not retained for handoff; these accounts therefore cannot be
reused with known credentials. Before another login session, an authorized
Creator/admin must reset them or provision a replacement QA tenant through a
secure credential handoff.

Production BFF checks completed: Creator and Pioneer login each returned HTTP
200. Pioneer was authenticated in the `pioneer01` slot; its cookies were
`Secure`, scoped to `/scout`, and included two `HttpOnly` cookies plus the
non-HttpOnly CSRF cookie. Pioneer overview returned HTTP 200 and role
`PIONEER`. Creator-only `/api/customer/access` and
`/api/customer/opportunity/signals` each returned HTTP 403 for Pioneer. The
Creator access list showed the newly created synthetic Pioneer.

The data-feed portion is **not verified**: this workspace has no synthetic
campaign/opportunity fixture yet, so no claim is made that `ACTIVE_DEMAND` was
rendered or `PROSPECT_SIGNAL` filtered in production. No real sources, scan,
first-scan completion, payment, or outbound messages were used. A tightly
scoped server command to seed QA-only records did not reach remote execution;
SSH timed out during banner exchange. A later short read-only container check
timed out the same way, while an earlier short state check succeeded. No
inference about the overall SSH service is drawn from these intermittent
results. The full authenticated browser DOM flow was also not exercised; these
are BFF/API results only. Accordingly, the release remains
**DEPLOYED — Pioneer feed/UI QA pending**, not
`DEPLOYED & VERIFIED`.

The screenshot’s generic workspace label is handled locally by commit
`85382a8c6c05aec0823134a4fec7247326dd6d38`: workspace name `scout` (case and
surrounding whitespace ignored) now produces the neutral subtitle
“Scout ищет подходящие заказы”. The regression test passed in the local
Scout UI target (49/49); the full frontend `npm test` passed 62/62 and
`npm run typecheck` passed in this pass. A local Docker candidate was built as
`scout-frontend-prod-hotfix:85382a8` with image ID
`sha256:44e19b3f1787305739fc545f5d24272cf945f35261962bf5d9390a48c8132666`;
it has **not** been delivered or switched in production. The last recorded
production frontend candidate remains `sha256:b9315ac0…92cf39`; a fresh
container digest check timed out at SSH banner exchange, so current runtime
identity is not re-asserted here.

No production container was changed in this QA pass. The production database
was changed only by the requested synthetic account/workspace registration
and its application audit records; no campaign or opportunity fixture was
seeded. The QA workspace and accounts remain as synthetic production
fixtures; no real customer data was accessed. Before marking the release
verified, seed one clearly marked synthetic `ACTIVE_DEMAND` and one
`PROSPECT_SIGNAL` in this exact
QA workspace using an approved, scoped method, then verify the authenticated
Pioneer feed and rendered UI in a separate QA browser context. Deploy the
subtitle hotfix only as a separately tracked frontend change after confirming
its build configuration and production image provenance.


### Production frontend hotfix and synthetic Pioneer QA — 2026-11-27 (latest follow-up)

**Current status: DEPLOYED — API QA verified; rendered-browser confirmation remains pending.** This section supersedes earlier notes that the hotfix had not yet been delivered, but it does not claim a completed browser DOM smoke.

The local image `sha256:44e19b3f1787305739fc545f5d24272cf945f35261962bf5d9390a48c8132666` was transferred as `/opt/constructive-asmet/releases/artifacts/scout-29228ea/scout-frontend-hotfix-85382a8.tar`. Local and server SHA-256 matched: `6968cac382938064bad560f63f3e1683f44731c0099473e78f366db9744ae9d8`. `docker load` succeeded. Before replacing the Compose tag, the prior image was retained as `scout-frontend-rollback:before-85382a8` (`sha256:b9315ac03001636740bfd19951dc45a7271cca83af6eb066d1fd488c3992cf39`).

Only the `scout-frontend` service was recreated with `docker compose ... up -d --no-deps --no-build scout-frontend` (exit 0); no `--remove-orphans` was used. New container ID: `4fa8c42524a1663d66aea45c267315e61c32e156989e0a66f1f1fe9f6044e2dd`, image `sha256:44e19b3f1787305739fc545f5d24272cf945f35261962bf5d9390a48c8132666`, state `running`. The prior container was replaced, but its image remains available under the rollback tag. Backend container/image remained `f1191254...` / `sha256:9ae22d...2535fa6`, running; no migration or database-wide deployment was performed. Public `/scout/login` and `/scout/cabinet` both returned HTTP 200. No matching error/fatal lines were found in the frontend container log tail (log content was not emitted).

In the existing isolated QA workspace `77274c73-3d71-4669-8410-83a26c0c4521` / organization `e9a10f51-d15f-4bef-a769-034a5dc8023f`, a scoped check confirmed the existing Pioneer membership. The previously empty workspace received one DRAFT synthetic campaign (`12788375-fcee-4fe5-984e-5170b892cd33`) and exactly two marked synthetic opportunities: one `ACTIVE_DEMAND`, one `PROSPECT_SIGNAL`. They use no real source URLs and carry explicit synthetic evidence; no first-scan-completed marker, real-source read, outbound action, or payment was recorded. The existing synthetic Pioneer password was reset for the QA pass; the generated password was not saved or committed.

Through the production BFF using a dedicated Pioneer slot session, login and overview returned HTTP 200; overview role was `PIONEER`. Three Secure slot cookies were issued, two HttpOnly. The opportunities endpoint returned HTTP 200 with exactly one visible `ACTIVE_DEMAND`; the synthetic `PROSPECT_SIGNAL` was absent. Both tested Creator-only endpoints returned HTTP 403. The production frontend static chunk `/app/.next/static/chunks/926-4ad8fe3699ac0efe.js` contains the neutral subtitle branch `Scout ищет подходящие заказы`. The QA organization name does not equal `scout`; the actual rendered DOM was not inspected because no separate isolated browser window was available and the existing user browser session was deliberately left untouched. Therefore the subtitle branch is present in the deployed bundle, but exact rendered UI text is not claimed as browser-verified.

Production QA used only the identified synthetic workspace and records. Live source cycles, source reads, migrations, backend replacement, and outbound messages were not run. Release status must remain pending the isolated rendered-DOM check; do not mark `DEPLOYED & VERIFIED (GO)` until that check is completed.

### Residual lime correction and production visual follow-up — 2026-11-27

**Status: DEPLOYED — post-fix rendered-browser verification pending; do not mark `DEPLOYED & VERIFIED (GO)` yet.** This addendum supersedes the prior frontend-only image and browser-pending details above.

The authenticated production browser check before this CSS correction showed the neutral heading `Scout ищет подходящие заказы`, one synthetic `ACTIVE_DEMAND` card, no `PROSPECT_SIGNAL`, and cyan campaign buttons with a computed `rgb(25, 200, 255)` background and `12px` radius. It also exposed a remaining green metric tile: computed background `rgb(17, 27, 11)` and border `rgb(59, 89, 31)`. That observation disproved the earlier claim that lime/green styling had been removed everywhere.

The residual green styling was corrected in `frontend/app/customer-dashboard.css`; the regression test in `frontend/tests/scout-home.test.mjs` now rejects the discovered legacy green palette, and `frontend/.dockerignore` excludes local build/dependency artifacts from the Docker context. Change committed as `ee30a367d1c09eca6418d38e01da49fc171f23b9` (`Remove remaining lime accents from Scout UI`). Verification: targeted Scout UI tests `49/49`; complete frontend `npm test` `62/62`; `npm run typecheck` exit 0; `npm run build` exit 0 with 22 routes; Docker image build exit 0 using `npm ci`. The first Docker build attempt was manually interrupted after BuildKit stayed on `COPY . ./` for over seven minutes with no progress; after adding `.dockerignore`, context was 5.29 KB and the successful image build completed. Existing autoprefixer, `<img>`, and React-hooks warnings remain non-fatal.

Candidate image ID: `sha256:7a1b0aaf41798f37509f22e2425d14cb5c966c5968b02cdae78ff7c8cb25e48e` (114,264,881 bytes locally). Runtime versions inside the image: Next `15.5.29`, sharp `0.35.5`, source-map-js `1.2.2`. A local inspection of built static CSS found none of the specific legacy lime/green values covered by the regression test. The image archive was transferred to `/opt/constructive-asmet/releases/artifacts/scout-29228ea/scout-frontend-lime-cleanup-ee30a36.tar`; local and server SHA-256 both equal `58a053e4d67970fb004af2fa63e69f55d24350f6920f94abc79b50fb80fd7e32`. Server image ID matched the local candidate.

Only `scout-frontend` was recreated. Current container `a6105170981cd9f5d9b9fec16048063cff80231be5153ad70f9a479b9b46170e` is running image `sha256:7a1b0aaf41798f37509f22e2425d14cb5c966c5968b02cdae78ff7c8cb25e48e`. The previous frontend remains available as `scout-frontend-rollback:before-lime-cleanup`, image `sha256:44e19b3f1787305739fc545f5d24272cf945f35261962bf5d9390a48c8132666`. Backend stayed running as container `f1191254...`, image `sha256:9ae22d...2535fa6`; no migration, backend replacement, source cycle, or outbound action was run. Public `/scout/login` and `/scout/cabinet` returned HTTP 200 after the change.

A fresh browser verification could not be completed: the in-app browser automation returned `GetCursorPos failed: Access denied (0x80070005)` on both state and tab selection. This is a UI-tool access failure, not evidence of a server or SSH failure. The temporary synthetic QA organization name and campaign status were restored to their pre-check values (`Scout QA Workspace c6a62dd3`, `DRAFT`); the QA password was rotated and a read-only follow-up found zero active QA sessions. The synthetic QA records remain; they were not changed. No source reading, live search, payment, or outbound action occurred.

Required remaining gate: when browser control is available, log in only with the isolated QA Pioneer and visually confirm on this new image that the metric tile is cyan/neutral (no green cast), the neutral heading is rendered, only the synthetic `ACTIVE_DEMAND` is visible, `PROSPECT_SIGNAL` is absent, and the buttons remain cyan with `12px` corners. Until that post-fix rendered check passes, keep the release **DEPLOYED — visual QA pending**, not `DEPLOYED & VERIFIED (GO)`.

### Production tile confirmation and Scout button styling follow-up — 2026-11-28

The currently open production Scout cabinet was inspected read-only in the
in-app browser. The `Новые сегодня` tile shows `0` and has computed background
`rgb(11, 42, 62)`, border `rgb(29, 99, 129)`, and value text
`rgb(96, 217, 255)`: the tile is visibly in the blue/cyan palette.

The same live page does **not** pass the full button-style criterion. Its
loaded production stylesheet `/_next/static/css/1b6a8d264d7e85ab.css` still
contains the legacy `--cb-lime` / `#d4ff4d` hover rules. Computed button
corner radii are `9px` for the launch and close actions and `0px` for the two
secondary campaign actions. The lime hover declaration is present in the
loaded stylesheet; the observed non-hover button background is cyan. This is
direct evidence that the tile-only visual confirmation does not verify the
whole button system.

A local follow-up in `frontend/app/customer-dashboard.css` sets one
`12px` radius for Scout cabinet buttons and forces a cyan hover/focus state for
campaign actions. `frontend/tests/scout-home.test.mjs` adds a regression check.
The focused test first failed against the old local CSS (49 passed, 1 failed),
then passed after the change (50/50). Full frontend `npm test` passed (63/63),
`npm run typecheck` exited 0, and `npm run build` exited 0 with 22 routes.
The build emitted non-fatal existing Next image/React-hook warnings and an
Autoprefixer warning. These local changes have **not** been deployed; no
production container, database, or backend was changed in this check.

**Current gate: DEPLOYED — tile visually confirmed; unified button styling
pending deployment and browser verification. Do not mark
`DEPLOYED & VERIFIED (GO)` yet.** The remaining check is to deploy the reviewed
frontend change separately and verify the live buttons (12px radius and no
lime hover/focus) before closing the visual gate.
