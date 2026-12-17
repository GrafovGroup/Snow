#!/usr/bin/env python3
"""Rebuild the Snow.ca SEO, link, alias and FAQ inventories. No network access."""
import csv
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter, deque
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, unquote, urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SITE, DOCS = ROOT / "site", ROOT / "docs"
ORIGIN = "https://snow.ca"
# English and French slugs are classified independently of the advertised alternates.
LOCAL = {}
for group, names in {
    "services": """snow-removal commercial-snow-removal residential-snow-removal snow-plowing snow-shoveling
        sidewalk-snow-removal de-icing ice-control roof-snow-removal snow-hauling deneigement
        deneigement-commercial deneigement-residentiel deblaiement-de-neige pelletage-de-neige
        deneigement-trottoirs deglacage controle-de-glace deneigement-de-toiture transport-de-neige""",
    "equipment": """snow-blowers snow-plows snow-shovels salt-spreaders snow-melters snow-pushers
        souffleuses-a-neige chasse-neige pelles-a-neige epandeurs-a-sel fondeuses-a-neige pousseurs-a-neige""",
    "supplies": """rock-salt ice-melt calcium-chloride magnesium-chloride sodium-chloride brine-deicer deicer
        traction-grit fondant-a-glace sel-de-deglacage chlorure-de-calcium chlorure-de-magnesium
        chlorure-de-sodium saumure-de-deglacage deglacant sable-de-traction""",
    "insurance": "snow-contractor-insurance slip-and-fall-insurance commercial-snow-insurance",
    "weather": "snow-forecast snow-radar storm-tracker snow-alerts snowfall-accumulation",
    "marketplace": "used-snow-equipment snow-equipment-listings",
}.items():
    LOCAL.update(dict.fromkeys(names.split(), group))

ALIAS_FIELDS = ("path", "canonical", "section", "lang", "same_title", "same_description",
                "same_main_text", "same_faq", "same_robots", "noindex", "canonical_noindex",
                "inbound_same_language", "clicks")


def compact(text):
    return " ".join(text.split())


def normalized(text):
    return re.sub(r"[\W_]+", "", text.casefold())


def answer_text(value):
    return normalized(unescape(re.sub(r"</?[A-Za-z][^>]*>", "", value)))


def is_fr(path):
    return path == "/fr" or path.startswith("/fr/")


@lru_cache(maxsize=16384)
def local(url):
    if not url:
        return None
    u = urlsplit(url)
    if not u.netloc or u.hostname in ("snow.ca", "www.snow.ca"):
        if u.scheme in ("", "http", "https"):
            return unquote(u.path).rstrip("/") or "/"
    return None


def section(path, cities):
    key = path[3:] if is_fr(path) else path
    if key.startswith(("/cities/", "/villes/")):
        return "City hubs"
    if key.count("/") == 2:
        _, city, slug = key.split("/")
        if city in cities:
            if slug.endswith("-rental") or slug.startswith("location-"):
                return "City rentals"
            return "City " + LOCAL.get(slug, "other")
    if key in ("/terms", "/privacy", "/conditions", "/confidentialite"):
        return "Legal"
    if key.startswith(("/tenders/", "/appels-offres/")):
        return "Regional tenders"
    if key.startswith(("/resources/", "/ressources/")):
        return "Resource sections" if key.count("/") == 2 else "Articles"
    if key in ("/equipment/rentals", "/equipement/location"):
        return "Home, hubs and company"
    if key.startswith(("/equipment/rentals/", "/equipement/location/")):
        return "National rentals"
    for prefix, group in (("services", "services"), ("equipment", "equipment"), ("equipement", "equipment"),
                          ("supplies", "supplies"), ("fournitures", "supplies"), ("insurance", "insurance"),
                          ("assurance", "insurance"), ("technology", "technology"), ("technologie", "technology")):
        if key.startswith("/" + prefix + "/"):
            return "National " + group
    if key.startswith(("/marketplace", "/marche", "/cabinet", "/merch", "/boutique")):
        return "Marketplace, store and account"
    return "Home, hubs and company" if key.count("/") < 2 else "Other"


