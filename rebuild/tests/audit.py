#!/usr/bin/env python3
"""Offline checks for the generated Snow.ca document root. Python 3.9+, no dependencies."""
import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict, deque
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree as ET

REBUILD = Path(__file__).resolve().parents[1]
ORIGIN = 'https://snow.ca'
FORMSPREE = 'https://formspree.io/f/xqpbdvav'
HOMES = ('/', '/fr')
CSS_URL = re.compile(r'''url\(\s*['"]?([^'")]+?)['"]?\s*\)''', re.I)
VOID = set('area base br col embed hr img input link meta param source track wbr'.split())
LANGS = ['en-CA', 'fr-CA']
QUOTE_FIELDS = {'property_type', 'address', 'postal', 'city', 'scope', 'frequency', 'notes',
                'name', 'email', 'phone', 'product', 'images[]'}


def compact(text):
    return ' '.join(text.split())


def french(path):
    return path == '/fr' or path.startswith('/fr/')


@lru_cache(maxsize=16000)
def address(url):
    u = urlsplit(url)
    return unquote(u.path) or '/', unquote(u.fragment)


def original_inventory():
    """Use the archived routes and independently recover pairs from their declarations."""
    with (REBUILD.parent / 'docs/pages.csv').open(encoding='utf-8', newline='') as stream:
        records = {row['path']: row for row in csv.DictReader(stream)}
    lookup = defaultdict(set)
    for path, row in records.items():
        if row['fr_ca'] and not french(path):
            lookup[address(row['fr_ca'])[0]].add(path)
    pairs = {}
    for path, row in records.items():
        if not french(path):
            continue
        en = address(row['en_ca'])[0]
        if len(lookup[path]) == 1:
            en = next(iter(lookup[path]))
        # The archived shovel article points to the wrong resource section.
        if en == '/resources/how-to/snow-shovel-buying-guide':
            en = '/resources/guides/snow-shovel-buying-guide'
        if en not in records:
            continue
        if en in pairs:
            raise ValueError(f'Ambiguous translation in archived inventory: {en} and {path}')
        pairs[path] = en
        pairs[en] = path
    for path, other in [('/tools', '/fr/outils'), ('/fr/outils', '/tools')]:
        records[path] = dict(records['/fr/ressources' if french(path) else '/resources'], path=path)
        pairs[path] = other
    return records, pairs


def alternates(path, pairs):
    if path not in pairs:
        return {}
    en, fr = (pairs[path], path) if french(path) else (path, pairs[path])
    return {'en-ca': ORIGIN + en, 'fr-ca': ORIGIN + fr, 'x-default': ORIGIN + en}


