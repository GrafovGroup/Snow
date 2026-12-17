#!/usr/bin/env python3
"""Browse the archived Snow.ca site on IPv4 loopback."""
import argparse
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlsplit
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / 'site'
ARCHIVE = ROOT / 'archive'
ORIGIN = 'https://snow.ca'
# Keep local navigation, embedded scripts and captured assets available.
CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; "
       "object-src 'none'; frame-src 'none'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'")
FLIGHT = re.compile(rb'self\.__next_f\.push\((\[1,.*?\])\)</script>')


def browser_copy(body, path):
    """Disable analytics and live map tiles only for browser requests."""
    if path.endswith('.css'):
        # Restore the intended contrast where the general anchor/button
        # styles override the homepage quote controls in the original CSS.
        return (body.replace(b'.hq__cta{min-height:44px;', b'.snow .hq__cta{min-height:44px;')
                    .replace(b'.svcpick__opt{letter-spacing:', b'.snow .svcpick__opt{letter-spacing:'))
    if path.endswith('.js'):
        body = body.replace(b'if(!f()||p())return;if(w?.once)',
                            b'return;if(w?.once)')
        body = body.replace(b'if(!p.current)return;let r=!1;return(async()=>{let a=(await e.A(71400))',
                            b'if(p.current){v(!0);p.current.textContent=u?"Radar indisponible hors ligne":"Radar unavailable offline";'
                            b'p.current.style.cssText+=";display:grid;place-items:center;color:#b7c6d4;font-size:13px"}'
                            b'return;let r=!1;return(async()=>{let a=(await e.A(71400))')
    return (body.replace(b'https://app.wtf.ca', b'/_offline/stub.js#')
                .replace('Storm radar — live'.encode(), 'Storm radar'.encode())
                .replace('Radar — en direct'.encode(), 'Radar météo'.encode())
                .replace('LIVE · Storm tracker'.encode(), 'Archive · Storm tracker'.encode())
                .replace('EN DIRECT · Suivi des tempêtes'.encode(), 'Archive · Suivi des tempêtes'.encode()))


def image_key(query):
    args = parse_qs(query, max_num_fields=8)
    return tuple(args.get(name, [''])[0] for name in ('url', 'w', 'q'))


def document_group(path):
    """Different locales require a new HTML document, including its lang attribute."""
    return 'fr' if path == '/fr' or path.startswith('/fr/') else 'en'


with (ARCHIVE / 'responses.jsonl').open(encoding='utf-8') as manifest:
    RECORDS = [json.loads(line) for line in manifest]
ROUTES = {r['url'][len(ORIGIN):]: r for r in RECORDS if r['url'].startswith(ORIGIN + '/')}
VARIANTS = {image_key(urlsplit(k).query): r for k, r in ROUTES.items()
            if k.startswith('/_next/image?') and r['status'] == 200}
MISSING = {}
for route, record in ROUTES.items():
    if record['status'] == 404 and record['headers'].get('content-type', '').startswith('text/html'):
        MISSING.setdefault(document_group(route), record)


def component_payload(body):
    """Recover the Next.js App Router stream embedded in a captured page."""
    return ''.join(json.loads(chunk)[1] for chunk in FLIGHT.findall(body)).encode('utf-8')


def read_record(row):
    """Read paths from the manifest only. Never use a request URL as a filename."""
    name, _, member = row['path'].partition('!')
    path = (ROOT / name).resolve()
    if SITE not in path.parents and ARCHIVE not in path.parents:
        raise ValueError('Invalid archive path')
    if member:
        with ZipFile(path) as z:
            return z.read(member)
    return path.read_bytes()


def resolve(path, query):
    if path == '/_next/image':
        # Retain observed errors as well as successful optimizer responses.
        if path + '?' + query in ROUTES:
            return ROUTES[path + '?' + query]
        key = image_key(query)
        if key in VARIANTS:
            return VARIANTS[key]
        # At an unrecorded width, return the original local image if available.
        src, width, quality = key
        if src.startswith('/images/') and width.isdigit() and quality == '75':
            return ROUTES.get(src)
        return None
    # Ignore Next.js cache keys on prefetch and navigation requests.
    query = '&'.join(arg for arg in query.split('&') if not arg.startswith('_rsc='))
    return ROUTES.get(path + '?' + query) or ROUTES.get(path)