def plain(markup):
    markup = re.sub(r"</(?:p|li|div|ul|ol|br)>|<br\s*/?>", " ", markup)
    return compact(unescape(re.sub(r"<[^>]*>", "", markup)))


def accordion(source):
    """Collect each complete FAQ disclosure, including multi-paragraph and list answers."""
    result = []
    for match in re.finditer(r'<details\b[^>]*name="snow-faq-[^"]+"[^>]*>\s*'
                             r'<summary[^>]*>(.*?)</summary>(.*?)</details>', source, re.S):
        result.append((plain(match[1]).rstrip("›+ "), plain(match[2])))
    return result


def as_list(o):
    return o if isinstance(o, list) else [o]


def entities(data):
    for obj in as_list(data):
        if isinstance(obj, dict):
            if "@graph" in obj:
                yield from entities(obj["@graph"])
            else:
                yield obj


class Page(HTMLParser):
    def __init__(self, path, file):
        super().__init__()
        self.path, self.lang, self.title = path, "", ""
        self.meta, self.alts = {}, {}
        self.canonicals, self.schemas, self.h1, self.images = [], [], [], []
        self.links, self.query_links, self.ids, self.switches = set(), set(), set(), set()
        self.next_redirect = self.next_status = ""
        self.soft_404 = False
        self.main_ids = self.verifications = self.hidden_alt = 0
        self.tel = set()
        self.bad_json = self.h2 = self.forms = 0
        self.mode, self.in_main = None, False
        self.parts, self.body = [], []
        source = file.read_text(encoding="utf-8")
        self.accordion = accordion(source)
        self.feed(source)
        self.close()
        self.kind = "Next.js redirect" if self.next_redirect else "soft 404" if self.soft_404 else "content"
        self.canonical = " ".join(self.canonicals)
        self.target = local(self.canonical)
        self.canonical_ok = len(self.canonicals) == 1 and self.canonical.rstrip("/") == ORIGIN + path.rstrip("/")
        self.noindex = "noindex" in self.meta.get("robots", "").casefold()
        self.types = Counter(t for s in self.schemas for t in as_list(s.get("@type", [])))
        self.phones = sorted({str(cp["telephone"]) for s in self.schemas
                              for cp in as_list(s.get("contactPoint", [])) if cp.get("telephone")})
        self.products = [s for s in self.schemas if s.get("@type") == "Product"]
        if self.products:
            price = re.search(r'>Price range</div>\s*<div[^>]*>([^<]+)</div>', source)
            self.price_range = compact(unescape(price[1])) if price else ""
        self.organizations = [s for s in self.schemas if s.get("@type") == "Organization"]
        self.posts = [s for s in self.schemas if s.get("@type") in ("Article", "BlogPosting")]
        self.services = [s for s in self.schemas if s.get("@type") == "Service"]
        self.crumbs = [local(it["item"]) for s in self.schemas if s.get("@type") == "BreadcrumbList"
                       for it in s.get("itemListElement", []) if it.get("item")]
        self.crumbs = [c for c in self.crumbs if c]
        body = compact(" ".join(self.body))
        self.text_hash = hashlib.sha256(body.encode()).hexdigest()
        self.words = len(body.split())
        text = normalized(body)
        self.faqs = []
        for schema in self.schemas:
            if schema.get("@type") == "FAQPage":
                for entry in as_list(schema.get("mainEntity", [])):
                    q = entry.get("name", "")
                    a = entry.get("acceptedAnswer", {}).get("text", "")
                    self.faqs.append((q, a, bool(q and answer_text(q) in text), bool(a and answer_text(a) in text)))
        del self.body, self.schemas, self.parts

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
            self.main_ids += int(a["id"] == "main")
        if tag == "html":
            self.lang = a.get("lang", "")
        elif tag == "template":
            digest = a.get("data-dgst", "")
            if digest.startswith("NEXT_REDIRECT;"):
                self.next_redirect, self.next_status = digest.split(";")[2:4]
            if digest == "NEXT_HTTP_ERROR_FALLBACK;404":
                self.soft_404 = True
        elif tag == "meta":
            name = (a.get("name") or a.get("property") or "").lower()
            value = a.get("content", "")
            self.verifications += int(name == "google-site-verification" and bool(value))
            if name == "robots" and name in self.meta:
                value = self.meta[name] + " | " + value
            self.meta[name] = value
        elif tag == "link" and a.get("href"):
            if a.get("rel") == "alternate" and a.get("hreflang"):
                self.alts[a["hreflang"].lower()] = a["href"]
            elif a.get("rel") == "canonical":
                self.canonicals.append(a["href"])
        elif tag == "a" and a.get("href"):
            href = a["href"]
            if href.startswith("tel:"):
                self.tel.add(href[4:])
            if not href.startswith("/") or href.startswith("//"):
                href = urljoin(ORIGIN + self.path, href)
            dest = local(href)
            if dest:
                u = urlsplit(href)
                self.links.add((dest, unquote(u.fragment)))
                if u.query:
                    self.query_links.add(dest + "?" + u.query)
                if a.get("aria-label") in ("Switch to English", "Passer au français"):
                    self.switches.add(dest)
        elif tag == "img":
            src = a.get("src", "")
            if src.startswith("/_next/image?"):
                src = parse_qs(urlsplit(src).query).get("url", [src])[0]
            self.images.append((src, a.get("alt")))
            if a.get("aria-hidden") == "true" and a.get("alt") == "":
                self.hidden_alt += 1
        elif tag == "form":
            self.forms += 1
        elif tag == "main":
            self.in_main = True
        elif tag == "h2" and self.in_main:
            self.h2 += 1
        elif tag in ("script", "style", "h1", "title"):
            self.mode = "json" if a.get("type") == "application/ld+json" else tag
            self.parts = []
        elif self.mode == "h1" and (tag == "br" or "display:block" in a.get("style", "")):
            self.parts.append(" ")

    def handle_data(self, data):
        if self.mode in ("script", "style"):
            return
        if self.mode:
            self.parts.append(data)
        if self.in_main and self.mode != "json":
            self.body.append(data)

    def handle_endtag(self, tag):
        if tag in ("main", "body"):
            self.in_main = False
        if tag == "script" and self.mode == "json":
            try:
                self.schemas.extend(entities(json.loads("".join(self.parts))))
            except json.JSONDecodeError:
                self.bad_json += 1
        elif self.mode != tag:
            return
        elif tag == "title":
            self.title = compact("".join(self.parts))
        elif tag == "h1":
            self.h1.append(compact("".join(self.parts)))
        self.mode = None
        self.parts = []

    def reciprocal(self, pages):
        en, fr = (local(self.alts.get(key)) for key in ("en-ca", "fr-ca"))
        if en not in pages or fr not in pages or is_fr(en) or not is_fr(fr):
            return False
        return self.path in (en, fr) and all(
            pages[path].alts.get(lang, "").rstrip("/") == ORIGIN + target.rstrip("/")
            for path in (en, fr) for lang, target in (("en-ca", en), ("fr-ca", fr))
        )