class Document(HTMLParser):
    """Read rendered elements separately from structured data and executable scripts."""
    def __init__(self, path, filename):
        super().__init__()
        self.path = path
        self.issues = []
        self.ids, self.controls, self.anchors, self.assets = set(), set(), set(), set()
        self.references, self.switches = set(), []
        self.stack, self.nodes, self.forms, self.crumbs, self.questions = [], [], [], [], []
        self.meta, self.alts, self.canonicals, self.headings = {}, {}, [], []
        self.lang = self.title = self.mode = ''
        self.text = []
        self.stats = Counter()
        self.in_main = self.in_crumbs = self.in_form = False
        self.details = []
        self.feed(filename.read_text(encoding='utf-8'))
        self.close()
        self.check(not self.stack, 'unclosed elements ' + str(self.stack[-4:]))
        self.check(not self.controls - self.ids, 'unresolved label or ARIA IDs ' + str(sorted(self.controls - self.ids)))

    def check(self, ok, issue):
        if not ok and len(self.issues) < 30:
            self.issues.append(issue)

    def handle_starttag(self, tag, attrs):
        a = {k: v or '' for k, v in attrs}
        self.check(len(a) == len(attrs), f'duplicate attribute on <{tag}>')
        if tag not in VOID:
            self.stack.append(tag)
        if 'id' in a:
            self.check(a['id'] and a['id'] not in self.ids, 'empty or duplicate ID ' + a['id'])
            self.ids.add(a['id'])
        for attr in ('for', 'aria-labelledby', 'aria-describedby', 'aria-controls'):
            self.controls.update(a.get(attr, '').split())
        if tag == 'html':
            self.lang = a.get('lang', '')
        if tag == 'main':
            self.in_main = True
            self.stats['main'] += 1
            self.check(self.path == '/404.html' or a.get('id') == 'main', 'main landmark without id="main"')
        if tag == 'meta':
            key = (a.get('property') or a.get('name') or ('charset' if 'charset' in a else '')).lower()
            if key:
                self.check(key not in self.meta, 'duplicate meta ' + key)
                self.meta[key] = a.get('content', a.get('charset', ''))
        if tag == 'link':
            rel, href = a.get('rel', ''), a.get('href', '')
            if rel == 'canonical':
                self.canonicals.append(href)
            elif rel == 'alternate' and 'hreflang' in a:
                lang = a['hreflang'].lower()
                self.check(lang not in self.alts, 'duplicate alternate ' + lang)
                self.alts[lang] = href
            elif rel in ('stylesheet', 'icon', 'apple-touch-icon', 'manifest', 'preload', 'modulepreload'):
                self.assets.add(href)
        if tag == 'nav' and 'crumbs' in a.get('class', '').split():
            self.in_crumbs = True
        if tag == 'a':
            self.stats['links'] += 1
            self.anchors.add(a.get('href', ''))
            if 'locale' in a.get('class', '').split():
                self.switches.append(a.get('href', ''))
        if self.in_crumbs and (tag == 'a' or a.get('aria-current') == 'page'):
            self.crumbs.append([a.get('href', self.path), []])
            self.mode, self.text = tag, self.crumbs[-1][1]
        if tag == 'img':
            self.stats['images'] += 1
            self.check('alt' in a, 'image without alt ' + a.get('src', ''))
            self.check(a.get('src') or a.get('srcset'), 'empty image source')
        if tag in ('img', 'script', 'video', 'source', 'audio', 'iframe', 'track', 'input') and 'src' in a:
            self.assets.add(a['src'])
        if tag in ('image', 'use'):
            ref = a.get('href') or a.get('xlink:href', '')
            (self.references if ref.startswith('#') else self.assets).add(ref)
        if 'poster' in a:
            self.assets.add(a['poster'])
        if 'srcset' in a:
            for src in a['srcset'].split(','):
                if src.strip():
                    self.assets.add(src.strip().split()[0])
        self.assets.update(CSS_URL.findall(a.get('style', '')))
        if tag == 'form':
            self.check(not self.in_form, 'nested forms')
            self.in_form = True
            self.forms.append((a, {}))
        if self.in_form and tag in ('input', 'select', 'textarea', 'button') and a.get('name'):
            self.forms[-1][1][a['name']] = a
        if tag == 'details' and self.in_main:
            # Optional quote fields are a separate disclosure, outside the Q&A.
            optional = self.in_form and 'quote-more' in a.get('class', '').split()
            self.details.append([[], [], False, optional])
        # The disclosure on each privacy page contains an entire archived
        # policy article. It is separate from the question/answer sections.
        if tag == 'article' and self.details and self.path in ('/privacy', '/fr/confidentialite'):
            self.details[-1][3] = True
        if tag == 'summary' and self.details:
            self.details[-1][2] = True
        if tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'title', 'script', 'style'):
            self.mode, self.text = tag, []
            if tag == 'script' and a.get('type') == 'application/ld+json':
                self.mode = 'ld'
            if tag == 'h1':
                self.check(self.in_main, 'H1 outside main')
        if tag == 'br':
            self.handle_data(' ')

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_data(self, text):
        if self.mode:
            self.text.append(text)
        if self.details and self.mode not in ('script', 'style', 'ld'):
            self.details[-1][0 if self.details[-1][2] else 1].append(text)

    def handle_endtag(self, tag):
        if not self.stack or tag != self.stack[-1]:
            self.check(False, f'unexpected </{tag}> after {self.stack[-1:]}')
            if tag not in self.stack:
                return
            while self.stack[-1] != tag:
                self.stack.pop()
        self.stack.pop()
        if tag == 'main':
            self.in_main = False
        if tag == 'form':
            self.in_form = False
        if tag == 'nav':
            self.in_crumbs = False
        if tag == 'summary' and self.details:
            self.details[-1][2] = False
        if tag == 'details' and self.details:
            q, a, _, policy = self.details.pop()
            if not policy:
                self.questions.append((compact(''.join(q)), compact(''.join(a))))
        if tag == 'script' and self.mode == 'ld':
            try:
                data = json.loads(''.join(self.text))
                self.check(data['@context'] == 'https://schema.org', 'wrong JSON-LD context')
                self.nodes.extend(data.get('@graph', [data]))
            except (ValueError, KeyError, TypeError):
                self.check(False, 'invalid JSON-LD')
        elif self.mode != tag:
            return
        elif tag == 'style':
            self.assets.update(CSS_URL.findall(''.join(self.text)))
        elif tag == 'title':
            self.check(not self.title, 'duplicate title')
            self.title = compact(''.join(self.text))
        elif tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            value = compact(''.join(self.text))
            self.check(value, f'empty {tag}')
            self.headings.append((tag, value))
        self.mode, self.text = '', []


