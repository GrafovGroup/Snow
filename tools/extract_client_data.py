#!/usr/bin/env python3
"""Extract Snow.ca's public data, form settings and page copy from the saved build.

Requires Python 3.9+. Does not run browser scripts, fetch data or submit forms.
"""
import argparse
import html
import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://snow.ca"
LANGUAGES = ("en", "fr")


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate property in archived data")
    return obj


# Read only the literal syntax in the saved bundles. Resolve the specific price
# and coverage substitutions below. Unknown expressions fail JSON decoding.
TOKEN = re.compile(
    r'''"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|`(?:[^`\\]|\\.)*`|'''
    r'[a-zA-Z_$][\w$]*(?=:)|(?<=:)\.\d+|![01]|\w\.PRICE\.\w+\.\w+|[{}\[\]]'
)


def literal(code, start, variables):
    depth, cursor, parts = 0, start, []
    for match in TOKEN.finditer(code, start):
        parts.append(code[cursor:match.start()])
        token = match.group()
        if token in ("[", "{"):
            depth += 1
        elif token in ("]", "}"):
            depth -= 1
        elif token[0] in "'`\"":
            value = re.sub(r"\\x([\da-fA-F]{2})", r"\\u00\1", token[1:-1])
            if token[0] != '"':
                value = value.replace("\\'", "'").replace('"', '\\"')
            if token.startswith("`"):
                value = re.sub(r"\$\{\w\.([.\w]+)\}", lambda m: variables[m[1]], value)
                if "${" in value:
                    raise ValueError("Unknown template expression")
            token = '"' + value + '"'
        elif token.startswith("."):
            token = "0" + token
        elif token.startswith("!"):
            token = "true" if token == "!0" else "false"
        elif ".PRICE." in token:
            token = json.dumps(variables[token[2:]])
        else:
            token = json.dumps(token)
        parts.append(token)
        cursor = match.end()
        if not depth:
            return json.loads("".join(parts), object_pairs_hook=unique)
    raise ValueError("Unterminated browser literal")