def follow(path, routes):
    """Follow only recorded, same-site HTTP redirects."""
    seen = set()
    while path and path not in seen:
        seen.add(path)
        entry = routes.get(path, {})
        if not 300 <= entry.get("status", 0) < 400:
            return path
        path = local(urljoin(ORIGIN + path, entry["headers"]["location"]))
    return None


def distances(pages, routes, same_language=False):
    """Shortest HTML anchor path from either homepage. Do not infer clicks from metadata."""
    hops = {"/": 0, "/fr": 0}
    queue = deque(hops)
    while queue:
        source = queue.popleft()
        for dest, _ in pages[source].links:
            target = follow(dest, routes)
            if target in hops or target not in pages:
                continue
            if same_language and is_fr(source) != is_fr(target):
                continue
            hops[target] = hops[source] + 1
            queue.append(target)
    return hops


def write_csv(filename, rows, fields=None):
    with (DOCS / filename).open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=fields or rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def pair(question, answer):
    return answer_text(question), answer_text(answer)


def answers(p):
    common = dict(path=p.path, lang=p.lang, canonical=p.canonical, canonical_ok=p.canonical_ok,
                  noindex=p.noindex)
    structured = {pair(q, a) for q, a, _, _ in p.faqs}
    dynamic = {pair(q, a) for q, a in p.accordion}

    def row(source, pos, q, a, qm, am):
        key = pair(q, a)
        return dict(**common, source=source, position=pos, question=q, answer=a,
                    question_in_main=qm, answer_in_main=am,
                    html_pair=key in dynamic, markdown_in_answer="**" in a)

    for pos, (q, a, qm, am) in enumerate(p.faqs, 1):
        yield row("FAQPage", pos, q, a, qm, am)
    for pos, (q, a) in enumerate(p.accordion, 1):
        if pair(q, a) not in structured:
            yield row("HTML disclosure", pos, q, a, True, True)