def audit_graph(doc):
    check, path = doc.check, doc.path
    nodes = {n['@type']: n for n in doc.nodes}
    doc.stats.update(nodes.keys())
    check(len(nodes) == len(doc.nodes), 'duplicate top-level schema type')
    page_type = 'CollectionPage' if 'CollectionPage' in nodes else 'WebPage'
    check({'WebSite', page_type, 'Organization'} <= nodes.keys(), 'incomplete page graph')
    page = nodes.get(page_type, {})
    check(page.get('inLanguage') == doc.lang and page.get('url') == ORIGIN + path, 'WebPage language or URL')
    check(page.get('name') == doc.title and page.get('description') == doc.meta.get('description'), 'WebPage text vs head')
    check(page.get('image') == doc.meta.get('og:image'), 'WebPage image vs social image')
    check(nodes.get('Organization', {}).get('url') == ORIGIN + '/', 'Organization URL')
    check(nodes.get('Organization', {}).get('email') == 'info@snow.ca', 'Organization email')
    ids = [n.get('@id') for n in doc.nodes]
    check(None not in ids and len(set(ids)) == len(ids), 'duplicate or missing schema @id')
    for node in doc.nodes:
        for key in ('mainEntityOfPage', 'isPartOf', 'publisher', 'breadcrumb', 'mainEntity'):
            ref = node.get(key)
            if isinstance(ref, dict) and '@id' in ref:
                check(ref['@id'] in ids, 'unknown schema reference ' + ref['@id'])
        for key in ('logo', 'image'):
            if key in node:
                doc.assets.add(node[key])
        if node.get('@type') in ('Article', 'Service', 'Product', 'FAQPage'):
            check(node.get('url') == ORIGIN + path, node['@type'] + ' URL')
    faq = []
    for item in nodes.get('FAQPage', {}).get('mainEntity', []):
        answer = item.get('acceptedAnswer', {})
        check(item.get('@type') == 'Question' and answer.get('@type') == 'Answer', 'FAQ schema types')
        faq.append((compact(item.get('name', '')), compact(answer.get('text', ''))))
    check(all(q and a for q, a in faq) and bool(faq) == ('FAQPage' in nodes), 'empty FAQ schema')
    check(faq == doc.questions, f'FAQ mismatch between visible disclosures ({len(doc.questions)}) and schema ({len(faq)})')
    doc.stats['answers'] += len(faq)
    trail = nodes.get('BreadcrumbList', {}).get('itemListElement', [])
    check(bool(trail) == (path not in HOMES), 'missing or unexpected breadcrumb')
    for i, item in enumerate(trail, 1):
        check(item.get('@type') == 'ListItem' and item.get('position') == i, 'breadcrumb position')
        check(item.get('item', '').startswith(ORIGIN + '/'), 'noncanonical breadcrumb URL')
        doc.references.add(item.get('item', ''))
    if trail:
        check(trail[-1].get('item') == ORIGIN + path, 'breadcrumb does not end at this page')
        if doc.crumbs:
            visible = [(urljoin(ORIGIN + path, href), compact(''.join(label))) for href, label in doc.crumbs]
            check(visible == [(i.get('item'), i.get('name')) for i in trail], 'breadcrumb vs visible navigation')


