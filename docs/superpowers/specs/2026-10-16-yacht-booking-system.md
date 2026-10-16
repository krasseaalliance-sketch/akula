# Yacht Booking System — Audited Design

## Scope

Build a booking subsystem for `яхта-енисей.рф` while keeping the existing static yacht site and the existing Lead Hunter/Constructive product separate. The first implementation target is the CORE backend on the Regoblak server; production publication and real payments remain disabled until separately confirmed.

## Verified current state

- Regoblak SSH access is `root@194.67.92.77` through the local `regoblak-scout` SSH profile.
- The yacht site is static HTML/JS at `/var/www/yakhta-enisey` and is served by nginx from `/etc/nginx/conf.d/yakhta-enisey.conf`.
- The current nginx site has no API proxy for bookings.
- CORE runs from `/opt/constructive-asmet` with FastAPI, SQLAlchemy/Alembic, PostgreSQL, Redis and workers.
- The deployed database has no yacht, captain, booking, availability or payment-booking tables.
- MAX integration currently sends text and ingests webhook events; interactive captain buttons are not verified.
- No payment provider for yacht prepayments is verified in code or configuration.

## Design decisions

1. Add a bounded `yacht_booking` module to CORE rather than modifying Lead Hunter domain entities.
2. Use PostgreSQL row locks plus a PostgreSQL exclusion constraint over time ranges to prevent overlapping active holds and confirmed bookings.
3. Represent captain actions as one-time, hashed action tokens. The web action endpoint is the guaranteed fallback; a MAX button adapter is optional and may only be enabled after the actual MAX capability is verified.
4. Put outbound captain/client messages into a durable outbox with idempotency keys and retry metadata. A notification failure must not roll back a booking decision.
5. Define a payment-provider interface and an explicit `PAYMENT_NOT_CONFIGURED` state. No endpoint may report a payment as successful without a provider callback verified by signature and idempotency key.
6. The owner/admin-set public booking price is snapshotted on the request; the server calculates a 30% prepayment after confirmation. Verified callbacks persist the prepayment amount, timestamp, provider payment identifier, event identifier and status.
7. Reuse CORE authentication and workspace permissions for owner/admin screens. Captains do not need an admin account to act on a request.
8. Keep the public yacht site integration as a separate static widget asset and nginx/API deployment step; do not edit the production site during this implementation turn.
9. Treat internal owner cost as confidential: store it separately from the optional public price, expose it only through server-authorized owner/admin responses, and never include it in captain/client responses, notification payloads, action links, payments or exports.

## Status model

`PENDING_CAPTAIN -> CONFIRMED | DECLINED | EXPIRED`; `CONFIRMED -> PAYMENT_PENDING | CANCELLED`; `PAYMENT_PENDING -> PAID | PAYMENT_FAILED`; `CONFIRMED -> TRANSFER_PENDING -> CONFIRMED` for a yacht transfer. Terminal states cannot be changed by duplicate or delayed actions.

## Out of scope until explicit confirmation

- Publishing files to `/var/www/yakhta-enisey`.
- Applying migrations to the live Regoblak database.
- Sending real MAX/Telegram/WhatsApp messages.
- Enabling a real payment provider or charging a customer.
- Showing an unverified net-margin calculation.
- Sending or exposing internal cost to a captain or client.