def offer_fields(obj):
    offer = obj.get("offers", {})
    seller = offer.get("seller", {})
    return dict(offer_type=offer.get("@type", ""), currency=offer.get("priceCurrency", ""),
                low_price=offer.get("lowPrice", ""), high_price=offer.get("highPrice", ""),
                offer_count=offer.get("offerCount", ""),
                availability=offer.get("availability", ""), seller=seller.get("name", seller.get("@id", "")))


def service_records(p, routes):
    for pos, obj in enumerate(p.services, 1):
        area = obj.get("areaServed", {})
        provider = obj.get("provider", {})
        region = area.get("containedInPlace", {})
        url = obj.get("url", "")
        yield dict(path=p.path, lang=p.lang, canonical=p.canonical, canonical_ok=p.canonical_ok,
                   noindex=p.noindex, position=pos, schema_id=obj.get("@id", ""), url=url,
                   url_matches_canonical=url == p.canonical, url_status=routes.get(local(url), {}).get("status", ""),
                   name=obj.get("name", ""), description=obj.get("description", ""),
                   service_type=obj.get("serviceType", ""), category=obj.get("category", ""),
                   provider=provider.get("name", provider.get("@id", "")), provider_url=provider.get("url", ""),
                   area_type=area.get("@type", ""), area=area.get("name", ""), region=region.get("name", ""),
                   country=region.get("addressCountry", ""))


def product_records(p):
    for pos, obj in enumerate(p.products, 1):
        offer = offer_fields(obj)
        ranges = re.findall(r"\$([0-9,]+)\s*[–-]\s*\$([0-9,]+)", p.price_range)
        amounts = [(lo.replace(",", ""), hi.replace(",", "")) for lo, hi in ranges]
        advertised = str(offer["low_price"]), str(offer["high_price"])
        yield dict(path=p.path, lang=p.lang, canonical=p.canonical, canonical_ok=p.canonical_ok,
                   noindex=p.noindex, position=pos, name=obj.get("name", ""), url=obj.get("url", ""),
                   description=obj.get("description", ""), category=obj.get("category", ""),
                   image=obj.get("image", ""), html_price_range=p.price_range,
                   range_amounts_match=(advertised in amounts) if amounts else "", **offer)


