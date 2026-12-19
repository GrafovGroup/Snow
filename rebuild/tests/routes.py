"""Offline routing and packaging checks. Use --apache for a loopback-only fixture."""
import argparse
from contextlib import contextmanager
from http.client import HTTPConnection
import json
from pathlib import Path
import re
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import sleep
from urllib.parse import quote, urlsplit
from xml.etree import ElementTree as ET
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import seo


def check_pages(public=None):
    """Check against metadata defaults or read-only HTML from a completed build."""
    titles, descriptions, images = set(), set(), set()
    assert len(seo.PAGES) == 3811 and len(seo.INDEXABLE) == 3807
    assert set(seo.TOPICS) == set(seo.TOPIC_SLUGS)
    for path in seo.PAGES:
        if public:
            file = public / path[1:] / 'index.html'
            head = file.read_text(encoding='utf-8').partition('</head>')[0]
        else:
            head = seo.head({'path': path})
        assert head.count('rel="canonical"') == 1 and f'rel="canonical" href="{seo.BASE + path}"' in head, path
        assert ('content="noindex' in head) == (path not in seo.INDEXABLE), path
        assert all(p in seo.PAGES and label for p, label in seo.breadcrumbs(path)), path
        target = seo.other(path)
        assert target in seo.PAGES and seo._fr(target) != seo._fr(path), path
        if path in seo.PAIRS:
            assert seo.other(target) == path and head.count('hreflang=') == 3
            assert f'href="{seo.BASE + target}"' in head
        else:
            assert 'hreflang=' not in head
        for pattern, seen in [(r'<title>(.+?)</title>', titles), (r'name="description" content="([^"]+)"', descriptions)]:
            val = re.search(pattern, head)[1]
            assert val.strip() and val not in seen, (path, val)
            seen.add(val)
        image = urlsplit(re.search(r'property="og:image" content="([^"]+)"', head)[1])
        assert image.netloc == 'snow.ca' and image.scheme == 'https'
        images.add(image.path)
        graph = json.loads(re.search(r'<script type="application/ld\+json">(.+?)</script>', head)[1])['@graph']
        web = next(n for n in graph if n['@type'] in ('WebPage', 'CollectionPage'))
        assert web['url'] == seo.BASE + path and web['image'] == image.geturl()
        org = next(n for n in graph if n['@type'] == 'Organization')
        assert org['email'] == org['contactPoint']['email'] == 'info@snow.ca'
    for image in images:
        if public:
            assert (public / image[1:]).is_file(), image
        elif image != '/og-default.webp':
            assert (seo.HERE.parent / 'site' / image[1:]).is_file(), image
    for source, dest in seo.REDIRECTS.items():
        assert seo.fix(source) == dest and dest in seo.PAGES
    assert seo.fix('https://www.snow.ca/quote?lang=fr&product=salt#top') == '/fr/soumission?product=salt#top'
    assert seo.fix('/quote?city=St%20John%27s', True) == '/fr/soumission?city=St%20John%27s'
    assert seo.fix('https://example.org/quote') == 'https://example.org/quote'
    print(f'{len(titles)} pages, {len(seo.PAIRS)//2} reciprocal pairs, {len(images)} social images')


def fixture(public):
    """Generate temporary static pages for packaging and rewrite tests."""
    seo.finalize(public)
    resources = ['apple-touch-icon.png', 'icon.svg', 'favicon.ico', 'og-default.webp',
                 'assets/site.css', 'assets/site.js', 'assets/logo.svg', 'assets/interior.css',
                 'assets/interior.js', 'assets/mark.svg', 'assets/reverse.svg', 'assets/geist.woff2',
                 'assets/mono.woff2', 'metrics.php', 'weather.php', 'weather-stations.json',
                 'assets/weather.js', 'assets/weather.css', 'assets/weather-map.svg', 'assets/weather-data.js','assets/editorial.css',
                 'assets/tools.js','assets/tools.css','assets/polar-640.webp','assets/polar-1024.webp']
    resources.extend(p[1:] for p in seo._SIZES if p.startswith('/images/'))
    resources.extend(p[1:] for p in seo.MEDIA_ALIASES.values())
    for name in resources:
        file = public / name
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_text(name, encoding='utf-8')
    for path in seo.PAGES:
        directory = public / path[1:]
        directory.mkdir(exist_ok=True, parents=True)
        (directory / 'index.html').write_text(path, encoding='utf-8')


