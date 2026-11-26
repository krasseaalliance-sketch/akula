# Scout source worker — sanitized observed configuration (2026-11-26)

Read-only runtime inspection through the configured SSH alias confirmed the
following service. This is a provenance record, **not** an executable Compose
file, a deployment instruction, or a complete production topology.

## Source and runtime identity

- Compose project: `constructive-asmet-local`
- Compose source: `/opt/constructive-asmet/releases/codex-current-20261031-142746/docker-compose.constructive-local.yml`
- Project working directory: `/opt/constructive-asmet/releases/codex-current-20261031-142746`
- Compose environment-file label: `/opt/constructive-asmet/.env.constructive.local`
- Container: `constructive-asmet-local-scout-source-worker-1`
- Container ID: `d00e16379dfb44f2ed0e936f333102a14c13d3b07a97fda2db760fe37437693c`
- Container image ID (`docker inspect .Image`): `sha256:bb3ed4d08aad5495caea8335b1644b9f8ec68905575e484e47b44a905d258a70`
- Compose image label: `sha256:2ac30b321277b3e5efec6833ea32b408833fee79071e3e60104ead3cede51aa7` (a separate label; not substituted for the inspected image ID)
- Command: `python -m app.scout_source_service`
- Restart policy: `unless-stopped`
- Published ports: none
- Network: `constructive-asmet-local_default` (default project network)
- Mount: named volume `constructive-asmet-local_constructive_asmet_local_telegram_sessions` at `/var/lib/lead-hunter/telegram-sessions`, read-write
- Compose dependencies: `backend` and `db`, each with `service_healthy`
- Build: context `.`, Dockerfile `backend/Dockerfile`

## Environment key names observed

Only names are recorded; no values, credentials, or tokens were read or
published:

`AI_MAX_TOKENS`, `APP_ENV`, `DATABASE_URL`, `HUNTER_OUTBOUND_DISABLED`,
`OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_ENABLED`, `OPENAI_MODEL`,
`REDIS_URL`, `SCOUT_FREELANCE_PAGES`, `SCOUT_INTENT_WORKERS`,
`SCOUT_LEGACY_RADAR_WORKERS`, `SCOUT_OPENAI_MAX_BATCH_SIGNALS_PER_CYCLE`,
`SCOUT_OPENAI_TIMEOUT_SECONDS`, `SCOUT_PUBLIC_HTTP_PROXY`,
`SCOUT_SOURCE_ADAPTERS`, `SCOUT_SOURCE_INTERVAL_SECONDS`,
`SCOUT_SOURCE_MAX_AGE_HOURS`, `SCOUT_SOURCE_MAX_AGE_MINUTES`,
`SCOUT_SOURCE_TIMEOUT_SECONDS`, `SCOUT_SOURCE_TIMEZONE`,
`SCOUT_SOURCE_WINDOW_END`, `SCOUT_SOURCE_WINDOW_START`,
`SCOUT_TELEGRAM_ACCOUNT_ENABLED`, `SCOUT_TELEGRAM_DISCOVERY_BATCH`,
`SCOUT_TELEGRAM_DISCOVERY_ENABLED`, `SCOUT_TELEGRAM_SOURCE_BATCH`,
`TELEGRAM_API_HASH`, `TELEGRAM_API_ID`,
`TELEGRAM_OPERATOR_NOTIFICATIONS_ENABLED`, `TELEGRAM_PROXY_HOST`,
`TELEGRAM_PROXY_PORT`, `TELEGRAM_PROXY_SECRET`,
`TELEGRAM_REAL_CONNECT_ENABLED`, `TELEGRAM_REAL_SEND_ENABLED`,
`TELEGRAM_SESSION_ENCRYPTION_KEY`, and `TELEGRAM_SESSION_ROOT`.

The Compose label identifies an environment-file path, but the inspected
service definition did not declare its own `env_file`; the effective
interpolation mechanism and full runtime overlay therefore require the
deployment owner to validate against the original launch command and Compose
sources. The temporary overlay `/tmp/rd-deploy.9G8LLe1X/runtime.yml` remains
unavailable. Do not use this record alone to recreate, deploy, or restart the
worker.

No production service or configuration was changed.