def bundled(chunks):
    sources = [file.read_text(encoding="utf-8") for file in sorted(chunks.glob("*.js"))]
    variables = {}

    def take(anchor):
        results = [literal(s, match.start(), variables)
                   for s in sources for match in re.finditer(re.escape(anchor), s)]
        if not results or any(r != results[0] for r in results):
            raise ValueError(f"Missing or inconsistent browser data at {anchor}")
        return results[0]

    counts = take("{ON:36,AB:12")
    territories = take('["NT","YT"]')
    provinces = take('[{code:"BC",name_en:')
    if {c["code"] for c in provinces} != set(counts):
        raise ValueError("Inconsistent region directory")
    for item in provinces:
        item["kind"] = "territory" if item["code"] in territories else "province"
        item["cityCount"] = counts[item["code"]]
    variables.update(CITIES_PLUS=str(sum(counts.values())) + "+", CITY_COUNT=str(sum(counts.values())),
                     PROVINCE_COUNT=str(len(provinces) - len(territories)),
                     TERRITORY_COUNT=str(len(territories)), FR_CITY_COUNT=str(counts["QC"]))

    prices = {"visit": take("{min:79,max:"), "season": take("{min:580,max:"),
              "sqft": take("{min:.025,max:")}
    for name, bounds in prices.items():
        amount = str(bounds["min"])
        variables[f"PRICE.en.{name}From"] = "$" + amount
        variables[f"PRICE.fr.{name}From"] = amount.replace(".", ",") + "\xa0$"

    nav = {
        "switcher": take('{"/":"/fr","/services":'),
        "menu": {"en": take('[{key:"Services",sub:"Snow Removal'), "fr": take('[{key:"Services",sub:"Déneigement')},
        "footer": {"en": take('[{title:"Services",items:[{label:"Snow Removal"'),
                   "fr": take('[{title:"Services",items:[{label:"Déneigement"')},
    }
    images = {"images": take('{"home-hero":{src:'),
              "cityDescriptions": take('{abbotsford:{display:'),
              "cityAliases": take('{"trois-rivières":"trois-rivieres"'),
              "snowCitySlugs": take('["abbotsford","airdrie","ajax"')}
    home = {}
    for key, en, fr in [
            ("audiences", '{key:"homeowner",label:"Homeowners"', '{key:"homeowner",label:"Propriétaires"'),
            ("benefits", '{n:"01",t:"National coverage"', '{n:"01",t:"Couverture nationale"'),
            ("services", '{tag:"01",t:"Snow Removal"', '{tag:"01",t:"Déneigement"'),
            ("equipment", '{t:"Snow Blowers",p:', '{t:"Souffleuses",p:'),
            ("supplies", '{t:"Ice Melt",tag:"Blended', '{t:"Fondant",tag:"Mélange'),
            ("accounts", '{tag:"Homeowner",bg:', '{tag:"Propriétaire",bg:'),
            ("marketplace", '{t:"Bobcat S650",tag:"PREVIEW"', '{t:"Bobcat S650",tag:"BIENTÔT"'),
            ("resources", '{tag:"Buyer guide",title:', '{tag:"Guide d’achat",title:'),
            ("testimonials", '{q:"Snow.ca cleared', '{q:"Snow.ca a déneigé')]:
        home[key] = {"en": take("[" + en), "fr": take("[" + fr)}
    catalog = {"prices": prices, "cards": take('[{slug:"snow-removal",tag:'),
               "filters": take('[{key:"all",label:"All services"')}
    radar, = [s for s in sources if '"StormRadar",0' in s]
    storm, = [s for s in sources if '/api/v1/storms?' in s]
    snow_layer, rain_layer = re.search(r'"(RADAR_\w+)":"(RADAR_\w+)"', radar).groups()
    weather = {
        "stations": take('{toronto:{id:"on-143"'),
        "translations": take('{tonight:"Ce soir"'),
        "conditions": {
            "endpoint": re.search(r'fetch\(`(/api/v1/storms)\?', storm)[1],
            "parameters": ["city", "lang"],
            "pollMs": int(float(re.search(r'pollMs:\w+=([\de]+)', storm)[1])),
        },
        "radar": {
            "markers": take('[{name:"Vancouver",lat:'),
            "bounds": take('[[42,-125],[55,-60]]'),
            "background": re.search(r'tileLayer\("([^"]+)"', radar)[1],
            "endpoint": re.search(r'"(https://geo.weather.gc.ca/[^"]+)"', radar)[1],
            "layers": {"snow": snow_layer, "rain": rain_layer},
        },
    }
    tenders = {"buyerLabels": take('{municipal:"MUNICIPAL"'),
               "buyerFilters": take('[{key:"all",label:"All"},{key:"municipal"'),
               "deadlineFilters": take('[{key:"lt7",label:')}
    data = {"provinces": provinces, "navigation": nav, "image-catalog": images,
            "home-components": home, "service-catalog": catalog,
            "weather": weather, "tenders": tenders}

    quote = take('{en:{whatHeading:')
    hero = take('{en:{step:"Step 1 of 2"')
    buttons = take('{en:[{key:"residential",label:')
    for lang in LANGUAGES:
        quote[lang]["path"] = hero[lang]["href"]
        quote[lang]["hero"] = {**hero[lang], "options": buttons[lang]}
    request, = [s for s in sources if 'fetch("/api/quote"' in s]
    endpoint, method = re.search(r'fetch\("(/api/quote)",\{method:"([A-Z]+)"', request).groups()
    keys = re.findall(r'\w+\.set\("(\w+)",', request)
    if (keys != ["phone", "locale", "page", "product", "attribution"]
            or '.get("product")||e.get("subject")' not in request
            or '.get("property_type")' not in request):
        raise ValueError("Quote request format changed")
    data["quote-form"] = {"endpoint": endpoint, "method": method, "encoding": "multipart/form-data",
                          "updatedFields": keys, "bannerParameters": ["product", "subject"],
                          "selectionParameter": "property_type", **quote}
    # The Crew headlines are two string literals separated by a React line break.
    crew, = [s for s in sources if '{en:{eyebrow:"CREW"' in s]
    crew = re.sub(r'title:\(0,t\.jsxs\)\(t\.Fragment,\{children:\[("[^"]+")," ",'
                  r'\(0,t\.jsx\)\("br",\{\}\),("[^"]+")\]\}\)', r'title:[\1,\2]', crew)
    data["crew"] = literal(crew, crew.index('{en:{eyebrow:"CREW"'), variables)
    endpoints = [s for s in sources if 'fetch("/api/notify"' in s]
    if len(endpoints) != 2 or not all('fetch("/api/notify",{method:"POST"' in s for s in endpoints):
        raise ValueError("Notification request format changed")
    data["notifications"] = {
        "endpoint": "/api/notify", "method": "POST", "encoding": "application/json",
        "crewKeys": ["email", "feature", "locale", "source"],
        "launchKeys": ["email", "feature", "locale", "source", "ts"],
        **take('{en:{marketplace:{eyebrow:'), "forms": []
    }
    return data


