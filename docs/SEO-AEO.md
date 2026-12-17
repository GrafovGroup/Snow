# Snow.ca search and answer audit

**Start a rebuild from the [page inventory](pages.csv).** The [sitemap](../site/sitemap.xml) lists 2,972 distinct URLs. Snow.ca also served **837 pages outside the sitemap**, including 800 English pages about local insurance, equipment listings and weather. All 3,809 pages returned HTTP 200, named themselves as canonical and had distinct titles, descriptions and main-text digests. Keep the extra pages available for review before deciding which to republish.

[Search the archive](lookup.html) · [URL map](url-map.csv) · [Links to review](link-issues.csv) · [Questions and answers](questions.csv) · [Services](services.csv) · [Product prices](products.csv) · [Image dimensions](images.csv)

This audit describes the HTML, metadata and responses saved on December 16, 2026 in Toronto. It cannot establish search-engine indexing, rankings, traffic or AI citations. The original responses preserve the issues described below.

## Which URLs to preserve

| Page language | Listed, index | Outside sitemap, index | Outside sitemap, noindex | Total |
| --- | ---: | ---: | ---: | ---: |
| English | 2,636 | 805 | 2 | 3,443 |
| French | 336 | 28 | 2 | 366 |
| **Both** | **2,972** | **833** | **4** | **3,809** |

- **Review 800 pages that have neither a sitemap entry nor a link path from home.** Each of 80 cities has 31 English topics in the sitemap and ten more outside it. The extras cover three insurance topics, two equipment marketplace topics and five weather topics. For example, `/toronto/snow-forecast` has a unique title but repeats the FAQ from `/toronto/snow-removal` and links to a missing equipment rental page. Assess usefulness and traffic before adding these pages to a new sitemap. The [local topic list](../archive/content/local-topics.json) and [city records](../archive/content/cities.json) identify the underlying content.
- **Check 33 other pages that request indexing outside the sitemap.** These comprise the English rental directory, four English resource sections, four French resource sections, seven French articles, four French insurance details and 13 French regional tender pages. The four English resource sections have no link path from home.
- **Retain four indexing exclusions.** The account entrances `/cabinet` and `/fr/cabinet` specify `noindex, nofollow`. The marketplace entrances `/marketplace` and `/fr/marche` specify `noindex, follow`. All 3,805 other pages specify `index, follow` with large image previews and unrestricted snippet and video lengths. These values are from the saved HTML. The local preview adds a protective `noindex, nofollow` response header.
- **Deduplicate the sitemap.** All 2,973 entries returned self-canonical content, with `/fr` listed twice. Among the 2,972 distinct addresses, 2,964 share one December 1 timestamp and eight use May 20. All 11 English articles give May 20 as the structured modification date. Check the three later sitemap dates against editorial records.

## Internal navigation

Following ordinary HTML links from either homepage reaches 932 paths in at most four clicks. The other **2,877 paths** include **2,073 listed in the sitemap**. First improve links from city directories and relevant national sections. For example, the city rental pages have 623 addresses and only three can be reached from home.

| Section | English | French | In sitemap | Noindex | No path from home |
| --- | ---: | ---: | ---: | ---: | ---: |
| Home, hubs and company | 14 | 14 | 27 | 0 | 0 |
| Legal | 2 | 2 | 4 | 0 | 0 |
| Marketplace and account entrances | 2 | 2 | 0 | 4 | 0 |
| Regional tenders | 13 | 13 | 13 | 0 | 0 |
| Resource sections | 4 | 4 | 0 | 0 | 4 |
| Articles | 11 | 7 | 11 | 0 | 0 |
| National services | 10 | 10 | 20 | 0 | 0 |
| National equipment | 6 | 6 | 12 | 0 | 0 |
| National supplies | 8 | 8 | 16 | 0 | 0 |
| National rentals | 7 | 7 | 14 | 0 | 0 |
| National insurance | 3 | 4 | 3 | 0 | 0 |
| National technology | 3 | 1 | 4 | 0 | 0 |
| City hubs | 80 | 9 | 89 | 0 | 0 |
| City services | 800 | 90 | 890 | 0 | 314 |
| City equipment | 480 | 54 | 534 | 0 | 484 |
| City supplies | 640 | 72 | 712 | 0 | 655 |
| City rentals | 560 | 63 | 623 | 0 | 620 |
| City insurance | 240 | 0 | 0 | 0 | 240 |
| City marketplace | 160 | 0 | 0 | 0 | 160 |
| City weather | 400 | 0 | 0 | 0 | 400 |
| **Total** | **3,443** | **366** | **2,972** | **4** | **2,877** |

In [pages.csv](pages.csv), `clicks` measures the shortest link path. The `same_language_clicks` field restricts each step to one language and reaches the same pages. A blank means the scan found no route. This calculation groups queries under their base path and excludes metadata, sitemaps, forms and JavaScript-only actions. Some isolated pages still link to one another. Of the 2,877 unreachable paths, 2,448 have no incoming link from another page in the same language.

