#!/usr/bin/env python3
"""Verify the Snow.ca archive and exercise its local server without internet access."""
import csv
import hashlib
import html
import json
import re
import threading
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime
from email.utils import parsedate_to_datetime
from http.client import HTTPConnection
from urllib.parse import urljoin, urlsplit
from zipfile import ZipFile

from extract_client_data import extract
from images import image_rows
from lookup import build as build_lookup
from preview import (ARCHIVE, RECORDS, ROOT, ROUTES, SITE, VARIANTS, ORIGIN,
                     Replay, Server, component_payload, read_record)
from url_map import make_rows

STREAM = re.compile(rb'<script[^>]*>\s*self\.__next_f\.push\(.*?</script>', re.S)
WEATHER = re.compile(rb'<span class="tabular" style="color:var\(--paper\)">[^<]*</span>'
                     rb'<span style="opacity:0.6">[^<]+</span>')
FALLBACK = '/_next/image?url=%2Fimages%2Fhero%2Finsurance-commercial.webp&w=640&q=75'


def check(condition, name):
    if not condition:
        raise ValueError('Verification failed for ' + str(name))


def inventory(name):
    with (ROOT / 'docs' / (name + '.csv')).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify_rechecks():
    with (ARCHIVE / 'recheck.csv').open(encoding='utf-8', newline='') as f:
        later = list(csv.DictReader(f))
    check(len(later) == len(RECORDS), 'repeat comparison count')
    modes, names = Counter(), set()
    with ZipFile(ARCHIVE / 'changed-responses.zip') as z:
        for a, b in zip(RECORDS, later):
            check(a['url'] == b['url'] and a['status'] == int(b['status']), b['url'])
            check(parsedate_to_datetime(a['headers']['date']) < datetime.fromisoformat(b['checked_utc']),
                  'capture order ' + b['url'])
            mode = 'identical'
            name = b['repeat_member']
            if name:
                check(name == a['path'] and name not in names, name)
                names.add(name)
                original, repeat = read_record(a), z.read(name)
                check(sha(repeat) == b['sha256'] and original != repeat, name)
                first, second = (STREAM.sub(b'', data) for data in (original, repeat))
                if first == second:
                    mode = 'Next.js stream only'
                else:
                    check(WEATHER.sub(b'', first) == WEATHER.sub(b'', second), 'weather revision ' + name)
                    mode = 'weather and Next.js stream'
            else:
                check(a['sha256'] == b['sha256'], b['url'])
            check(mode == b['comparison'], b['url'])
            modes[mode] += 1
        check(sorted(names) == sorted(z.namelist()), 'repeat ZIP members')
    check(modes == {'identical': 10578, 'Next.js stream only': 52, 'weather and Next.js stream': 80},
          'live comparison totals')