def inventory(pages, sitemap, dimensions, routes):
    cities = {path.split("/")[-1] for path in pages if path.startswith("/cities/")}
    wildcard = (SITE / "robots.txt").read_text(encoding="utf-8").split("\n\n", 1)[0]
    disallowed = tuple(re.findall(r"(?mi)^Disallow:\s*(/\S+)", wildcard))
    same_text = {}
    for path, page in pages.items():
        if page.canonical_ok and page.kind == "content":
            same_text.setdefault(page.text_hash, set()).add(path)
    inbound = Counter()
    for page in pages.values():
        inbound.update({t for dest, _ in page.links for t in [follow(dest, routes)]
                        if t in pages and t != page.path and is_fr(t) == is_fr(page.path)})
    hops, same_hops = distances(pages, routes), distances(pages, routes, True)
    rows, questions, services, aliases, products = [], [], [], [], []
    for path, p in pages.items():
        meta = p.meta
        title, desc = p.title, meta.get("description", "")
        img = meta.get("og:image", "")
        og_size = "x".join(meta.get("og:image:" + key, "") for key in ("width", "height")).strip("x")
        switch = local(p.alts.get("en-ca" if is_fr(path) else "fr-ca"))
        group = section(path, cities)
        targets = {t for t, _ in p.links if t != path}
        missing, broken, indirect, untested = set(), set(), set(), set()
        for dest, frag in p.links:
            end = follow(dest, routes)
            if end not in pages:
                if end not in routes:
                    untested.add(dest)
                elif routes[end]["status"] != 200:
                    missing.add(dest)
            elif frag and frag not in pages[end].ids:
                broken.add(dest + "#" + frag)
            if end in pages and end != pages[end].target:
                indirect.add(dest)
        if p.target in pages and p.target != path:
            c = pages[p.target]
            aliases.append(dict(path=path, canonical=p.canonical, section=group, lang=p.lang,
                                same_title=title == c.title, same_description=desc == c.meta.get("description"),
                                same_main_text=p.text_hash == c.text_hash, same_faq=p.faqs == c.faqs,
                                same_robots=meta.get("robots") == c.meta.get("robots"),
                                noindex=p.noindex, canonical_noindex=c.noindex,
                                inbound_same_language=inbound[path], clicks=hops.get(path)))
        questions.extend(answers(p))
        services.extend(service_records(p, routes))
        products.extend(product_records(p))
        post = p.posts[0] if p.posts else {}
        org = p.organizations[0] if p.organizations else {}
        rows.append(dict(
            path=path, page_kind=p.kind, soft_404=p.soft_404, next_redirect=p.next_redirect,
            next_status=p.next_status, section=group, lang=p.lang, route_locale="fr-CA" if is_fr(path) else "en-CA",
            lang_ok=p.lang == ("fr-CA" if is_fr(path) else "en-CA"), in_sitemap=path in sitemap,
            lastmod=sitemap.get(path, ""), title=title, description=desc, h1=" | ".join(p.h1),
            h1_count=len(p.h1), h2_count=p.h2, main_words=p.words, main_text_sha256=p.text_hash, canonical=p.canonical,
            canonical_ok=p.canonical_ok, canonical_captured=p.target in pages,
            other_canonicals_with_same_text=" ".join(sorted(same_text.get(p.text_hash, set()) - {path})),
            en_ca=p.alts.get("en-ca", ""), fr_ca=p.alts.get("fr-ca", ""),
            alternate_status=routes.get(switch, {}).get("status", ""),
            x_default=p.alts.get("x-default", ""), reciprocal=p.reciprocal(pages) if switch else "",
            language_switch=" ".join(sorted(p.switches)), switch_matches=(p.switches == {switch}) if switch else "",
            robots=meta.get("robots", ""), noindex=p.noindex, googlebot=meta.get("googlebot", ""),
            robots_disallow=path.startswith(disallowed),
            x_robots_tag=routes[path]["headers"].get("x-robots-tag", ""),
            og_url=meta.get("og:url", ""), og_locale=meta.get("og:locale", ""), og_image=img,
            og_declared_size=og_size, og_actual_size=dimensions.get(local(img), ""),
            og_type=meta.get("og:type", ""), og_title=meta.get("og:title", ""),
            og_description=meta.get("og:description", ""), og_image_alt=meta.get("og:image:alt", ""),
            twitter_card=meta.get("twitter:card", ""), twitter_title=meta.get("twitter:title", ""),
            twitter_description=meta.get("twitter:description", ""), twitter_image=meta.get("twitter:image", ""),
            schema_types=" ".join(sorted(p.types)), json_errors=p.bad_json, service_count=len(p.services),
            organization=org.get("legalName", ""), founding_date=org.get("foundingDate", ""),
            organization_logo=org.get("logo", ""), accordion_count=len(p.accordion),
            product_count=len(p.products), post_title=post.get("headline", ""),
            post_author=post.get("author", {}).get("name", ""), post_date=post.get("datePublished", ""),
            post_modified=post.get("dateModified", ""), post_language=post.get("inLanguage", ""),
            post_section=post.get("articleSection", ""), post_keywords=post.get("keywords", ""),
            post_image=post.get("image", ""), post_description=post.get("description", ""), post_url=post.get("url", ""),
            breadcrumb_path=" > ".join(p.crumbs),
            missing_breadcrumbs=" | ".join(c for c in p.crumbs if c not in pages),
            duplicate_main_id=p.main_ids > 1,
            final_breadcrumb_mismatch=bool(p.crumbs and p.crumbs[-1] != p.target),
            faq_count=len(p.faqs), faq_text_matches=sum(qm and am for _, _, qm, am in p.faqs),
            image_count=len(p.images), missing_alt=sum(a is None for _, a in p.images),
            blank_alt=sum(a is not None and not a.strip() for _, a in p.images),
            hidden_blank_alt=p.hidden_alt, forms=p.forms, tel_links=" | ".join(sorted(p.tel)),
            schema_phones=" | ".join(p.phones), verification_tags=p.verifications,
            query_links=" | ".join(sorted(p.query_links)),
            inbound_same_language=inbound[path], other_internal_paths=len(targets), clicks=hops.get(path),
            same_language_clicks=same_hops.get(path), linked_aliases=" ".join(sorted(indirect)),
            outbound_paths=" ".join(sorted(targets)),
            missing_link_targets=" ".join(sorted(missing)), missing_fragments=" ".join(sorted(broken)),
            untested_links=" ".join(sorted(untested))
        ))
    return rows, questions, services, aliases, products


