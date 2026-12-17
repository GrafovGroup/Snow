# Snow.ca website archive

Captured December 16, 2026 in Toronto. This copy preserves **3,809 public pages** with their original HTML, images, scripts, styles, fonts, search metadata and structured answers. All 3,443 English and 366 French pages opened offline in Chrome at both desktop and mobile sizes.

[Search and answer audit](docs/SEO-AEO.md) · [Page inventory](docs/pages.csv) · [URL map](docs/url-map.csv) · [Editable content](archive/content/README.md) · [Restoration guide](docs/RESTORE.md) · [Verification results](docs/VERIFICATION.md)

**Use the page inventory when planning a rebuild.** The sitemap lists 2,972 distinct URLs. Another 837 pages were available outside it, including ten additional topics in each of 80 cities. Review the [link report](docs/link-issues.csv) for 20 broken destinations and 92 unavailable language alternates. The audit distinguishes matching replacements from broader topics.

## Browse the copy

Extract the ZIP or clone the repository. From the folder containing this README, run the following with Python 3.9 or later. The tools use only the standard library.

```sh
python3 tools/verify.py
python3 tools/preview.py
```

Open the [local URL index](http://127.0.0.1:8787/_offline/urls), [English homepage](http://127.0.0.1:8787/), [French homepage](http://127.0.0.1:8787/fr) or [Montréal snow removal](http://127.0.0.1:8787/fr/montreal/deneigement). The [standalone index](docs/lookup.html) also searches directly from disk. Its links use the local server. Stop the server with Ctrl+C.

The preview keeps form submissions, analytics and live weather requests offline. It restores the contrast of the homepage quote buttons and labels the captured forecast. The saved responses retain the original presentation. External links, email addresses and phone numbers can still open other sites or apps.

[English desktop](docs/previews/home-en.png) · [French mobile](docs/previews/home-fr-mobile.png)

![Snow.ca in the offline desktop preview](docs/previews/home-en.png)

## What was saved

| Material | Location |
| --- | --- |
| 3,809 pages with titles, descriptions, headings, canonical URLs, language alternates, social previews, directives and internal links | [HTML](site/) · [Page inventory](docs/pages.csv) |
| 36 editable JSON files covering page copy, city and topic data, articles, tables, menus and form choices | [Content guide](archive/content/README.md) · [Page lookup](archive/content/page-index.json) |
| 13,342 structured FAQs, 6,756 Service objects and nine Product offers | [Questions and answers](docs/questions.csv) · [Services](docs/services.csv) · [Prices](docs/products.csv) |
| 161 source graphics, two versioned icon URLs and 1,252 responsive image URLs | [Image inventory](docs/images.csv) · [Photography](site/images/) · [Responsive copies](archive/variants/) |
| 20 scripts, two stylesheets and 11 fonts | [Browser assets](site/_next/static/) |
| 9,262 URL records including 1,953 quote selections, redirects, host samples, errors and discovery files | [URL map](docs/url-map.csv) · [Routing](archive/routing.json) · [Quote form](archive/content/quote-form.json) |
| 10,710 saved responses with selected headers and SHA-256 digests, plus second reads and all 132 differing bodies | [Manifest](archive/responses.jsonl) · [Comparison](archive/recheck.csv) · [File checksums](SHA256SUMS) |

One 640-pixel insurance image request timed out repeatedly. Its 1,280 × 960 original and seven other widths are saved. The preview serves the original for that request. Five paths excluded by the site's crawler rules are listed in the [audit](docs/SEO-AEO.md).

## Before closing the hosting account

**Back up the editable Next.js project, deployment settings, databases, leads and server-side integrations separately.** The archive covers what the public site served. Follow the [restoration guide](docs/RESTORE.md) before switching hosts or retiring the current site.