def verify_capture():
    urls = {r['url'] for r in RECORDS}
    check(len(urls) == len(RECORDS) == 10710, 'response count')
    check(Counter(r['status'] for r in RECORDS) == {200: 7220, 301: 14, 308: 3302, 404: 174},
          'response status codes')
    routing, pages, files, assets, responsive, queries = {}, set(), set(), set(), set(), set()
    for row in RECORDS:
        url, name = row['url'], row['path']
        u = urlsplit(url)
        check(u.hostname in ('snow.ca', 'www.snow.ca'), url)
        data = read_record(row)
        check(len(data) == row['bytes'] and sha(data) == row['sha256'], name)
        files.add(name.partition('!')[0])
        if row['status'] != 200 or not url.startswith(ORIGIN + '/'):
            dest = row['headers'].get('location')
            if dest:
                check(urljoin(url, dest) in urls, 'redirect target ' + url)
            routing[url] = dict(status=row['status'], location=urljoin(url, dest) if dest else '')
        if name.startswith('site/') and name.endswith('/index.html'):
            pages.add(u.path)
            check(SITE / u.path[1:] / 'index.html' == ROOT / name, name)
            check(data.endswith(b'</html>') and b'<title>' in data, name)
            for value in re.findall(rb'href="(/(?:quote|fr/soumission)\?[^"]+)"', data):
                queries.add(html.unescape(value.decode()))
        if name.endswith('.html'):
            assets.update(s.decode() for s in re.findall(rb'/_next/static/(?:chunks|media)/[\w.~-]+\.(?:js|css|woff2)', data))
            assets.update(s.decode() for s in re.findall(rb'/images/[a-z0-9./-]+\.(?:webp|png|jpg|svg)', data))
            responsive.update(html.unescape(s.decode()) for s in re.findall(
                rb'/_next/image\?url=[A-Za-z0-9_.%~-]+&amp;w=\d+&amp;q=\d+', data))
        elif name.endswith('.css'):
            for dep in re.findall(rb"""url\(['"]?(\.\./media/[^)'"]+)""", data):
                assets.add(urljoin(u.path, dep.decode()))
    check(routing == json.loads((ARCHIVE / 'routing.json').read_text(encoding='utf-8')), 'routing table')
    for folder in (SITE, ARCHIVE / 'queries', ARCHIVE / 'observations', ARCHIVE / 'variants'):
        actual = {p.relative_to(ROOT).as_posix() for p in folder.rglob('*')
                  if p.is_file() and p.name != '.DS_Store'}
        prefix = folder.relative_to(ROOT).as_posix() + '/'
        check(actual == {f for f in files if f.startswith(prefix)}, prefix)
    check(assets and all(ROUTES[k]['status'] == 200 for k in assets), 'script, style, image and font links')
    check(len(responsive) == 1253 and len(VARIANTS) == 1252 and responsive - ROUTES.keys() == {FALLBACK},
          'responsive image URLs and known exception')
    check(len(queries) == 1919 and all(ROUTES[q]['status'] == 200 for q in queries), 'linked quote URLs')
    verify_rechecks()
    print(f'Checked {len(urls):,} original responses, routes, asset dependencies and second reads.')
    return pages