def check_release(public):
    xml = ET.parse(public / 'sitemap.xml')
    assert len(xml.getroot()) == len(seo.INDEXABLE)
    assert {n.text for n in xml.findall('.//{*}loc')} == {seo.BASE + p for p in seo.INDEXABLE}
    for link in xml.findall('.//{*}link'):
        assert urlsplit(link.attrib['href']).path in seo.INDEXABLE
    for guide in ['llms.txt', 'llms-fr.txt', 'fr/llms.txt']:
        assert 'info@snow.ca' in (public / guide).read_text()
        for path in re.findall(r'\(https://snow\.ca([^)]+)\)', (public / guide).read_text()):
            assert (public / path[1:]).is_file() or path in seo.PAGES
    stage, prod, rules = seo.package(public)
    with ZipFile(stage) as a, ZipFile(prod) as b, ZipFile(rules) as c:
        assert c.namelist() == ['.htaccess']
        assert all(i.date_time == seo.RELEASE_TIME for archive in (a, b, c) for i in archive.infolist())
        assert c.read('.htaccess') == b.read('.htaccess') == seo.htaccess().encode()
        assert a.read('.htaccess') == seo.htaccess(True).encode()
        assert a.namelist() == b.namelist()
        assert [k for k in a.namelist() if a.getinfo(k).CRC != b.getinfo(k).CRC] == ['.htaccess']
        assert not any(k.startswith(('/', '_next/')) for k in b.namelist())
        assert {k for k in b.namelist() if k.endswith(('.ini', '.php'))} == {'metrics.php', 'weather.php'}
        assert b'formspree.io' not in a.read('.htaccess')
        assert b'https://formspree.io/f/xqpbdvav' in b.read('.htaccess')
    print('Sitemap, discovery guides and all three WHC archive formats passed')