def props(page, component):
    """Read React server component props, resolving length-prefixed text records."""
    frames = re.findall(r'<script[^>]*>self\.__next_f\.push\((\[1,.*?\])\)</script>', page, re.S)
    stream = "".join(json.loads(frame)[1] for frame in frames)
    key, = re.findall(r'^([0-9a-f]+):I\[\d+,\[.*?\],"' + component + '"', stream, re.M)
    match = re.search(r'\["\$","\$L' + key + '",[^,]+,', stream)
    raw, _ = json.JSONDecoder(object_pairs_hook=unique).raw_decode(stream, match.end())

    def resolve(value):
        if isinstance(value, dict):
            return {k: resolve(v) for k, v in value.items() if v != "$undefined"}
        if isinstance(value, list):
            return [resolve(v) for v in value]
        if isinstance(value, str):
            if value.startswith("$$"):
                return value[1:]
            if re.fullmatch(r"\$[0-9a-f]+", value):
                record = re.search(rf"{value[1:]}:T([0-9a-f]+),", stream)
                size = int(record[1], 16)
                body = stream[record.end():].encode("utf-8")[:size]
                if len(body) != size:
                    raise ValueError(f"Truncated embedded text {value}")
                return body.decode("utf-8")
        return value

    return resolve(raw)


def nodes(markup, tag):
    return re.findall(fr"<{tag}\b[^>]*>(.*?)</{tag}>", markup, re.S)


def clean(markup):
    return re.sub(r'<(script|style|svg)\b.*?</\1>|<!--.*?-->', "", markup, flags=re.S)


def text(markup):
    markup = re.sub(r'<br\s*/?>|</(?:div|p|li|td|th|h[1-6]|button)>|</span>(?=<span\b)', " ", markup)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", markup)).split())


def attributes(markup, names):
    return {k: html.unescape(v) for k, v in re.findall(r' ([\w-]+)="([^"]*)"', markup) if k in names}


def form_fields(markup):
    labels = {}
    for label in nodes(markup, "label"):
        match = re.search(r'<(?:input|select|textarea)\b[^>]* name="(.*?)"', label)
        if match:
            labels[match[1]] = text(label[:match.start()]).removesuffix(" *")
    for key, label in re.findall(r'<label [^>]*for="(.*?)"[^>]*>(.*?)</label>', markup, re.S):
        labels[key] = text(label)
    fields = []
    selects = iter(nodes(markup, "select"))
    keys = {"id", "name", "type", "placeholder", "minLength", "rows", "autoComplete", "inputMode", "accept"}
    for tag, attrs in re.findall(r"<(input|select|textarea)\b([^>]+)>", markup):
        field = attributes(attrs, keys)
        field.setdefault("type", "text" if tag == "input" else tag)
        if 'aria-hidden="true"' in attrs:
            field["hidden"] = True
        else:
            field["label"] = labels[field.get("name", field.get("id"))]
        field["required"] = ' required=""' in attrs
        if ' multiple=""' in attrs:
            field["multiple"] = True
        if tag == "select":
            field["options"] = [{"value": html.unescape(v), "label": text(label)}
                                for v, label in re.findall(r'<option value="([^"]*)"[^>]*>(.*?)</option>',
                                                           next(selects), re.S)]
        fields.append(field)
    return fields


