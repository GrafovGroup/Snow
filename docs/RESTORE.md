# Restoring Snow.ca

## Protect the material outside this archive

1. Export the editable Next.js project and Git history, original design files, lockfile, runtime versions, build commands and deployment configuration. Store account access and environment secrets privately.
2. Save the domain and DNS settings, host and proxy configuration, redirects, TLS renewal details, mail settings and any scheduled jobs.
3. Export lead and subscriber records, quote and notification handlers, delivery logs, CRM integrations and the sources for forecasts, tenders and availability. Test a private database restore. The public pages contain the browser side of these features.
4. Export historical landing pages, backlinks, crawl errors, search queries, traffic and conversions from server logs, search tools and analytics. Compare the results to the [URL map](url-map.csv) to find older addresses that public navigation no longer exposes.
5. Keep a separate copy of the dated ZIP and verify a clean extraction before retiring any systems. Keep private data out of this public repository.

## Inspect the recovery copy

Run these commands from the extracted Snow.ca folder with Python 3.9 or later.

```sh
python3 tools/verify.py
python3 tools/preview.py
```

Open the [local index](http://127.0.0.1:8787/_offline/urls). Search by city or page title and filter for pages outside the sitemap, missing translations or broken links with alternatives. If port 8787 is occupied, run `python3 tools/preview.py --port 8788` and use [this index](http://127.0.0.1:8788/_offline/urls). Press Ctrl+C to stop.

Use the preview for browsing. Opening the original HTML directly bypasses its local routing and privacy controls. During preview, plain HTTP reads return captured bytes. For browser requests the server adapts the analytics scripts, the weather display and the homepage quote controls. It reconstructs Next.js navigation data from each saved page, blocks submissions and adds a protective `noindex, nofollow` header. The preview binds only to this machine. Use synthetic test data. External destinations can leave the preview.

## Recover pages and assets

- Start with [pages.csv](pages.csv) and the [editable content guide](../archive/content/README.md). The page at `/fr/montreal/deneigement` has its original markup in [site/fr/montreal/deneigement/index.html](../site/fr/montreal/deneigement/index.html). Its editable record is listed in [page-index.json](../archive/content/page-index.json). Work on copies of the exports so the checksummed originals remain available.
- [responses.jsonl](../archive/responses.jsonl) maps full URLs to their saved paths, HTTP status, selected headers, byte count and SHA-256 digest. A path containing `!` identifies the ZIP before the delimiter and the exact member after it. Multiple requests can share the same bytes. [images.csv](images.csv) maps source graphics to the available responsive widths. Use the source graphics when regenerating variants.
- A [second read](../archive/recheck.csv) records each URL again. Where bytes changed, `repeat_member` identifies the second body in [changed-responses.zip](../archive/changed-responses.zip). The initial responses remain the source for the preview and page exports.
- The [routing observations](../archive/routing.json) include host samples and errors. Consult the [link report](link-issues.csv) before turning any observations into redirects. Distinguish exact replacements from broader suggestions. A test URL that returned 404 may never have been linked.
- Use the [quote export](../archive/content/quote-form.json) to reconstruct the fields, choices and validation. Compare [a product request](http://127.0.0.1:8787/quote?product=Bobcat%20Rental%20in%20Toronto) and the [French form](http://127.0.0.1:8787/fr/soumission). Reconnect quote delivery, notifications, radar tiles and weather updates on staging with test recipients and isolated credentials.

## Check a replacement on staging

1. Keep staging private. Compare all retained paths with original status codes, content, page language, headings, canonical URLs and indexing rules. Test bare-domain, www, HTTP and trailing-slash behaviour with query strings intact.
2. Review the [SEO and AEO audit](SEO-AEO.md) before deciding which of the 837 extra pages belong in a new sitemap. Review the 92 missing alternates and confirm translation pairs before changing language switches. Validate local pricing, service availability, dates and company identity against current business records.
3. Check navigation, skip links, image sizes, typography, FAQ expansion, menus, quote preselection and validation in both languages and on mobile. Verify that production weather data is current and that test leads reach their intended destination once.
4. Compare the [sitemap](../site/sitemap.xml), [crawler rules](../site/robots.txt), [AI guide](../site/llms.txt), structured data and social previews with the reviewed URL inventory. Carry forward deliberate indexing exclusions. Remove staging restrictions only from the approved production pages.
5. Retain the old deployment for rollback through the switch. Monitor missing URLs, redirects, quote delivery, search coverage and analytics after cutover. A public archive cannot preserve ranking or guarantee citations.

To regenerate the inventories on a working copy, run the following in order. The final command rewrites the editable exports.

```sh
python3 tools/images.py
python3 tools/audit.py
python3 tools/url_map.py
python3 tools/lookup.py
python3 tools/extract_client_data.py
```