def suggestion(dest, pages):
    """Return only saved targets. Distinguish broader topics from same-topic fixes."""
    candidate, match = None, "corresponding page"
    slug = dest.rsplit("/", 1)[-1]
    if dest == "/resources/how-to/snow-shovel-buying-guide":
        candidate = "/resources/guides/snow-shovel-buying-guide"
    elif dest.startswith("/fr/equipement/location/location-"):
        candidate = dest.replace("/location/location-", "/location/")
    elif dest.startswith("/equipment/rentals/"):
        category = LOCAL.get(slug)
        if category == "insurance":
            candidate = "/insurance/" + slug
        if category == "weather":
            candidate, match = "/technology/weather-intelligence", "broader topic"
        if category == "marketplace":
            candidate, match = "/marketplace", "broader topic"
    elif dest == "/equipment/snow-shovel-rental":
        candidate, match = "/equipment/snow-shovels", "related product only"
    elif dest.startswith("/equipment/"):
        candidate = "/equipment/rentals/" + slug.removesuffix("-rental")
    if candidate in pages and pages[candidate].canonical_ok:
        return candidate, match
    return "", ""


def link_issues(pages, sitemap, routes, counts):
    """Keep each finding traceable to the source. No HTTP status means untested."""
    issues = []
    quote = routes.get("/quote?lang=fr", {})
    english_quote = quote.get("status") == 200 and Page("/quote", ROOT / quote["path"]).lang == "en-CA"

    def flag(source, kind, target, expected="", match=""):
        dest = target.partition("#")[0]
        issues.append(dict(
            source=source, source_in_sitemap=source in sitemap, issue=kind, target=target,
            http_status=routes.get(dest, {}).get("status", ""),
            target_canonical=pages[dest].canonical if dest in pages else "",
            expected_target=expected,
            expected_status=routes.get(expected, {}).get("status", ""), suggestion_type=match))

    for path in sorted(sitemap):
        if counts[path] > 1:
            flag("/sitemap.xml", "duplicate sitemap URL", path)
        if path not in pages:
            flag("/sitemap.xml", "sitemap destination", path, follow(path, routes) or "")
    for path, p in pages.items():
        if path not in sitemap and not p.noindex and p.canonical_ok:
            flag("/sitemap.xml", "self-canonical without noindex outside sitemap", path)
        for dest, fragment in sorted(p.links):
            end = follow(dest, routes)
            if end not in routes:
                flag(path, "untested anchor", dest)
            elif routes[end]["status"] != 200:
                flag(path, "anchor destination", dest, *suggestion(dest, pages))
            elif end != dest:
                flag(path, "anchor redirect", dest, end)
            if end in pages and fragment and fragment not in pages[end].ids:
                flag(path, "missing fragment ID", dest + "#" + fragment)
        for query in sorted(p.query_links):
            if routes.get(query, {}).get("status") != 200:
                flag(path, "query destination" if query in routes else "untested query", query)
            elif english_quote and query == "/quote?lang=fr" and is_fr(path):
                flag(path, "French quote link returns English HTML", query, "/fr/soumission", "French form")
        for service in p.services:
            dest = local(service.get("url"))
            if dest and dest not in pages:
                flag(path, "Service URL", dest, *suggestion(dest, pages))
        for dest in sorted(set(p.crumbs)):
            if dest not in pages:
                flag(path, "breadcrumb destination", dest, *suggestion(dest, pages))
        if p.crumbs and p.crumbs[-1] != p.target:
            flag(path, "last breadcrumb differs from canonical", p.crumbs[-1], p.target or "")
        if p.target and p.target not in pages:
            flag(path, "canonical destination", p.target)
        if path in sitemap and not p.canonical_ok:
            flag(path, "sitemap alternate path", path, p.target or "")
        if p.target in pages and p.noindex != pages[p.target].noindex:
            flag(path, "robots differ from canonical", path, p.target)
        opposite = local(p.alts.get("en-ca" if is_fr(path) else "fr-ca"))
        if opposite and p.switches != {opposite}:
            flag(path, "language switch differs from alternate", " ".join(sorted(p.switches)), opposite,
                 "declared hreflang")
        if opposite in pages and not p.reciprocal(pages):
            flag(path, "nonreciprocal hreflang", opposite)
        for dest in sorted(set(map(local, p.alts.values())) - {None}):
            if dest not in pages:
                flag(path, "alternate destination", dest, *suggestion(dest, pages))
    return issues