def audit_forms(doc):
    kinds = []
    for attrs, controls in doc.forms:
        method = attrs.get('method', 'get').lower()
        action = attrs.get('action', '')
        if attrs.get('data-local') in ('cost', 'blower', 'salt', 'tender'):
            doc.check(not controls and not action and method == 'get' and 'hidden' in attrs, 'local tool can leak inputs')
            continue
        if method == 'get':
            doc.check(action == ('/fr/villes' if french(doc.path) else '/cities'), 'incorrect search action')
            doc.references.add(action)
            continue
        doc.check(method == 'post' and action == FORMSPREE,
                  f'invalid form action {method} {action}')
        doc.check(attrs.get('enctype') == 'multipart/form-data', 'form encoding')
        kind = controls.get('kind', {}).get('value', '')
        kinds.append(kind)
        doc.check(kind in ('quote', 'contact', 'notify'), 'unknown form kind ' + kind)
        doc.check(attrs.get('data-kind') == kind, 'form kind differs from browser hook')
        doc.check(controls.get('locale', {}).get('value') == doc.lang[:2], 'form locale')
        doc.check(controls.get('page', {}).get('value') == doc.path, 'incorrect form source page')
        doc.check('email' in controls and '_gotcha' in controls, 'missing email or Formspree spam trap')
        doc.check(bool(controls.get('_subject', {}).get('value', '').strip()), 'missing subject')
        if kind == 'quote':
            doc.check(QUOTE_FIELDS <= controls.keys(), f'missing quote fields {sorted(QUOTE_FIELDS - controls.keys())}')
            photos = controls.get('images[]', {})
            doc.check(photos.get('type') == 'file' and 'multiple' in photos, 'missing multiple image input')
        if kind == 'notify':
            feature = controls.get('feature', {}).get('value')
            doc.check(feature in ('marketplace', 'crew', 'accounts'), 'unknown signup feature')
        if kind == 'contact':
            doc.check({'message', 'name'} <= controls.keys(), 'missing contact fields')
        doc.stats[kind + '_forms'] += 1
    if doc.path in ('/quote', '/fr/soumission'):
        doc.check('quote' in kinds, 'quote form missing')
    if doc.path in ('/contact', '/fr/contact'):
        doc.check('contact' in kinds, 'contact form missing')
    if doc.path in ('/cabinet', '/fr/cabinet', '/marketplace', '/fr/marche', '/crew', '/fr/equipage'):
        doc.check('notify' in kinds, 'signup form missing')


