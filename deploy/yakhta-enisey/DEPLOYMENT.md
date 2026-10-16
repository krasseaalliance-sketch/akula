# Yacht booking widget deployment

This directory is a staging artifact. It is not copied to `/var/www/yakhta-enisey` automatically.

The current Regoblak yacht site is static at `/var/www/yakhta-enisey` and its nginx file has no CORE proxy. Before publication:

1. Apply migration `0067_yacht_booking` to an isolated staging database and seed a workspace, yachts, public-price flags and captain assignments.
2. Verify the actual CORE upstream port/container network from the deployed compose configuration. Replace `__CORE_BACKEND_PORT__` in the nginx template only after that check.
3. Add `booking-widget.css` and `booking-widget.js` to the static site and place one widget root in each yacht card:

```html
<div data-yacht-booking data-yacht-id="<public-yacht-id>" data-api-base=""></div>
```

4. Run `nginx -t`, browser checks on desktop/mobile and the booking scenario suite against staging.
5. Obtain separate confirmation before changing the live nginx config or copying files to the live site.

The bundle contains no credentials, internal cost fields or payment secrets.
