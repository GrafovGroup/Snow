#!/usr/bin/env python3
"""Generate the self-contained route finder from the audit and URL map."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
ORIGIN = 'https://snow.ca'


def relative(url):
    return (url[len(ORIGIN):] or '/') if url == ORIGIN or url.startswith(ORIGIN + '/') else url


def build():
    with (DOCS / 'pages.csv').open(encoding='utf-8', newline='') as f:
        pages = {r['path']: r for r in csv.DictReader(f)}
    with (DOCS / 'link-issues.csv').open(encoding='utf-8', newline='') as f:
        fixes = {r['target']: (r['expected_target'], r['suggestion_type']) for r in csv.DictReader(f)
                 if r['issue'] == 'anchor destination' and r['expected_status'] == '200'}
    rows = []
    with (DOCS / 'url-map.csv').open(encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            path = relative(r['url'])
            dest = relative(r['redirect_to'] or r['canonical'])
            rule = r['robots'].split(',')[0]
            page = pages.get(path, {})
            label = page.get('title', '').removesuffix(' | snow.ca')
            if r['kind'] == 'quote option':
                label = 'Form language request · fr' if path == '/quote?lang=fr' else r['selection']
            other, suggestion = fixes.get(path, ('', ''))
            if page:
                other = relative(r['en_ca'] if path == '/fr' or path.startswith('/fr/') else r['fr_ca'])
            flags = []
            if suggestion == 'related product only':
                flags.append('product')
            if suggestion == 'broader topic':
                flags.append('topic')
            if page and page.get('alternate_status') == '404':
                flags.append('translation')
            if page and not page['clicks']:
                flags.append('unlinked')
            if page and r['in_sitemap'] == 'False':
                flags.append('extra')
            if path in fixes:
                flags.append('fix')
            if page.get('switch_matches') == 'False':
                flags.append('switch')
            if page.get('missing_fragments'):
                flags.append('fragment')
            rows.append([path, r['kind'], int(r['http_status']), rule, int(r['in_sitemap'] == 'True'),
                         dest if dest != path else '', label, other, flags])
    rows.sort(key=lambda r: (r[2], -r[4], len(r[0].split('/')), r[0]))
    data = json.dumps(rows, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    return (ROOT / 'tools/lookup-template.html').read_text(encoding='utf-8').replace('/* ROWS */[]', data)


if __name__ == '__main__':
    (DOCS / 'lookup.html').write_text(build(), encoding='utf-8')