def parse(item):
    path, filename = item
    doc = Document(path, filename)
    check, meta = doc.check, doc.meta
    h1 = [value for tag, value in doc.headings if tag == 'h1']
    check(len(h1) == 1, f'expected one H1, saw {len(h1)}')
    check(doc.stats['main'] == 1, 'expected one main landmark')
    check(doc.lang == LANGS[french(path)], 'incorrect HTML language ' + doc.lang)
    check(doc.title and meta.get('viewport') and meta.get('charset', '').lower() == 'utf-8', 'title, viewport or charset')
    if path != '/404.html':
        check(doc.canonicals == [ORIGIN + path], 'canonical ' + str(doc.canonicals))
        for field in ('description', 'robots', 'google-site-verification', 'og:image', 'og:image:alt'):
            check(meta.get(field, '').strip(), 'missing ' + field)
        check(meta.get('og:locale') == doc.lang.replace('-', '_'), 'Open Graph locale')
        check(meta.get('og:url') == ORIGIN + path, 'Open Graph URL')
        check(meta.get('twitter:card') == 'summary_large_image', 'Twitter card')
        for field, value in [('title', doc.title), ('description', meta.get('description'))]:
            check(meta.get('og:' + field) == value == meta.get('twitter:' + field), 'social ' + field)
        for field in ('image', 'image:alt'):
            check(meta.get('og:' + field) == meta.get('twitter:' + field), 'Twitter vs Open Graph ' + field)
        check(meta.get('og:image', '').startswith(ORIGIN + '/'), 'absolute social image')
        doc.assets.add(meta.get('og:image', ''))
        audit_graph(doc)
        audit_forms(doc)
    else:
        check('noindex' in meta.get('robots', ''), '404 must be noindex')
    return SimpleNamespace(path=path, issues=doc.issues, ids=doc.ids, anchors=doc.anchors,
                           references=doc.references, switches=doc.switches,
                           alts=doc.alts, title=doc.title, meta=meta, assets=doc.assets,
                           stats=doc.stats, lang=doc.lang)


def image_size(file):
    with file.open('rb') as stream:
        data = stream.read(32)
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        return tuple(int.from_bytes(data[i:i+4], 'big') for i in (16, 20))
    if data.startswith(b'RIFF') and data[8:12] == b'WEBP':
        if data[12:16] == b'VP8 ':
            return tuple(int.from_bytes(data[i:i+2], 'little') & 16383 for i in (26, 28))
        if data[12:16] == b'VP8X':
            return tuple(int.from_bytes(data[i:i+3], 'little') + 1 for i in (24, 27))
        if data[12:16] == b'VP8L':
            n = int.from_bytes(data[21:25], 'little')
            return (n & 16383) + 1, ((n >> 14) & 16383) + 1
    return None


def crawl(start, links, same_language=False):
    distance = {src: 0 for src in start}
    todo = deque(distance)
    while todo:
        path = todo.popleft()
        for target in links.get(path, ()):
            if target not in distance and (not same_language or french(path) == french(target)):
                distance[target] = distance[path] + 1
                todo.append(target)
    return distance


def sitemap(root, pages, expected, check):
    """Require exactly one entry per indexable page and no unpaired declarations."""
    sm = ET.parse(root / 'sitemap.xml').getroot()
    check(sm.tag == '{http://www.sitemaps.org/schemas/sitemap/0.9}urlset', '/sitemap.xml', 'sitemap namespace')
    seen = set()
    for node in sm.findall('{*}url'):
        url = node.findtext('{*}loc', '')
        path = address(url)[0]
        check(url == ORIGIN + path and path not in seen, path, 'noncanonical or duplicate sitemap URL')
        seen.add(path)
        hreflang = {}
        for link in node.findall('{http://www.w3.org/1999/xhtml}link'):
            lang = link.get('hreflang', '').lower()
            check(lang not in hreflang and link.get('rel') == 'alternate', path, 'invalid sitemap alternate')
            hreflang[lang] = link.get('href')
        if path in pages:
            check(hreflang == pages[path].alts, path, 'sitemap vs head hreflang')
    for path in sorted(expected - seen):
        check(False, path, 'indexable page missing from sitemap')
    for path in sorted(seen - expected):
        check(False, path, 'unexpected sitemap entry')
    return len(seen)


