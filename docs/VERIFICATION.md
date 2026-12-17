# Snow.ca recovery checks

**All 3,809 page addresses returned HTTP 200 and opened in Chrome on desktop and mobile.** The first capture ran from 01:15:06 to 01:22:08 UTC on December 17, 2026. That was the evening of December 16 in Toronto. The second pass ran from 01:17:46 to 01:24:35 UTC, always after the original request for that URL.

## Compare the two captures

The [manifest](../archive/responses.jsonl) and [repeat checks](../archive/recheck.csv) cover 10,710 public requests each. All response statuses, redirect locations, content types and HTTP robots directives agreed. SHA-256 values cover the response body after HTTP decompression.

| Comparison | Responses |
| --- | ---: |
| Identical response body | 10,578 |
| Only embedded Next.js data changed | 52 |
| Weather readings and embedded Next.js data changed | 80 |

The [repeat ZIP](../archive/changed-responses.zip) contains the second copy of every body that changed. The verifier compares the two versions after excluding only the Next.js stream scripts, then the temperature and weather summary if needed. All other HTML matched byte for byte, including the search and structured data.

## Coverage and exceptions

- The archive includes 7,220 successful responses, 14 HTTP-to-HTTPS redirects, 3,302 trailing-slash redirects and 174 observed 404s. All redirect destinations have successful responses. The seven HTTPS www samples matched their bare-domain counterparts. The [audit](SEO-AEO.md) explains which errors were linked from content and which came from additional checks.
- The sitemap has 2,973 entries, including a second entry for `/fr`. All 2,972 distinct addresses are in [pages.csv](pages.csv). Another 837 self-canonical pages were found through links, metadata, client data and city/topic combinations.
- An independent pass through 5,955 HTML responses checked navigation, social tags, images, embedded Next.js data and 16,933 JSON-LD scripts. Of 5,752 distinct internal anchor destinations, 5,728 returned 200, 20 returned 404 and four were excluded by crawler rules. A fifth excluded destination appeared in client code. The [audit](SEO-AEO.md) names the exclusions. The capture did not request private data or submit forms.
- All 138 source images used by the responsive markup are present. Of 1,253 requested image sizes, 1,252 returned successfully. The request for `/images/hero/insurance-commercial.webp` at width 640 and quality 75 repeatedly timed out. The archive keeps the original and seven other sizes. The preview falls back to the original at 1,280 × 960. The failed request has no invented HTTP response in the manifest.
- Chrome decoded all 161 source graphics, both versioned icons and all 1,252 saved image variants. Their SHA-256 values matched the manifest. The fallback separately decoded and matched the original digest. Duplicate variant bytes share one ZIP member, leaving 970 distinct responsive payloads in 17 ZIPs.
- The URL lookup passed checks at 360 pixels from disk and 1,120 pixels from the local server. Tests covered the count of 9,262 records, pagination, accented searches, local links and filters for listed pages, missing translations, alternatives and unreachable pages.

## Offline browser checks

Chrome 159 opened the local preview with external requests blocked. The page checks used an English Canadian browser in UTC, skipped speculative prefetches and loaded lazy images. Interactive tests used English and French Canadian browser settings in Toronto time with prefetching enabled.

| Check | Result |
| --- | --- |
| Desktop at 1,440 × 1,000 | All **3,809 content paths** loaded with their saved titles and languages, a main heading and no horizontal overflow. Chrome decoded 10,963 image instances. The first 2,862 pages used the original image files while responsive sizes were being collected. |
| Mobile at 390 × 844 | All **3,809 content paths** matched the desktop titles, languages and main headings. Chrome decoded all 10,963 image instances with no horizontal overflow. |
| Navigation | Across 84 visits to 32 addresses, tests covered four menus, language changes, all four homepage audience tabs in each language and screen size, 16 FAQ expansions, two desktop theme switches, city links, equipment, guides, tenders and insurance. |
| Broken links | Chrome reproduced all 20 missing anchor destinations and 92 missing language alternates. The suggested destinations for all 20 broken links loaded with HTTP 200. Some lead to broader topics. See the [link report](link-issues.csv). |
| Quote links | Chrome opened all **1,953 query records**. The 1,940 product links displayed the requested item, and the 12 property choices selected the correct options. Chrome normalizes apostrophes in 21 St. John’s links to `%27`, giving 1,919 distinct product addresses. The remaining link, `/quote?lang=fr`, displayed the English form. |
| Quote forms | All six homepage property choices, both blank Continue links and four redirects with selections worked. Each empty form flagged eight required fields. No request was submitted. |
| Images, fonts and weather | Both homepages loaded Geist and Geist Mono and decoded 22 images each. The radar showed an offline message on all 84 navigation visits. The local weather refresh retained the captured conditions. |

The [English desktop](previews/home-en.png) and [French mobile](previews/home-fr-mobile.png) screenshots show the preview with archived weather labels and readable quote controls. The original stylesheet gives the Continue link the same text and background colour. The preview corrects its contrast without changing the archived file.

**Original navigation issues.** All 3,809 language switches lead to saved pages. Of the 803 pages with an alternate in the other language, 44 switches matched that address, 667 led elsewhere despite a working alternate, and 92 declared alternates returned 404. The skip link points to `#main` on every page, but only the two homepages have that target.

## Repeat the offline checks

From the folder containing the README, run `python3 tools/verify.py` with Python 3.9 or later. This checks [the file digests](../SHA256SUMS), original response bodies, second readings, redirects, image dependencies, search reports, URL index and editable exports. It starts a temporary server on loopback, replays all 10,689 primary HTTPS responses and checks the Next.js navigation stream for the 3,809 pages and 1,953 form selections. Host and protocol samples are verified from disk. No live site access is needed.

The Chrome and live network tests were separate capture-time checks. See the [restoration guide](RESTORE.md) for the private services, historical data and application source to recover separately.