def parse_page(item):
    path, filename = item
    return path, Page(path, ROOT / filename)


def main():
    DOCS.mkdir(exist_ok=True)
    entries = [(local(node.findtext("{*}loc")), node.findtext("{*}lastmod", ""))
               for node in ET.parse(SITE / "sitemap.xml").iterfind("{*}url")]
    counts = Counter(path for path, _ in entries)
    sitemap = dict(entries)
    with (ROOT / "archive/responses.jsonl").open(encoding="utf-8") as f:
        routes = {r["url"][len(ORIGIN):]: r for r in map(json.loads, f)
                  if r["url"].startswith(ORIGIN + "/")}
    files = sorted((path, r["path"]) for path, r in routes.items()
                   if r["path"].startswith("site/") and r["path"].endswith("/index.html"))
    with ProcessPoolExecutor(max_workers=4) as pool:
        pages = dict(pool.map(parse_page, files, chunksize=16))
    with (DOCS / "images.csv").open(encoding="utf-8", newline="") as f:
        dimensions = {r["path"]: r["width"] + "x" + r["height"] for r in csv.DictReader(f)
                      if r["width"] and r["height"]}
    result = inventory(pages, sitemap, dimensions, routes)
    for row in result[0]:
        row["sitemap_occurrences"] = counts[row["path"]]
    for name, records in zip(("pages", "questions", "services", "aliases", "products"), result):
        write_csv(name + ".csv", records, ALIAS_FIELDS if name == "aliases" else None)
        print(f"Exported {len(records):,} rows to docs/{name}.csv")
    issues = link_issues(pages, sitemap, routes, counts)
    write_csv("link-issues.csv", issues)
    print(f"Exported {len(issues):,} rows to docs/link-issues.csv")
    report(pages, issues, result[0], result[1])