def run(root, workers):
    inventory, pairs = original_inventory()
    errors, duplicates = defaultdict(list), defaultdict(list)
    links, totals = defaultdict(set), Counter()
    files, entries, sizes = set(), {}, {}

    def check(ok, path, message):
        if not ok:
            errors[message].append(path)

    if not (root / 'sitemap.xml').is_file():
        raise SystemExit('Build the full document root first with python3 rebuild/build.py --no-package')
    for file in sorted(root.rglob('*')):
        name = '/' + file.relative_to(root).as_posix()
        check(not file.is_symlink(), name, 'symlink in document root')
        if not file.is_file():
            continue
        check(file.stat().st_size > 0, name, 'empty file')
        check(name in ('/metrics.php', '/weather.php') or file.suffix.lower() not in ('.php', '.ini'), name, 'unexpected local server code or configuration')
        files.add(name)
        if file.name == 'index.html' or name == '/404.html':
            entries[name.removesuffix('/index.html') or '/'] = file
        elif file.suffix == '.html':
            check(False, name, 'HTML outside canonical tree')
        elif file.suffix in ('.webp', '.png'):
            sizes[name] = image_size(file)
            check(sizes[name] and min(sizes[name]) > 0, name, 'unrecognized or empty image')
        elif file.suffix == '.svg':
            check(ET.parse(file).getroot().tag.split('}')[-1] == 'svg', name, 'invalid SVG')
    expected = set(inventory) | {'/404.html'}
    for path in sorted(expected - entries.keys()):
        check(False, path, 'missing HTML file')
    for path in sorted(entries.keys() - expected):
        check(False, path, 'unexpected page')
    for asset in ('/.htaccess', '/robots.txt', '/manifest.webmanifest', '/favicon.ico'):
        check(asset in files, asset, 'missing deployment file')

    with ProcessPoolExecutor(max_workers=workers) as pool:
        pages = {d.path: d for d in pool.map(parse, entries.items(), chunksize=24)}
    referenced = set()
    exterior = set()

    def reference(src, href, asset=False, anchor=False):
        if not href:
            check(False, src, 'empty URL')
            return
        if asset and href.startswith('data:'):
            return
        if href.startswith(('mailto:', 'tel:')) and anchor:
            check(len(href.split(':', 1)[1].strip()) > 0, src, 'empty telephone or email link')
            return
        if href.startswith('/') and not href.startswith('//'):
            url = ORIGIN + href
        else:
            url = urljoin(ORIGIN + src, href)
        if not url.startswith(ORIGIN + '/'):
            check(not asset and url.startswith(('https://', 'http://')), src, 'unexpected URL ' + href[:120])
            exterior.add(url)
            return
        path, fragment = address(url)
        if path in pages and path != '/404.html' and not asset:
            if anchor:
                links[src].add(path)
            if fragment:
                totals['fragments'] += 1
                check(fragment in pages[path].ids, src, f'missing fragment {path}#{fragment}')
            return
        check(path in files and not path.endswith(('.html', '.php')), src, 'missing or noncanonical target ' + path)
        referenced.add(path)

    archived_home = (REBUILD.parent / 'site/index.html').read_text(encoding='utf-8')
    verification = re.search(r'name="google-site-verification" content="([^"]+)"', archived_home)[1]
    for path, page in pages.items():
        for issue in page.issues:
            check(False, path, issue)
        for href in sorted(page.anchors):
            reference(path, href, anchor=True)
        for href in sorted(page.references):
            reference(path, href)
        for href in sorted(page.assets):
            reference(path, href, asset=True)
        if path not in inventory:
            continue
        totals.update(page.stats)
        row, meta = inventory[path], page.meta
        check('#main' in page.anchors, path, 'missing skip link')
        check(meta.get('robots') == row['robots'], path, 'robots directive changed')
        check(meta.get('google-site-verification') == verification, path, 'verification tag changed')
        check(meta.get('og:type') == ('article' if row['section'] == 'Articles' else 'website'), path, 'Open Graph type')
        check(bool(page.stats['CollectionPage']) == (row['section'] in ('National equipment','National supplies')), path, 'collection schema')
        check(page.stats['Product'] == 0, path, 'unsupported product schema')
        check(bool(page.stats['Article']) == (row['section'] == 'Articles'), path, 'Article schema coverage')
        check(page.alts == alternates(path, pairs), path, 'missing or wrong hreflang')
        if path in pairs:
            other = pairs[path]
            check(other in pages and pages[other].alts == page.alts, path, 'nonreciprocal hreflang')
            check(page.switches == [other], path, 'language switch differs from translation')
            check(meta.get('og:locale:alternate') == LANGS[french(other)].replace('-', '_'), path, 'alternate Open Graph locale')
        else:
            check(len(page.switches) == 1 and french(page.switches[0]) != french(path), path, 'missing language fallback')
        if 'og:image:width' in meta or 'og:image:height' in meta:
            image = address(meta.get('og:image', ''))[0]
            declared = tuple(meta.get('og:image:' + dim) for dim in ('width', 'height'))
            check(image in sizes and sizes[image] and tuple(map(str, sizes[image])) == declared,
                  path, 'incorrect social image size ' + image)
        for key, value in [('title', page.title), ('description', meta.get('description', ''))]:
            duplicates[(key, value)].append(path)

    for name in sorted(files):
        if name.endswith('.css'):
            css = (root / name[1:]).read_text(encoding='utf-8')
            for href in CSS_URL.findall(re.sub(r'/\*.*?\*/', '', css, flags=re.S)):
                reference(name, href, asset=True)
        if name.endswith('.webmanifest'):
            manifest = json.loads((root / name[1:]).read_bytes())
            reference(name, manifest['start_url'])
            for icon in manifest['icons']:
                reference(name, icon['src'], asset=True)
    for name in ('llms.txt', 'llms-fr.txt', 'fr/llms.txt'):
        file = root / name
        check(file.is_file(), '/' + name, 'missing AI guide')
        if file.is_file():
            for href in re.findall(r'\]\(([^)]+)\)', file.read_text(encoding='utf-8')):
                reference('/' + name, href)
    robots = (root / 'robots.txt').read_text(encoding='utf-8')
    check('Sitemap: ' + ORIGIN + '/sitemap.xml' in robots.splitlines(), '/robots.txt', 'sitemap reference')
    listed = {p for p, row in inventory.items() if row['noindex'] == 'False'}
    entries = sitemap(root, pages, listed, check)
    distances = crawl(HOMES, links)
    for path in sorted(inventory.keys() - distances.keys()):
        check(False, path, 'no link path from either homepage')
    mono = crawl(HOMES, links, same_language=True)
    for path in sorted(inventory.keys() - mono.keys()):
        check(False, path, 'no same-language link path from home')

    print(f'Checked {len(pages):,} HTML files including the 404 page, {entries:,} sitemap URLs and {len(pairs)//2:,} translation pairs.')
    print(f'{totals["links"]:,} anchors, {totals["fragments"]:,} fragment references, {len(referenced):,} referenced static files, '
          f'{totals["images"]:,} image tags. {len(exterior):,} external URLs were left offline.')
    print(f'{len(distances):,} pages reached via HTML links, {len(mono):,} in their own language. '
          f'English and French maximum depths: ' + ', '.join(str(max(crawl([p], links, True).values())) for p in HOMES) + '.')
    print(f'{totals["answers"]:,} FAQ pairs on {totals["FAQPage"]:,} pages. '
          f'{totals["Article"]:,} articles, {totals["Service"]:,} services, {totals["Product"]:,} products, {totals["CollectionPage"]:,} collections.')
    print(f'{totals["quote_forms"]} quote, {totals["contact_forms"]} contact, {totals["notify_forms"]} signup forms.')
    for (key, _), paths in duplicates.items():
        if len(paths) > 1:
            check(False, ', '.join(paths[:4]), f'duplicate {key}')
    if errors:
        print(f'{sum(map(len, errors.values())):,} findings in {len(errors):,} groups', file=sys.stderr)
        for label, paths in sorted(errors.items(), key=lambda item: -len(item[1]))[:80]:
            print(f'{len(paths):>5}  {label}  —  {", ".join(paths[:5])}', file=sys.stderr)
        return 1
    print('All offline checks passed.')
    return 0


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root', type=Path, nargs='?', default=REBUILD / 'out/public')
    cli.add_argument('--workers', type=int, default=4)
    args = cli.parse_args()
    sys.exit(run(args.root.resolve(), args.workers))
