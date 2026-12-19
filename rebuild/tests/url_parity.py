"""Compare every captured Snow.ca URL against a local static release.

The default check reads the archive and the build only. Add --apache on
macOS to replay all requests over loopback, without following redirects.
"""
import argparse
from collections import Counter
import csv
from html import unescape
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlsplit
from xml.etree import ElementTree as ET

from routes import local_httpd, seo

ROOT = Path(__file__).resolve().parents[2]
APEX = 'https://snow.ca'
ORIGINAL = ROOT / 'site'
ADDITIONS = {'/fr/llms.txt', '/llms-fr.txt', '/manifest.webmanifest'}


def inventory(name):
    with (ROOT / 'docs' / name).open(encoding='utf-8', newline='') as source:
        yield from csv.DictReader(source)


def locations(folder):
    tree = ET.parse(folder / 'sitemap.xml')
    return Counter(node.text for node in tree.findall('{*}url/{*}loc'))


def metadata(public, pages):
    old, new = locations(ORIGINAL), locations(public)
    assert sum(old.values()) == 2973 and len(old) == 2972 and old[APEX + '/fr'] == 2
    assert (public / 'robots.txt').read_bytes() == (ORIGINAL / 'robots.txt').read_bytes()
    assert (public / '.htaccess').read_text(encoding='utf-8') == seo.htaccess()
    assert 'X-Robots-Tag' not in seo.htaccess()
    installed = {'/' + f.parent.relative_to(public).as_posix() if f.parent != public else '/'
                 for f in public.rglob('index.html')}
    assert installed == set(pages) | {'/tools','/fr/outils'} and len(pages) == 3809, installed ^ set(pages)
    excluded = {path for path, row in pages.items() if row['noindex'] == 'True'}
    assert excluded == {'/cabinet', '/fr/cabinet', '/marketplace', '/fr/marche'}
    assert new == Counter(APEX + path for path in installed if path not in excluded)
    assert old.keys() <= new.keys()
    assert {APEX + p for p, row in pages.items() if row['in_sitemap'] == 'True'} == old.keys()
    reciprocal = 0
    for path, row in pages.items():
        html = (public / path[1:] / 'index.html').read_text(encoding='utf-8')
        head = html.partition('</head>')[0]
        # https://snow.ca and https://snow.ca/ denote the same root URL.
        assert row['canonical'].rstrip('/') == (APEX + path).rstrip('/'), path
        assert re.findall(r'<link rel="canonical" href="([^"]+)"', head) == [APEX + path], path
        assert f'<html lang="{row["lang"]}"' in head, path
        robots = re.findall(r'<meta name="robots" content="([^"]+)"', head)
        google = re.findall(r'<meta name="googlebot" content="([^"]+)"', head)
        assert robots == [row['robots']], path
        assert (google or robots) == [row['googlebot'] or row['robots']], path
        if row['reciprocal'] == 'True':
            reciprocal += 1
            for lang in ('en_ca', 'fr_ca'):
                target = urlsplit(row[lang]).path or '/'
                assert f'hreflang="{lang.replace("_", "-").lower()}" href="{APEX + target}"'.lower() in head.lower(), path
    print(f'{len(pages)} original canonicals, languages and crawler directives preserved. '
          f'{reciprocal // 2} existing reciprocal translation pairs retained.')
    print(f'{len(old)} original sitemap URLs retained, {len(new) - len(old)} added, '
          f'{len(excluded)} indexing exclusions preserved. {len(pages) - len(old)} original pages outside old sitemap.')