def forms(page, path, lang, data):
    markup = clean(page)
    for form in nodes(markup, "form"):
        fields = form_fields(form)
        submit, = map(text, nodes(form, "button"))
        if path in {"/quote", "/fr/soumission"}:
            quote = data["quote-form"][lang]
            quote["labels"] = quote.pop("fields")
            quote["fields"] = fields
            if quote["path"] != path or submit != quote["submit"] or len(fields) != 12:
                raise ValueError(f"Unexpected quote form at {path}")
            selectors = {f["name"]: [item["value"] for item in f["options"][1:]]
                         for f in fields if "options" in f}
            for name, group in (("property_type", "propertyOptions"), ("scope", "scopeOptions"),
                                ("frequency", "freqOptions")):
                if selectors[name] != quote[group]:
                    raise ValueError(f"Quote form options changed at {path}")
            for button in quote["hero"]["options"]:
                if button["value"] not in quote["propertyOptions"]:
                    raise ValueError(f"Unknown property selection at {path}")
        else:
            if "ComingSoon" in page:
                feature = props(page, "ComingSoon")["feature"]
                source = path
                button = data["notifications"][lang][feature]["cta"]
            else:
                feature = "crew"
                source = fields[0]["id"].removeprefix("crew-email-")
                button = data["crew"][lang]["submit"]
            if submit != button or fields[0]["type"] != "email":
                raise ValueError(f"Unexpected signup form at {path}")
            data["notifications"]["forms"].append({"path": path, "feature": feature, "locale": lang,
                                                   "source": source, "fields": fields, "submit": submit})


# Keep paragraphs and list items intact. Text without semantic markup is split
# at layout boundaries. Tables, headings and FAQ pairs stay in reading order.
BLOCK = re.compile(r"<(h[1-6]|p|li|table|details|button)\b[^>]*>(.*?)</\1>", re.S)
BOUNDARY = re.compile(r'<br\s*/?>|</?(?:div|li|a|label|option)\b[^>]*>|</span>(?=<span\b)')


def blocks(markup):
    def lines(fragment):
        for part in BOUNDARY.split(fragment):
            line = text(part)
            if line:
                yield line

    cursor = 0
    for match in BLOCK.finditer(markup):
        yield from lines(markup[cursor:match.start()])
        tag, content = match.groups()
        if tag == "table":
            yield {"table": [[text(cell) for cell in nodes(row, "t[hd]")] for row in nodes(content, "tr")]}
        elif tag == "details":
            title, answer = content.split("</summary>", 1)
            yield {"question": text(title).removesuffix("›").rstrip(), "answer": text(answer)}
        else:
            value = text(content)
            if value:
                yield {tag: value}
        cursor = match.end()
    yield from lines(markup[cursor:])


def section(markup):
    links = [{"label": text(label), "href": html.unescape(href)}
             for href, label in re.findall(r'<a\b[^>]* href="([^"]*)"[^>]*>(.*?)</a>', markup, re.S)]
    images = []
    for attrs in re.findall(r"<img\b([^>]*)>", markup):
        fields = attributes(attrs, {"src", "alt"})
        url = urlsplit(fields["src"])
        if url.path == "/_next/image":
            fields["src"] = parse_qs(url.query)["url"][0]
        images.append(fields)
    result = {}
    if links:
        result["links"] = links
    if images:
        result["images"] = images
    if "<iframe" in markup:
        result["embeds"] = [attributes(attrs, {"src", "title"}) for attrs in re.findall(r"<iframe\b([^>]*)>", markup)]
    copy = list(blocks(markup))
    if copy:
        result["blocks"] = copy
    return result