def verify_inventories(pages):
    rows = inventory('pages')
    check(len(rows) == len(pages) == 3809 and {r['path'] for r in rows} == pages, 'page inventory')
    check(Counter(r['lang'] for r in rows) == {'en-CA': 3443, 'fr-CA': 366}, 'language counts')
    check(all(r['canonical_ok'] == 'True' and r['json_errors'] == '0' and r['h1_count'] == '1'
              for r in rows), 'canonical URLs, JSON-LD and headings')
    locs = [urlsplit(loc.text).path or '/' for loc in ET.parse(SITE / 'sitemap.xml').iterfind('.//{*}loc')]
    check(len(locs) == 2973 and len(set(locs)) == 2972 and locs.count('/fr') == 2, 'sitemap duplicate')
    check(set(locs) == {r['path'] for r in rows if r['in_sitemap'] == 'True'}, 'sitemap coverage')
    for key, table, count in [('faq_count', 'questions', 13342), ('service_count', 'services', 6756),
                              ('product_count', 'products', 9)]:
        records = inventory(table)
        check(len(records) == count and Counter(r['path'] for r in records) ==
              Counter({r['path']: int(r[key]) for r in rows if int(r[key])}), table)
    broken = [r for r in inventory('link-issues') if r['issue'] == 'anchor destination']
    check(len(broken) == 867 and len({r['target'] for r in broken}) == 20, 'source defects')
    for r in broken:
        check(ROUTES[r['target']]['status'] == 404 and r['expected_target'] in pages, r['source'])
    images = [{k: str(v) for k, v in row.items()} for row in image_rows()]
    check(len(images) == 161 and images == inventory('images'), 'image inventory')
    urls = list(make_rows())
    check(len(urls) == 9262 and urls == inventory('url-map'), 'URL inventory')
    check(sum(r['kind'] == 'quote option' for r in urls) == 1953, 'form options')
    check((ROOT / 'docs/lookup.html').read_text(encoding='utf-8') == build_lookup(), 'search index')
    exports = extract(SITE / '_next/static/chunks')
    folder = ARCHIVE / 'content'
    check(len(exports) == 36 and set(exports) == {p.stem for p in folder.glob('*.json')}, 'content list')
    for key, obj in exports.items():
        body = (json.dumps(obj, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
        check((folder / (key + '.json')).read_bytes() == body, key)
    print(f'Matched {len(pages):,} pages, the sitemap, {len(urls):,} URL records, images and 36 editable exports.')


def verify_replay(pages):
    with Server(('127.0.0.1', 0), Replay) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def request(path, status=200, method='GET', **headers):
            conn = HTTPConnection('127.0.0.1', server.server_port, timeout=20)
            try:
                conn.request(method, path, headers=headers)
                res = conn.getresponse()
                data = res.read()
                check(res.status == status, f'{method} {path} expected {status}, got {res.status}')
                check(res.getheader('X-Robots-Tag') == 'noindex, nofollow' and
                      ("connect-src 'self'" in res.getheader('Content-Security-Policy') or
                       "default-src 'none'" in res.getheader('Content-Security-Policy')), 'preview policy')
                return res, data
            finally:
                conn.close()

        try:
            for path, row in ROUTES.items():
                res, data = request(path, row['status'])
                check(sha(data) == row['sha256'], path)
                if row['status'] == 308:
                    check(res.getheader('Location') == row['headers']['location'], path)
                if path in pages or (path.startswith(('/quote?', '/fr/soumission?')) and row['status'] == 200):
                    res, payload = request(path, RSC='1')
                    check(res.getheader('Content-Type').startswith('text/x-component') and
                          payload and payload == component_payload(data), path)

            for path in ('/', '/fr', '/quote', '/fr/soumission'):
                _, data = request(path, Accept='text/html')
                check(b'https://app.wtf.ca' not in data and b'/_offline/stub.js#' in data, path)
            _, img = request(FALLBACK)
            check(sha(img) == ROUTES['/images/hero/insurance-commercial.webp']['sha256'], 'image fallback')
            res, _ = request('/fr', **{'RSC': '1', 'Next-Url': '/'})
            check(res.getheader('Content-Type').startswith('text/html'), 'language switch')
            _, lookup = request('/_offline/urls')
            check(lookup == (ROOT / 'docs/lookup.html').read_bytes(), 'local URL lookup')
            for bad in ('/../README.md', '/archive/responses.jsonl', '/missing', '/fr/absent',
                        '/_next/image?url=https://example.org/image&w=256&q=75'):
                request(bad, 404)
            res, _ = request('/quote/?test=1', 308)
            check(res.getheader('Location') == '/quote?test=1', 'query preservation')
            for method in ('GET', 'POST', 'PUT', 'PATCH', 'DELETE'):
                request('/api/quote', 503, method)
            request('/api/notify', 503, 'POST')
            request('/api/v1/storms', 204)
            for path in ('/merch', '/fr/boutique', '/cabinet/account', '/fr/cabinet/compte',
                         '/marketplace/used-snow-equipment'):
                request(path, 503)
        finally:
            server.shutdown()
            thread.join()
    print(f'Replayed {len(ROUTES):,} responses on loopback. Navigation and submission controls passed.')


if __name__ == '__main__':
    with (ROOT / 'SHA256SUMS').open(encoding='utf-8') as index:
        files = {}
        for line in index:
            digest, name = line.rstrip('\n').split('  ', 1)
            path = (ROOT / name).resolve()
            check(ROOT in path.parents and name not in files, name)
            check(sha(path.read_bytes()) == digest, name)
            files[name] = digest
        check(set(files) == {p.relative_to(ROOT).as_posix()
                             for folder in ['site', 'archive', 'docs', 'tools']
                             for p in (ROOT / folder).rglob('*')
                             if p.is_file() and '__pycache__' not in p.parts and p.name != '.DS_Store'}
              | {'README.md', '.gitignore', '.gitattributes'}, 'file checksum list')
    print(f'Checked {len(files):,} files against SHA256SUMS.')
    captured = verify_capture()
    verify_inventories(captured)
    verify_replay(captured)