## Broken links and candidate repairs

The [link report](link-issues.csv) records **867 source pages linking to 20 destinations that returned HTTP 404**. Filter `issue` to `anchor destination`. Twelve targets have direct alternatives, seven have broader topic pages and one has a related product page. The proposed URLs all returned 200. Check `suggestion_type` before using a suggestion as a redirect.

| Source pages | Broken destinations | Recommended treatment |
| ---: | ---: | --- |
| 800 English city pages outside the sitemap | 10 | The shared breadcrumb sends insurance, marketplace and weather topics to `/equipment/rentals/`. Move the three insurance links to their matching `/insurance/` pages. Consider `/technology/weather-intelligence` for weather and `/marketplace` for listings only where the destination meets the visitor’s need. |
| 63 French city rental pages | 7 | Remove the repeated location prefix. For example, change `/fr/equipement/location/location-bobcat` to `/fr/equipement/location/bobcat`. |
| 4 English articles | 3 | Link to `/equipment/rentals/snow-blower` and `/equipment/rentals/skid-steer`. The shovel guide already links to a purchase page. Confirm that shovel rentals exist before retaining its separate rental call to action. |

**Correct the structured breadcrumbs separately.** On 870 pages, at least one breadcrumb URL returned 404. These include the 863 city links above and all seven English national rental pages. For example, both the final breadcrumb and the Service URL on `/equipment/rentals/bobcat` omit `/rentals`. Another 3,280 English city-topic pages end their structured trail at the city hub. Add the current topic as the last item if the trail should identify the page itself.

**Restore keyboard navigation.** Every page includes a skip link to `#main`, but only the two homepages have a matching ID. Assign that ID to the main landmark in the shared templates and check keyboard focus in both languages.

The archive records 174 HTTP 404s in total. Besides the 20 linked paths above, seven addresses appear only in rental metadata and 92 are language alternates. The other 55 came from additional checks, including 35 older city image paths. A recorded 404 alone does not show that a visitor encountered a broken link.

**Five page paths were intentionally left untested.** The site's [crawler rules](../site/robots.txt) exclude marketplace subpages, account subpages and the two storefronts. Four destinations occur in HTML links and appear in the report as `untested anchor` with no HTTP status. They are `/marketplace/used-snow-equipment`, `/cabinet/account`, `/merch` and `/fr/boutique`. The French account path `/fr/cabinet/compte` occurs in browser code. None of the five counts as a 404. The archive also omits the excluded `/api/` endpoints.

## Language links and quote forms

| Hreflang result | English | French | Total |
| --- | ---: | ---: | ---: |
| Reciprocal translations | 337 | 337 | 674 |
| Opposite-language URL returned 200 without a matching return pair | 10 | 27 | 37 |
| Opposite-language URL returned 404 | 90 | 2 | 92 |
| No opposite-language alternate declared | 3,006 | 0 | 3,006 |

- **Use the verified translations first.** Of the 674 pages in reciprocal pairs, 640 send the language control somewhere other than the declared translation. For instance, on `/montreal/snow-removal`, the French switch goes to the French homepage. The page’s alternate points to `/fr/montreal/deneigement`, which points back. Filter [pages.csv](pages.csv) to `reciprocal=True` and `switch_matches=False` for the full set.
- **Review the 129 nonreciprocal cases before changing switches.** Among the 92 failed alternates, 90 come from the ten additional city topics across Québec’s nine cities. The other two come from French pages. The English snow-shovel buying guide exists under `/resources/guides/` instead of the advertised `/resources/how-to/`. No matching page was found for `/insurance/winter-property-insurance`. Check the 37 live but unpaired links individually. For example, French regional tender pages identify English regional pages that omit the French alternate.
- **Check French calls to action.** On 109 French service and city pages, `/quote?lang=fr` serves English HTML and names `/quote` as canonical. Use `/fr/soumission` to keep visitors in French. The [quote form export](../archive/content/quote-form.json) preserves the public form fields.
- **Clean up visible copy.** The French crew page has a literal `Pens\u00e9` escape in its heading. Fifty French H1s use unaccented `Deneigement`. Review localized display text separately from the existing URL slugs.

All 3,809 pages supply an English alternate and an identical `x-default`. A blank `switch_matches` or `reciprocal` field in the inventory indicates that the page did not declare an opposite-language alternate. The control and metadata agree on 44 of the 803 pages that declare both languages. A matching control alone does not establish a reciprocal pair.

## Metadata and social previews

Every path has a nonempty title and description, one nonempty H1, one matching canonical URL, consistent HTML language and Open Graph locale, and a Google site verification tag. Open Graph URLs match the canonical URLs. All paths provide Open Graph and Twitter titles, descriptions and images, Open Graph image alt text and a Twitter card.

**Replace the generic English previews on 3,614 pages.** These pages share the same English social title, description and `og-default.webp` image, even on 319 French pages. For example, `/fr/montreal/deneigement` has a local page title and a national English social title. Generate social titles and descriptions from the localized page content.