def content_text(value):
    """Flatten editable text for comparison with the original main element."""
    if isinstance(value, str):
        return value
    return "".join(map(content_text, value.values() if isinstance(value, dict) else value))


def compact(value):
    # Exclude the decorative disclosure chevron and differences in line wrapping.
    return "".join(value.replace("›", "").split())


def rendered(page, path, lang):
    main, = nodes(page, "main")
    main = clean(main)
    heading, = map(text, nodes(main, "h1"))
    canonical, = re.findall(r'<link rel="canonical" href="https://snow.ca([^"]*)"', page)
    result = {"path": path, "language": lang, "heading": heading}
    if (canonical or "/") != path:
        result["canonical"] = canonical or "/"
    sections = []
    for part in re.split(r"</?section\b[^>]*>", main):
        if part and (item := section(part)):
            sections.append(item)
    copy = [block for section_data in sections for block in section_data.get("blocks", [])]
    if (not sections or compact(content_text(copy)) != compact(text(main))
            or sum("question" in b for b in copy if isinstance(b, dict)) != main.count("<details")
            or sum(len(s.get("images", [])) for s in sections) != main.count("<img ")
            or sum(len(s.get("links", [])) for s in sections) != main.count("<a ")):
        raise ValueError(f"Incomplete rendered copy at {path}")
    result["sections"] = sections
    return result


def city_record(slug, item):
    # The snow-removal pages include the population and neighbourhoods in
    # addition to climate and service figures omitted from the city hubs.
    detail = item["sections"][-4]["blocks"]
    name, region = detail[1]["h2"].removesuffix(".").rsplit(", ", 1)
    if len(detail) != 15 or detail[8:13:2] != ["Annual snowfall", "Winter temp", "Population"]:
        raise ValueError(f"Unexpected city card on {item['path']}")
    facts = dict(block["li"].split(": ", 1) for block in item["sections"][3]["blocks"]
                 if isinstance(block, dict) and ": " in block.get("li", ""))
    return {
        "slug": slug, "name": name, "province": region, "source": item["path"],
        "population": int(detail[11].replace(",", "")), "neighbourhoods": detail[3:7],
        "annualSnowfallCm": int(detail[7].removesuffix(" cm")),
        "winterTemperatureC": int(detail[9].removesuffix("°")),
        "trigger": facts["Plowing trigger"], "response": facts["Response SLA"],
        "climateNote": detail[2]["p"], "routeDetails": facts,
    }


def directory(item, cities, topics):
    path, lang = item["path"], item["language"]
    parts = path.removeprefix("/fr/").strip("/").split("/")
    if parts[0] in cities:
        city, slug = parts
        item["city"] = city
        topic = item["otherLanguage"].rsplit("/", 1)[-1] if lang == "fr" else slug
        item["topic"] = topic
        entry = topics.setdefault(topic, {})
        if entry.setdefault(lang, slug) != slug:
            raise ValueError(f"Different local slugs for {topic}")
        group = f"local-{cities[city]['province'].lower()}-{lang}"
        if cities[city]["province"] == "ON":
            # Split the largest directory into four groups of nine cities.
            group += next("-" + pair for pair in ("a-g", "h-m", "n-p", "q-z") if city[0] <= pair[-1])
        return group
    if len(parts) == 2 and parts[0] in {"villes", "cities"}:
        city = parts[1]
        cities[city].setdefault("hubs", {})[lang] = path
        item["city"] = city
        return "location-pages"
    if parts[0] in {"resources", "ressources"}:
        return "editorial-pages"
    if parts[0] in {"tenders", "appels-offres"}:
        return "tender-pages"
    if len(parts) > 1 and path not in {"/equipment/rentals", "/fr/equipement/location"}:
        return "category-pages"
    return "core-pages"


