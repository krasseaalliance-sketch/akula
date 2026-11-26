# Scout production topology — 2026-11-26

Read-only inventory from `docker inspect` and `nginx -T` through the configured
`regoblak-scout` SSH alias. No environment values, customer records, or lead
content were collected. This document records observed runtime metadata; it is
not a replacement Compose file or an instruction to restart services.

## Containers and source-of-truth labels

All seven containers were running and attached to `constructive-asmet-local_default`.
Six carry the main Compose file `/opt/constructive-asmet/docker-compose.constructive-local.yml`;
the source worker was created from a separate release checkout. The temporary
runtime overlay below was referenced by labels but its file is not available
for a reproducible release definition.

| Service / container | Local image ID (`docker inspect .Image`) | Published ports | Mounts | Declared `depends_on` | Compose source |
| --- | --- | --- | --- | --- | --- |
| `frontend` / `constructive-asmet-local-frontend-1` | `sha256:37835d1e816a076738c0333b690a37cc63e84b2a8bae717793652bd883a1ec33` | `127.0.0.1:3000`, `127.0.0.1:3005` → 3000 | none | backend healthy | main file + missing `/tmp/rd-deploy.9G8LLe1X/runtime.yml` |
| `scout-frontend` / `constructive-asmet-local-scout-frontend-1` | `sha256:b76fd58a26e951d18311a4f412c8c354a231dc8e73ccbf1850c89f2a9943506c` | `127.0.0.1:3001` → 3000 | none | none | main file |
| `backend` / `constructive-asmet-local-backend-1` | `sha256:91dd1de400474ade6c8430e09b198c89e150be847452488322c63dd61fca78a5` | container port 8000; no host publication | `constructive_asmet_local_telegram_sessions` → `/var/lib/lead-hunter/telegram-sessions` | none recorded | main file + missing runtime overlay |
| `db` / `constructive-asmet-local-db-1` | `sha256:cf78e76683b9ca8c5733cbbdce6c9262b45b6767934dd0a95e671f9a0fc20685` | 5432/tcp internal | `constructive_asmet_local_postgres_data` → `/var/lib/postgresql/data` | none recorded | main file |
| `redis` / `constructive-asmet-local-redis-1` | `sha256:ff02b58f971e7d7d156a1267e283fcbbeee91773b6aa36c49dac28ecfe28eadf` | 6379/tcp internal | `constructive_asmet_local_redis_data` → `/data` | none recorded | main file + `docker-compose.remote.yml` |
| `asmet` / `constructive-asmet-local-asmet-1` | `sha256:e348ca89e46d15fe25b2f8130ec3b51e6f040c37becf9b0052181d1d9df8a791` | none | shared Telegram-session volume | backend healthy | main file |
| `scout-source-worker` / `constructive-asmet-local-scout-source-worker-1` | `sha256:bb3ed4d08aad5495caea8335b1644b9f8ec68905575e484e47b44a905d258a70` | none | shared Telegram-session volume | backend and db healthy | `/opt/constructive-asmet/releases/codex-current-20261031-142746/docker-compose.constructive-local.yml` |

The configured environment-file path label is
`/opt/constructive-asmet/.env.constructive.local`; only the path was recorded,
never its contents. Container `Entrypoint`/`Cmd` were observed as standard
Node/uvicorn/Postgres/Redis/Python service commands; no environment values were
printed.

## Host proxy and dependency notes

- Nginx is a host service, not an eighth container in this inventory. The
  active `/scout/` upstream was previously confirmed as `127.0.0.1:3001` and
  the current `nginx -T` output also contains proxy routes to port 3001.
- `backend`, `db`, `redis`, and both frontends share the same Docker network.
- Backend, ASMeT, and source worker share the Telegram-session volume.
- The labels declare health dependencies only for frontend → backend,
  ASMeT → backend, and source worker → backend + db. They do not establish a
  safe whole-stack restart order, especially with a missing runtime overlay
  and a second Compose checkout for the worker.

## Operational boundary

Do not synthesize a unified production Compose file from these observations.
The missing `/tmp/rd-deploy.9G8LLe1X/runtime.yml` and split worker checkout
must be recovered or explicitly replaced by the deployment owner before a
reproducible release or rollback runbook can be approved. This inventory did
not restart, modify, or deploy any production service.