def report(pages, issues, rows, questions):
    listed = [r for r in rows if r["in_sitemap"]]
    groups = []
    for name in sorted({r["section"] for r in rows}):
        sub = [r for r in rows if r["section"] == name]
        en = sum(not is_fr(r["path"]) for r in sub)
        sm = sum(r["in_sitemap"] for r in sub)
        hidden = sum(r["noindex"] for r in sub)
        isolated = sum(r["clicks"] is None for r in sub)
        groups.append(f"| {name} | {en:,} | {len(sub)-en:,} | {sm:,} | {hidden:,} | {isolated:,} |")
    broken = [i for i in issues if i["issue"] == "anchor destination"]
    failed = {i["target"] for i in broken}
    replacements = {i["expected_target"] for i in broken if i["expected_status"] == 200}
    social = ("og_title", "og_description", "og_image", "og_image_alt", "twitter_card",
              "twitter_title", "twitter_description", "twitter_image")
    checks = [
        ("Nonempty title and description", lambda r: r["title"] and r["description"]),
        ("One nonempty H1", lambda r: r["h1_count"] == 1 and r["h1"]),
        ("One canonical URL matching the page", lambda r: r["canonical_ok"]),
        ("Both English and French alternates present", lambda r: r["en_ca"] and r["fr_ca"]),
        ("Reciprocal English and French alternates including self", lambda r: r["reciprocal"]),
        ("`x-default` matches English", lambda r: r["en_ca"] and r["x_default"] == r["en_ca"]),
        ("Language switch matches the opposite alternate", lambda r: r["switch_matches"]),
        ("HTML language and Open Graph locale match the URL language",
         lambda r: r["lang_ok"] and r["og_locale"] == r["route_locale"].replace("-", "_")),
        ("Open Graph URL matches canonical", lambda r: r["og_url"] and r["og_url"] == r["canonical"]),
        ("Open Graph and Twitter titles, descriptions and images, Open Graph image alt and Twitter card",
         lambda r: all(r[k] for k in social)),
        ("Open Graph image dimensions match file", lambda r: r["og_actual_size"] and r["og_actual_size"] == r["og_declared_size"]),
        ("Google site verification tag", lambda r: r["verification_tags"]),
    ]
    table = []
    for label, test in checks:
        counts = [sum(bool(test(r)) for r in scope) for scope in (listed, rows)]
        table.append(f"| {label} | {counts[0]:,} | {counts[1]:,} |")
    types = Counter(t for page in pages.values() for t in page.types)
    schema_list = " · ".join(f"`{t}` {n:,}" for t, n in sorted(types.items(), key=lambda pair: (-pair[1], pair[0])))
    faq = [q for q in questions if q["source"] == "FAQPage"]

    print(f"\n{len(rows):,} pages, including {len(listed):,} direct sitemap pages")
    print("| Section | English | French | In sitemap | Noindex | Unreachable |")
    print("| --- | ---: | ---: | ---: | ---: | ---: |")
    print(*groups, sep="\n")
    print(f"\n| Check | Sitemap pages ({len(listed):,}) | All pages ({len(rows):,}) |")
    print("| --- | ---: | ---: |")
    print(*table, sep="\n")
    print("\n" + schema_list)
    print(f"{len(faq):,} structured answers, {sum(not q['html_pair'] for q in faq)} without an HTML match")
    print(f"{len(broken)} broken links to {len(failed)} destinations, {len(replacements)} distinct candidate targets")


if __name__ == "__main__":
    main()
