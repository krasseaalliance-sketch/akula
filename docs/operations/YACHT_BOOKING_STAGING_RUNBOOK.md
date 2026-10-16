# Yacht booking staging runbook

## Current deployment boundary

The yacht site on Regoblak is static at `/var/www/yakhta-enisey`. CORE is a separate compose stack at `/opt/constructive-asmet`. The live nginx configuration currently has no booking API proxy. Do not copy the widget or edit nginx until the staging checks below pass and publication is separately approved.

## Staging sequence

1. Create an isolated PostgreSQL database and apply the booking migration after reconciling the local migration chain with the deployed CORE head. The server was observed at Alembic head `0072_event_core_business_contours`, while this checkout currently adds `0067_yacht_booking`; do not apply `0067` directly to the live database.
2. Seed one workspace, two active yachts, one captain assignment per yacht, and explicit public-price flags. Keep internal cost values synthetic in staging.
3. Configure a fake notification channel that records messages locally. Do not put a real MAX token in a test fixture.
4. Run the booking scenarios: free slot, two overlapping requests, captain confirm, captain decline, expired hold, repeated action link, failed notification/retry, transfer conflict, successful transfer, and payment-not-configured response.
   After confirmation, verify the client receives the public price and a server-calculated 30% prepayment amount; verify a payment callback records amount, timestamp, provider identifier and status.
5. Verify PostgreSQL exclusion constraint behavior with two concurrent sessions. The repository has a test that runs when `YACHT_BOOKING_TEST_DATABASE_URL` and `YACHT_BOOKING_TEST_YACHT_ID` are provided.
6. Verify the widget with the actual staging API base, keyboard navigation, 390px mobile viewport and desktop viewport. Confirm no internal cost is present in browser responses.
7. Render the owner admin list with an owner and an admin account, then verify a manager/operator receives 403 and a client/captain never receives internal-cost fields.
8. Run `nginx -t` against a temporary staging server configuration and verify certificate/SNI routing. Keep the live yacht nginx file unchanged.

## Rollback

Do not downgrade a live database after booking data exists. Disable the staging route, restore the previous static asset bundle, and preserve booking/audit rows for investigation. A production migration rollback requires a separately reviewed data-preserving migration.