Seven pages declare dimensions different from the [measured images](images.csv). The city directories and three legal pages declare `1280×854` for `city-canada-winter.webp`, which measures `1600×1067`. Both crew pages declare `1024×460` for `fleet-v2.webp`, which measures `1200×421`. The other 3,802 pages declare the measured dimensions.

The scan found 10,963 HTML image tags, all with alt attributes. Only the mobile hero images on the English and French crew pages have empty alt text. Confirm that they are decorative or that another element supplies the same information to screen readers.

## Structured answers, services and products

All captured JSON-LD blocks parsed successfully. The page counts include top-level objects and members of `@graph`, counting each type once per path.

| Type | Paths | Records to review |
| --- | ---: | --- |
| Organization and WebSite | 3,809 each | All use the same organization details. |
| BreadcrumbList | 3,781 | 870 paths have a missing destination. |
| FAQPage | 3,759 | 13,342 entries, including 3,106 distinct question and answer pairs. |
| Service | 3,396 | 6,756 objects, all on English pages. |
| Article | 11 | All 11 English articles. None of the seven French articles has an Article object. |
| Product | 9 | Nine English equipment and supply pages with CAD aggregate offers. |

### FAQ accuracy

The [answer export](questions.csv) preserves original text. The comparison removes HTML markup and ignores case, whitespace and punctuation. It compares each pair against the corresponding page’s HTML disclosure controls, including answers inside collapsed sections.

| Scope | FAQ entries | Distinct pairs | Matching HTML pairs |
| --- | ---: | ---: | ---: |
| English | 12,310 | 2,701 | 12,310 |
| French | 1,032 | 405 | 1,017 |
| Sitemap only | 10,052 | 3,106 | 10,037 |
| All pages | 13,342 | 3,106 | 13,327 |

- On `/fr/services`, `/fr/equipement` and `/fr/fournitures`, five structured answers each lack matching questions and answers in the main HTML. Publish the actual answers on those pages or remove the corresponding markup.
- All 800 additional city pages repeat their city’s snow-removal questions and answers in the same order. The 3,290 repeated entries explain why the sitemap covers every distinct FAQ pair. Review each topic for relevance. The Toronto storm-tracker page, for example, answers a question about the de-icer used in Toronto.
- Twenty-eight answers contain literal double asterisks in JSON-LD. Preserve the intended emphasis in visible copy and remove Markdown markers from the structured text.

### Service and offer accuracy

The [service inventory](services.csv) records two Service objects on each of the 80 English city hubs and 3,280 English city-topic pages. On `/toronto/snow-removal`, one object names the city and its province separately and another combines both in one field. Reconcile the descriptions and service areas. Use one stable identity per service and location where both objects describe the same offering.

**Six of the nine advertised ranges differ numerically from the visible price ranges.** The [product inventory](products.csv) compares the low and high amounts against each displayed range. The source does not always identify the pricing unit or condition in the offer. Check these details before changing values.

| Product | JSON-LD range in CAD | Visible range in CAD |
| --- | ---: | --- |
| Salt spreaders | 400–4,500 | 250–11,000 |
| Snow pushers | 1,800–6,800 | 3,800–14,500 new |
| Snow shovels | 25–90 | 15–220 |
| Ice melt | 220–850 | 15–45 per 20 kg bag |
| Magnesium chloride | 550–950 | 550–1,100 per tonne dry |
| Rock salt | 180–320 | 180–420 per tonne |

## Crawler instructions and public claims

The [crawler file](../site/robots.txt) has a wildcard group and 20 named groups with identical exclusions covering API, account, marketplace and merchandise routes. Preserve the exact prefixes. For instance, `/marketplace/` excludes child paths, while the public `/marketplace` entrance supplies its own `noindex` directive. The [English AI guide](../site/llms.txt) was available. The tested `/fr/llms.txt`, `/llms-fr.txt` and `/llms-full.txt` returned 404.

Resolve these differences before reusing the existing copy or structured data.

- **Company identity.** The Organization markup names Snow.ca Operations Inc. and gives 2024 as its founding date. The English terms, privacy notice and AI guide identify Snow Canada Holdings Inc. The guide describes the national platform as operating since 2020. Confirm the legal entity, founding date and platform launch separately.
- **Open tenders.** Both homepages mention 45 open tenders and the French tender page says 45+. The English tender feed reported zero open tenders at capture time. Use one source for these counts and retain the update time.
- **Contact hours.** The homepages promote round-the-clock winter phone coverage. The English contact page distinguishes a public line from 7 a.m. to 11 p.m. Eastern and 24-hour emergency dispatch for active contracts. Carry this distinction through the homepages and the AI guide.

To regenerate the CSVs and lookup locally, run `python3 tools/images.py`, `python3 tools/audit.py`, `python3 tools/url_map.py` and `python3 tools/lookup.py` in that order. The [verification notes](VERIFICATION.md) describe the capture checks. Keep a separate record of historical traffic, backlinks and redirects before changing public routes.