class Replay(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Do not log query parameters or form submissions.

    def respond(self, status, body=b'', mime='text/plain', location=None):
        self.send_response(status)
        self.send_header('Content-Type', mime)
        if status != 204:
            self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Robots-Tag', 'noindex, nofollow')
        self.send_header('Content-Security-Policy', CSP)
        self.send_header('Permissions-Policy', 'microphone=(), camera=(), geolocation=()')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-DNS-Prefetch-Control', 'off')
        self.send_header('Vary', 'RSC, Next-Url, Accept, Sec-Fetch-Dest')
        if location:
            self.send_header('Location', location)
        self.end_headers()
        if self.command != 'HEAD' and body:
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def offline(self):
        self.close_connection = True
        self.respond(503, b'{"error":"Offline archive. No data was sent."}', 'application/json')

    do_POST = do_PUT = do_DELETE = do_PATCH = offline

    def do_GET(self):
        try:
            req = urlsplit(self.path)
            path = req.path
            if req.scheme or req.netloc or not path.startswith('/') or '\\' in path:
                return self.respond(400)
            if path == '/api/v1/storms':
                # Keep the weather data embedded in the snapshot.
                return self.respond(204)
            if path.startswith('/api/'):
                return self.offline()
            if path.startswith(('/merch', '/fr/boutique', '/cabinet/', '/fr/cabinet/',
                                '/marketplace/', '/fr/marche/')):
                message = ("Cette page est exclue de la copie hors ligne." if document_group(path) == 'fr'
                           else "This page is excluded from the offline copy.")
                return self.respond(503, message.encode(), 'text/plain; charset=utf-8')
            if path == '/_offline/stub.js':
                return self.respond(200, b'', 'text/javascript')
            if path == '/_offline/urls':
                lookup = ROOT / 'docs' / 'lookup.html'
                if not lookup.is_file():
                    return self.respond(404)
                return self.respond(200, lookup.read_bytes(), 'text/html; charset=utf-8')
            row = resolve(path, req.query)
        except ValueError:
            return self.respond(400)
        if not row:
            if path.endswith('/') and ROUTES.get(path.rstrip('/'), {}).get('status') == 200:
                dest = path.rstrip('/') + ('?' + req.query if req.query else '')
                return self.respond(308, dest.encode(), location=dest)
            row = MISSING.get(document_group(path)) or MISSING.get('en')
            if not row or path.startswith('/_next/'):
                return self.respond(404)

        body = read_record(row)
        mime = row['headers'].get('content-type', 'application/octet-stream')
        if row['status'] in (301, 302, 303, 307, 308):
            dest = urlsplit(urljoin(row['url'], row['headers']['location']))
            if (dest.netloc not in ('snow.ca', 'www.snow.ca')
                    or dest.path.startswith('//') or '\\' in dest.path):
                return self.offline()
            # Keep quote selections when following a language or slash redirect.
            if req.query and not dest.query:
                dest = dest._replace(query=req.query)
            location = dest._replace(scheme='', netloc='').geturl() or '/'
            return self.respond(row['status'], body, mime, location)

        if mime.startswith('text/html'):
            # The embedded stream omits <html lang>. Let the router perform
            # a full document load when switching between English and French.
            previous = self.headers.get('Next-Url', path).partition('?')[0]
            if (row['status'] == 200 and self.headers.get('RSC') == '1'
                    and document_group(previous) == document_group(path)):
                payload = component_payload(body)
                if payload:
                    body, mime = payload, 'text/x-component; charset=utf-8'
        browser = 'Sec-Fetch-Dest' in self.headers or 'text/html' in self.headers.get('Accept', '')
        if browser and (mime.startswith(('text/html', 'text/x-component')) or path.endswith(('.js', '.css'))):
            body = browser_copy(body, path)
        self.respond(row['status'], body, mime)

    do_HEAD = do_GET


class Server(ThreadingHTTPServer):
    request_queue_size = 64


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8787)
    args = parser.parse_args()
    with Server(('127.0.0.1', args.port), Replay) as server:
        print(f'Browse http://127.0.0.1:{server.server_port}/ with live services disabled.', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