@contextmanager
def local_httpd(public):
    """Run system Apache 2.4 on macOS, bound exclusively to 127.0.0.1."""
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    root = public.parent
    modules = ('mpm_prefork unixd authz_core mime dir rewrite headers filter deflate').split()
    conf = root / 'httpd.conf'
    conf.write_text('\n'.join([
        f'ServerRoot "{root}"', f'Listen 127.0.0.1:{port}', f'ServerName 127.0.0.1:{port}',
        *(f'LoadModule {m}_module /usr/libexec/apache2/mod_{m}.so' for m in modules),
        f'PidFile "{root}/httpd.pid"', f'ErrorLog "{root}/error.log"', 'TypesConfig /etc/apache2/mime.types',
        'MaxKeepAliveRequests 0', f'DocumentRoot "{public}"', f'<Directory "{public}">',
        'Options FollowSymLinks', 'AllowOverride All', 'Require all granted', '</Directory>', '']))
    proc = subprocess.Popen(['/usr/sbin/httpd', '-f', str(conf), '-X'])
    conn = HTTPConnection('127.0.0.1', port, timeout=5)
    try:
        for _ in range(100):
            if proc.poll() is not None:
                raise RuntimeError('Apache failed to start')
            try:
                conn.connect()
                break
            except OSError:
                sleep(.05)
        yield conn
    except Exception:
        if (root / 'error.log').exists():
            print((root / 'error.log').read_text()[-1500:], file=sys.stderr)
        raise
    finally:
        conn.close()
        proc.terminate()
        try:
            proc.wait(3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def check_apache(public):
    # Simulate overwriting a previously staged release. The old handler must
    # stay unreachable even if the hosting panel leaves a stale file in place.
    (public / 'submit.php').write_text('retired handler')
    (public / '.user.ini').write_text('retired configuration')
    for name in ['.well-known/acme-challenge/check', '.well-known/pki-validation/check.txt', '.well-known/status.json']:
        file = public / name
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_text(name)
    rules = public / '.htaccess'
    rules.write_text(seo.htaccess(True))
    staging = True
    with local_httpd(public) as conn:
        def check(path, status=200, location=None, content=None, host=None, method='GET'):
            # The client stays on 127.0.0.1 and never follows Location headers.
            conn.request(method, path, headers={'Host': host} if host else {})
            reply = conn.getresponse()
            body = reply.read()
            assert reply.status == status, (path, status, reply.status, reply.getheader('Location'), body[:240])
            assert ('noindex' in reply.getheader('X-Robots-Tag', '')) == staging, path
            csp = reply.getheader('Content-Security-Policy', '')
            allowed = "'self'" if staging else "'self' https://formspree.io"
            for directive in ('form-action', 'connect-src'):
                if directive == 'connect-src':
                    allowed += ' https://api.weather.gc.ca https://geo.weather.gc.ca'
                assert directive + ' ' + allowed in [d.strip() for d in csp.split(';')], (path, csp)
            if location:
                origin = f'http://127.0.0.1:{conn.port}' if staging else seo.BASE
                expected = origin + location if location.startswith('/') else location
                assert reply.getheader('Location') == expected, (path, reply.getheader('Location'), expected)
            if content is not None:
                assert body == content.encode(), (path, body[:100])
            if status == 404:
                assert b'Page introuvable' in body, path

        check('/', content='/')
        check('/fr', content='/fr')
        check('/fr/montreal/deneigement', content='/fr/montreal/deneigement')
        check('/fr/montreal/deneigement/', 308, '/fr/montreal/deneigement')
        check('/fr/montreal/deneigement/index.html', 308, '/fr/montreal/deneigement')
        check('/fr/montreal/deneigement.html', 308, '/fr/montreal/deneigement')
        check('/index.html', 308, '/')
        check('/index', 308, '/')
        check('/quote?lang=fr', 308, '/fr/soumission')
        check('/quote?lang=fr&product=salt', 308, '/fr/soumission?lang=fr&product=salt')
        check('/fr/?city=St%20John%27s', 308, '/fr?city=St%20John%27s')
        images = [p for p in seo._SIZES if p.startswith('/images/')]
        for image in images:
            check(image, content=image[1:])
            check('/_next/image?url=' + quote(image, safe='') + '&w=640&q=75', 301, image)
        for path in ['/404.html', '/404', '/missing', '/fr/missing/', '/api/unknown', '/assets/',
                     '/_next/static/x.js', '/_next/image?url=/images/hero/missing.webp&w=10']:
            check(path, 404)
        check('/.user.ini', 403)
        check('/.htaccess', 403)
        for endpoint in ['/submit.php', '/api/quote', '/api/notify', '/api/contact']:
            check(endpoint, 404)
            check(endpoint, 404, method='POST')
        for path in seo.PAGES:
            check(path, content=path)
            if path != '/':
                check(path + '/', 308, path)
        for source, dest in seo.REDIRECTS.items():
            check(source + '?src=test', 301, dest + '?src=test')
        check('/supplies/rock-salt1', 301, '/supplies/rock-salt')
        check('/fr/equipement/location/bobcat3', 301, '/fr/equipement/location/bobcat')
        check('/equipment/rentals/bobcat10/', 301, '/equipment/rentals/bobcat')
        check('/supplies/rock-salt99', 404)
        check('/_next/static/media/797e433ab948586e-s.p.09zddjkbdep5a.woff2', 301, '/assets/mono.woff2')
        for source, dest in seo.MEDIA_ALIASES.items():
            check(source, 301, dest)
            check(dest, content=dest[1:])
        staging = False
        rules.write_text(seo.htaccess())
        for endpoint in ['/submit.php', '/submit.php/test', '/SUBMIT.PHP', '/api/other']:
            check(endpoint, 404)
            check(endpoint, 404, method='POST')
        for endpoint in ['/api/quote', '/api/notify', '/api/contact']:
            check(endpoint, 404)
            check(endpoint + '?test=offline', 307, seo.FORMSPREE, method='POST')
        for host in ['snow.ca', 'www.snow.ca']:
            check('/fr?src=test', 301, '/fr?src=test', host=host)
            check('/fr/', 308, '/fr', host=host)
            check('/quote?lang=fr', 308, '/fr/soumission', host=host)
            for name in ['acme-challenge/check', 'pki-validation/check.txt', 'status.json']:
                key = '.well-known/' + name
                check('/' + key, content=key, host=host)
    print(f'Apache passed {len(seo.PAGES)} pages, {len(seo.REDIRECTS)} aliases, {len(images)} images, errors, form routing, host redirects and DCV')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apache', action='store_true', help='Run Apple Apache 2.4 on loopback')
    parser.add_argument('--public', type=Path, help='Check metadata in a completed build')
    options = parser.parse_args()
    check_pages(options.public)
    with TemporaryDirectory() as directory:
        root = Path(directory).resolve() / 'public'
        fixture(root)
        check_release(root)
        if options.apache:
            check_apache(root)
