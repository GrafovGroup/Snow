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

The [PHP 8.1+ receiver](server/submit.php) accepts HTTPS POSTs from Snow.ca only. The [browser script](assets/site.js) sends multipart requests, retains unsent input on failure and confirms only a successful save. The receiver checks the request origin, fields, file types and limits. Up to five JPEG, PNG or WebP photos of 5 MiB each are accepted for a quote. Old quote, contact and notification API paths route to the same handler.

Each request is stored under the hosting account's private `~/.snow-ca/` folder, in a separate directory containing `request.json`, optional pictures, and `mail-status.txt`. Enable hidden files in cPanel to access it. Keep the directory mode at 0700 and files at 0600. Have the account owner monitor the inbox and establish retention and backup schedules. Do not put lead data, photos or mail configuration in Git, public folders or release ZIPs.

For operator emails, configure one confirmed address in a private `recipient.txt` inside that directory, or set a server-side `SNOW_RECIPIENT`. Without a recipient, the site retains the request in capture-only mode. A queued mail status indicates acceptance by the host's local mail process. Verify actual delivery separately. Attachments remain private. No previous form database, live client accounts or analytics credentials were part of the public capture.

## Additional checks

```sh
python3 tools/verify.py
python3 rebuild/tests/routes.py --apache
python3 rebuild/tests/forms.py
node rebuild/tests/interactions.cjs --proofs
```

The route fixture needs Apache 2.4 and OpenSSL. The form tests use the PHP CLI with simulated email and temporary storage. Set `PHP` to a CLI binary if necessary. Browser tests use Node, Playwright and Chrome. Use `CHROME_PATH` to specify an executable. Browser requests, including all form tests, are intercepted locally.

## WHC release

1. Save the current web records and retain the old host for rollback. Keep the existing registrar, nameservers, mail and verification records. Check the dedicated Snow.ca document root and remote email routing in cPanel.
2. Upload `out/Snow-WHC-staging.zip` outside the document root and extract it only into the Snow.ca folder. Staging includes a noindex response header and supports direct HTTP checks. Verify with `python3 rebuild/tests/hosting.py --staging WHC_WEB_IP` using the web address shown by cPanel.
3. Confirm certificate coverage for both domain names. Point the apex web record to WHC and keep www as a CNAME to the apex. Extract `out/Snow-rules-production.zip` in the same root to enforce HTTPS and remove staging headers. For subsequent releases use `out/Snow-WHC-production.zip`, which includes the production rules.
4. Run `python3 rebuild/tests/hosting.py --origin WHC_WEB_IP` and repeat without the override using public DNS. Verify the form endpoint, inbox delivery and both hostnames before retiring previous hosting. Keep the certificate validation directory intact. If a cutover fails, restore the former apex address while that origin is still available.
