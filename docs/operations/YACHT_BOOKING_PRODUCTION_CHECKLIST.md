# Yacht booking production gate

Production publication is blocked until every item is explicitly checked:

- [ ] Local migration chain is reconciled with the Regoblak deployed head (`0072_event_core_business_contours`).
- [ ] Staging PostgreSQL migration and exclusion constraint pass.
- [ ] Captain MAX recipient/channel is verified; current code only guarantees plain text plus secure links.
- [ ] Public yacht card HTML hooks and yacht IDs are mapped in the real static site.
- [ ] Nginx upstream port and container network are verified from the live compose configuration.
- [ ] Owner/admin workspace and permission assignments are verified.
- [ ] Internal cost is absent from public/captain responses, messages, action links, payment payloads and exports.
- [ ] Public price is explicitly enabled per yacht; no automatic margin/markup is used.
- [ ] Prepayment is server-calculated as exactly 30% of the stored public booking price and is shown to the client only after confirmation.
- [ ] Successful payment callbacks store amount, timestamp, provider event/payment identifier and status; captain responses contain none of these fields.
- [ ] Real payment provider is selected, signature contract is tested, and card data remains off-site.
- [ ] Notification retry/expiry worker is observed in staging.
- [ ] Desktop/mobile browser checks pass.
- [ ] Separate human confirmation authorizes the live migration, nginx change, static asset publication and payment activation.
