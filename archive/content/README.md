# Snow.ca editable content

These 36 UTF-8 JSON files preserve the copy from 3,809 public pages, including 3,443 English and 366 French pages. [Find a page by path](page-index.json) or search the [offline URL index](../../docs/lookup.html). The [page inventory](../../docs/pages.csv) contains search metadata.

## Find and edit a page

Look up a path without its query string in [page-index.json](page-index.json). Each entry gives the JSON filename and the record's position in the array, starting at zero. For example, `/montreal/skid-steer-rental` is in [Québec English](local-qc-en.json) and `/fr/montreal/location-mini-chargeuse` is in [Québec French](local-qc-fr.json). Both use the topic key `skid-steer-rental`.

The following example reads the French page from the repository root.

```python
import json
from pathlib import Path

folder = Path("archive/content")
index = json.loads((folder / "page-index.json").read_bytes())
entry = index["/fr/montreal/location-mini-chargeuse"]
page = json.loads((folder / entry["file"]).read_bytes())[entry["index"]]
print(page["heading"])
for section in page["sections"]:
    for block in section.get("blocks", []):
        if isinstance(block, dict) and "question" in block:
            print(block["question"], block["answer"])
```

Each page contains ordered sections from the original main element. Plain strings hold labels and layout text. Named fields distinguish headings, paragraphs, list items, buttons, tables and FAQ pairs. A section can also contain link labels, destinations and original image paths with alternative text. The conversion normalizes spacing and decodes HTML entities. Use the [original HTML](../../site/) to recover styling, inline emphasis or exact link placement.

The optional `otherLanguage` field is the source page's alternate language declaration. Some declarations point to a broader directory or a missing address. Check the [search audit](../../docs/SEO-AEO.md) and [URL map](../../docs/url-map.csv) before using them as navigation links.

| Page group | Paths | Contents |
| --- | ---: | --- |
| [Core](core-pages.json) | 32 | Home, main directories, company information, contact, quote, Crew, account and marketplace notices, policies |
| [Categories](category-pages.json) | 73 | Services, equipment, rentals, supplies, insurance and technology |
| [Resources](editorial-pages.json) | 28 | Guides, comparisons, prices, how-to articles and directories |
| [Tenders](tender-pages.json) | 28 | National and regional procurement pages in both languages |
| [Locations](location-pages.json) | 89 | 80 English city hubs and nine French city hubs |
| Local files by region and language | 3,559 | 41 topics in 80 cities in English and 31 topics in nine Québec cities in French |

## Reuse location and catalogue data

[Cities](cities.json) holds 80 city profiles derived from each city's English snow removal page. The `source` field identifies the original page for population, neighbourhoods, snowfall, temperature, dispatch details and service thresholds. [Regions](provinces.json) lists the ten provinces and two territories in the city directory. Use `code` to match a city's `province` field. Tender coverage also includes Nunavut.

The [local topic list](local-topics.json) maps each English key to the recorded city-level slugs. The ten English topics absent from the sitemap cover insurance, marketplace listings and weather. The source often gives these pages the same service copy and links to missing rental pages. Review that copy before publishing.

Use the two-letter region code and language to find local files, such as [Alberta](local-ab-en.json) or [Yukon](local-yt-en.json). Ontario is split by the first letter of the city slug into [A–G](local-on-en-a-g.json), [H–M](local-on-en-h-m.json), [N–P](local-on-en-n-p.json) and [Q–Z](local-on-en-q-z.json).

| Source data | Contents |
| --- | --- |
| [Hub copy](hub-copy.json) | 602 original Markdown blocks across 59 paths, with headings and embedded FAQ data where present |
| [Homepage components](home-components.json) | Bilingual audience selections, benefits, featured offerings, account prompts, marketplace cards, editorial links and testimonials |
| [Services](service-catalog.json) | The interactive English directory's six cards, five filters and pricing ranges. The national service detail pages cover ten services. |
| [Navigation](navigation.json) | Bilingual menus, footer columns and the language selector's route mappings |
| [Image catalogue](image-catalog.json) | 70 named definitions plus city descriptions, aliases and 69 snow image slugs. See the [image inventory](../../docs/images.csv) for saved files. |
| [Weather](weather.json) | Homepage snapshots, 29 location mappings, forecast translations, seven radar markers and the external map configuration |
| [Tenders board](tenders.json) | Buyer and closing-date filters. The board supplied an empty list at capture time. |
| [Site identity](site-config.json) | Organization and WebSite records from the homepage's structured data |

## Forms and notifications

[Quote form](quote-form.json) preserves 11 visible fields per language, including eight required fields, plus the hidden website field. It includes validation and response messages, six property types, six scopes, four frequencies and three homepage choices per language. The client selects an exact localized `property_type` value. The price request banner uses `product` first, then `subject`. The form sends multipart data to `/api/quote`. The French form lives at `/fr/soumission`.

[Notifications](notifications.json) describes eight email signup forms and the public request fields for `/api/notify`. [Crew](crew.json) preserves the bilingual launch copy, four clothing categories and signup messages. The archive contains no subscriber list, uploaded photos, lead history, private account data or delivery service.

The weather and tender data reflect the capture only. Review mixed-language passages, prices, business names, availability and service claims before reuse. For instance, the [homepage identity](site-config.json) and [AI guide](../../site/llms.txt) use different corporate names and dates.

## Verify and regenerate

From the repository root, use Python 3.9 or later to compare the JSON files to a fresh extraction. This runs offline without executing browser code.

```sh
python3 tools/extract_client_data.py --check
```

To edit independently, export a working copy to a separate folder.

```sh
python3 tools/extract_client_data.py site/_next/static/chunks ../Snow-content
```

Running the [extractor](../../tools/extract_client_data.py) without arguments rewrites the JSON files here. Editing those files does not change the archived HTML. A rebuilt site can load the edited records. See the [restoration guide](../../docs/RESTORE.md) for services and source files to recover separately.
