# Snow.ca · Polar

[Desktop](previews/desktop.jpg) · [Mobile](previews/mobile.jpg) · [Français](previews/french.jpg) · [Services](previews/services.jpg) · [Montréal](previews/montreal.jpg) · [Quote form](previews/quote.jpg) · [Polar logo](ice-crystal/01-polar/logo-standard.svg)

This is the source for the bilingual rebuild. The [December 16 capture](../README.md), including its original HTML and checksums, remains independent. Only the generated WHC release belongs in the public document root.

## Build and preview

Use Python 3.9 or newer from the repository root. The build uses the Python standard library, the original local images, fonts and content, and the files in this folder. It replaces only the generated document root under `rebuild/out/public`.

```sh
python3 rebuild/build.py
python3 rebuild/tests/audit.py
python3 rebuild/tests/routes.py --public rebuild/out/public
python3 rebuild/preview.py
```

Open the [English homepage](http://127.0.0.1:8798/), [French homepage](http://127.0.0.1:8798/fr), or [Montréal quote](http://127.0.0.1:8798/fr/soumission?city=Montr%C3%A9al). The loopback preview disables submission and indexing. Use `--assets` for a local stylesheet refresh or `--sample / /fr /services` for selected page edits. Rebuild without options for a release.

## Editing

- [Templates](templates.py) handle home, site navigation, contact and quote requests. [Interior pages](pages.py) render the other 3,803 pages from the [archive](../archive/content/README.md), [topic copy](content/topics.json), [guide copy](content/guides.json) and [local forecasts](content/weather-links.json).
- [Polar](ice-crystal/01-polar/) is the chosen logo. Its outlined SVGs work without a font installation. The [hero](assets/polar.webp) is an AI-generated illustration of a plow working at dusk. It does not document an operator or an actual vehicle in the fleet. The remaining photos come from the prior website.
- [Search and release logic](seo.py) generates canonical links, bilingual alternates, social previews, breadcrumbs, structured answers, sitemaps and [routing](server/htaccess). Advance `RELEASE_TIME` for each new deployment to avoid stale compressed files.
- All 3,809 paths are retained. Each of the 365 verified language pairs links both ways. For content available in one language, the switch leads to an appropriate directory. The sitemap contains 3,805 pages. Account and marketplace entrances in both languages remain excluded.
- Weather links open the [English](https://weather.gc.ca/canada_e.html) and [French](https://meteo.gc.ca/canada_f.html) Environment Canada forecasts. Regional tender directories point to purchasing portals. Verify current offers, prices and deadlines at the source. No snapshots are presented as live feeds. The account, apparel and marketplace pages take expressions of interest. The earlier dated legal text is identified separately from the current data handling notice and needs owner review.

## Quote requests, messages and signups

All ten English and French forms use the [Snow.ca Formspree workflow](https://formspree.io/forms/xqpbdvav/workflow). The verified notification address is `info@snow.ca`. Manage the recipient in Formspree. The public endpoint is defined once in [seo.py](seo.py). The account’s submission archive and spam filtering are enabled. Check the Formspree dashboard for submissions, spam, file storage and account limits.

[templates.py](templates.py) builds multipart HTML POST forms with a localized subject, request type, page, language and a spam trap. They support ordinary HTML submission without JavaScript. The [Vanilla JS handler](assets/site.js) uses the browser’s FormData and fetch APIs for inline feedback, field validation and duplicate-click prevention. It preserves input if delivery fails or cannot be confirmed. Quote requests can include up to five JPEG, PNG or WebP photos of 5 MiB each. Browser checks are for user feedback. The receiving service controls server-side acceptance.

Production allows Formspree in both the form and connection policies. The legacy POST paths `/api/quote`, `/api/contact` and `/api/notify` issue a 307 to the same endpoint, dropping URL parameters. The old PHP receiver is retired. New submissions go directly to Formspree. Keep customer data, credentials, private keys and hosting backups out of Git and release archives.

## Additional checks

```sh
python3 tools/verify.py
python3 rebuild/tests/routes.py --apache
node rebuild/tests/interactions.cjs --proofs
```

The route fixture needs Apache 2.4 and OpenSSL. Browser tests use Node, Playwright and Chrome. Use `CHROME_PATH` to specify an executable. All form submissions in the test suite are intercepted locally. The `--proofs` switch refreshes the preview images. Use `--forms-only` to skip the layout checks. A live submission creates a real Formspree record and email.

## WHC deployment

1. Keep the GoDaddy registration, existing nameservers, mail and verification records in place. The apex A record sends web traffic to WHC and www is a CNAME to the apex. Keep cPanel mail routing set to Remote Mail Exchanger.
2. Build and test the release. Back up the previous document root. Upload `out/Snow-WHC-production.zip` outside the web root and extract it into the dedicated Snow.ca folder. Include the hidden `.htaccess` and preserve the certificate validation directory. When upgrading from the PHP preview, move its `submit.php` and `.user.ini` out of the document root.
3. Use `out/Snow-WHC-staging.zip` only on an isolated host. Its rules disable indexing and Formspree access. Check it with `python3 rebuild/tests/hosting.py --staging WHC_WEB_IP`. The production rules ZIP alone is sufficient only when every other file already matches the same release.
4. Verify coverage for both names with `python3 rebuild/tests/hosting.py --origin WHC_WEB_IP` before switching traffic to a new host. Run `python3 rebuild/tests/hosting.py --all` using public DNS after deployment. The checks use validated TLS and read-only requests. If rollback is needed, restore the last known good production package or the former web address while its host remains available.

## HTTPS maintenance

The December 19, 2026 launch certificate covers [snow.ca](https://snow.ca/) and [www.snow.ca](https://www.snow.ca/). It expires March 19, 2027. The initial issuance used a WHC-generated signing request and temporary DNS challenges at GoDaddy. That manual issuance has no local renewal job. Check WHC AutoSSL status for both names by February 17, 2027. If WHC has not renewed the certificate, arrange renewal in cPanel before expiry. Recheck the public certificate dates and redirects for both hostnames after renewal.