def plan(public, pages):
    """Classify status and destination changes before replaying the original URLs."""
    records = [json.loads(line) for line in (ROOT / 'archive/responses.jsonl').read_text().splitlines()]
    assert len(records) == len({r['url'] for r in records}) == 10710
    queries = {r['url']: r for r in inventory('url-map.csv') if r['kind'] == 'quote option'}
    assert len(queries) == 1953
    for issue in inventory('link-issues.csv'):
        if issue['http_status'] == '404':
            target = seo.REDIRECTS[issue['target']]
            assert target in pages and (not issue['expected_target'] or target == issue['expected_target']), issue
    changes, counts = Counter(), Counter()
    cases = []
    for row in records:
        address = row['url']
        u, old = urlsplit(address), row['status']
        path, query = u.path, parse_qs(u.query)
        suffix = path + ('?' + u.query if u.query else '')
        host_redirect = u.scheme == 'http' or u.netloc == 'www.snow.ca'
        code, dest = 200, path
        if host_redirect:
            code, dest = 301, suffix
        elif old == 308:
            code, dest = 308, row['headers']['location'].removeprefix(APEX)
        elif address in queries:
            option = queries.pop(address)
            key, = query
            assert query[key] == [option['selection']] and option['canonical'] == APEX + path
            counts[key] += 1
            if key == 'lang':
                assert address == APEX + '/quote?lang=fr'
                code, dest = 308, '/fr/soumission'
            elif key == 'property_type':
                options = (public / path[1:] / 'index.html').read_text(encoding='utf-8')
                assert option['selection'] in unescape(options), address
        elif path == '/_next/image':
            code, dest = 301, query['url'][0]
            assert dest.startswith('/images/') and (public / dest[1:]).is_file()
        elif path in seo.MEDIA_ALIASES:
            code, dest = 301, seo.MEDIA_ALIASES[path]
            assert (ORIGINAL / path[1:]).read_bytes() == (public / dest[1:]).read_bytes()
        elif path.startswith('/_next/static/'):
            # Only obsolete application code and styles are intentionally retired.
            assert path.endswith(('.js', '.css')), path
            code = 404
        elif old == 404:
            if path in seo.REDIRECTS:
                code, dest = 301, seo.REDIRECTS[path]
            elif path not in ADDITIONS:
                code = 404
        else:
            assert old == 200, address
        canonical = urlsplit(dest).path
        file = public / canonical[1:]
        if code != 404:
            if canonical in pages:
                file /= 'index.html'
            assert file.is_file(), (address, dest)
        else:
            assert not file.is_file() and canonical not in pages, address
            file = public / '404.html'
        changes[old, code] += 1
        cases.append((host_redirect, u.netloc, suffix, code, dest, file))
    assert not queries and counts == {'product': 1940, 'property_type': 12, 'lang': 1}
    print('Archive status → release status', ', '.join(f'{a}→{b} {n}' for (a, b), n in sorted(changes.items())))
    print(f'{len(cases)} historical requests classified, including 1,952 quote presets and the French quote correction.')
    return cases


def replay(public, cases):
    with TemporaryDirectory() as temp:
        docroot = Path(temp).resolve() / 'public'
        # Copy rather than link: system Apache may not be allowed to read a
        # user's Documents directory. Ignore hidden files except our own rules.
        shutil.copytree(public, docroot, ignore=shutil.ignore_patterns('.*'))
        with local_httpd(docroot) as conn:
            for redirect in (False, True):
                # Test canonical content with the staging rules, then the actual
                # production HTTP and www redirects. No HTTP client follows Location.
                (docroot / '.htaccess').write_text(seo.htaccess(staging=not redirect))
                for host_redirect, host, target, code, dest, file in cases:
                    if host_redirect != redirect:
                        continue
                    conn.request('GET', target, headers={'Host': host})
                    reply = conn.getresponse()
                    body = reply.read()
                    assert reply.status == code, (target, reply.status, code)
                    if code in (301, 308):
                        expected = (APEX if redirect else f'http://snow.ca:{conn.port}') + dest
                        assert reply.getheader('Location') == expected, (target, reply.getheader('Location'), expected)
                    else:
                        assert body == file.read_bytes(), (target, file)
    print(f'{len(cases)} loopback requests matched expected status, redirect target or file bytes.')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--public', type=Path, default=ROOT / 'rebuild/out/public')
    cli.add_argument('--apache', action='store_true', help='Replay the full URL inventory on system Apache for macOS')
    args = cli.parse_args()
    root = args.public.resolve()
    pages = {r['path']: r for r in inventory('pages.csv')}
    metadata(root, pages)
    cases = plan(root, pages)
    if args.apache:
        replay(root, cases)