def extract(chunks):
    site = chunks.parents[2]
    data = bundled(chunks)
    files = {"/" + "/".join(f.parent.relative_to(site).parts): f for f in site.rglob("index.html")}
    sitemap = {node.text.removeprefix(ORIGIN) or "/" for node in
               ElementTree.parse(site / "sitemap.xml").findall(".//{*}loc")}
    if not sitemap.issubset(files):
        raise ValueError(f"Missing sitemap pages {sorted(sitemap - files)}")
    cities, topics = {}, {}
    for path in sorted(files):
        if re.fullmatch("/cities/[^/]+", path):
            slug = path.split("/")[-1]
            source = f"/{slug}/snow-removal"
            cities[slug] = city_record(slug, rendered(files[source].read_text(encoding="utf-8"), source, "en"))
    for region in data["provinces"]:
        slugs = [slug for slug, row in cities.items() if row["province"] == region["code"]]
        if len(slugs) != region["cityCount"] or region["topSlug"] not in slugs:
            raise ValueError(f"Unexpected regional coverage for {region['code']}")
        region["cities"] = slugs
    data["cities"] = cities
    hubs, index = {}, {}
    for path, file in sorted(files.items()):
        page = file.read_text(encoding="utf-8")
        lang, = re.findall(r'<html lang="(en|fr)-CA"', page)
        item = rendered(page, path, lang)
        item["inSitemap"] = path in sitemap
        other = "fr" if lang == "en" else "en"
        alternates = re.findall(fr'<link rel="alternate" hrefLang="{other}-CA" href="https://snow.ca([^"]*)"', page)
        if alternates:
            item["otherLanguage"] = alternates[0] or "/"
        if "<form" in page:
            forms(page, path, lang, data)
        if "HubContentSection" in page:
            hubs[path] = props(page, "HubContentSection")
        if path in {"/", "/fr"}:
            data["weather"][lang] = props(page, "HomeHero")["weather"]
            if path == "/":
                graph = re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)[1]
                data["site-config"] = json.loads(graph)["@graph"]
        if path == "/tenders":
            data["tenders"]["board"] = props(page, "TendersBoard")
        target = directory(item, cities, topics)
        group = data.setdefault(target, [])
        index[path] = {"file": target + ".json", "index": len(group)}
        group.append(item)
    for slug, city in cities.items():
        if "en" not in city.get("hubs", {}):
            raise ValueError(f"Missing city hub for {slug}")
        for topic, routes in topics.items():
            for lang, suffix in routes.items():
                prefix = "/fr" if lang == "fr" else ""
                if lang in city["hubs"] and f"{prefix}/{slug}/{suffix}" not in index:
                    raise ValueError(f"Incomplete {lang} local coverage for {slug}/{topic}")
    data["local-topics"] = dict(sorted(topics.items()))
    data["hub-copy"] = hubs
    data["page-index"] = index
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("chunks", type=Path, nargs="?", default=ROOT / "site/_next/static/chunks")
    parser.add_argument("output", type=Path, nargs="?", default=ROOT / "archive/content")
    parser.add_argument("--check", action="store_true", help="Compare the saved exports without writing.")
    args = parser.parse_args()
    exports = extract(args.chunks)
    if args.check:
        if {p.stem for p in args.output.glob("*.json")} != exports.keys():
            raise SystemExit("Unexpected or missing JSON files in the content folder")
    else:
        args.output.mkdir(parents=True, exist_ok=True)
    for name, payload in sorted(exports.items()):
        target = args.output / f"{name}.json"
        body = (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        if args.check:
            if target.read_bytes() != body:
                raise SystemExit(f"Content mismatch at {target}")
        else:
            target.write_bytes(body)
    print(f"{'Verified' if args.check else 'Wrote'} {len(exports)} JSON files in {args.output}")
