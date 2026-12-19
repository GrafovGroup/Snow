"""Loopback-only static preview. Never serve executables, dotfiles, directory listings or leads."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, unquote
from pathlib import Path
from functools import partial
import sys
import seo

ROOT = Path(__file__).resolve().parent/'out'/'public'


class Preview(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Security-Policy', "form-action 'self'; connect-src 'self'")
        self.send_header('X-Robots-Tag','noindex, nofollow')
        super().end_headers()

    def send_head(self):
        url = urlsplit(self.path)
        name = unquote(url.path)
        if name in seo.REDIRECTS:
            self.send_response(301)
            self.send_header('Location',seo.REDIRECTS[name]+(('?'+url.query) if url.query else ''))
            self.end_headers()
            return
        path = ROOT/name.lstrip('/')
        if path.is_dir():
            path = path/'index.html'
        if not (ROOT in path.resolve().parents and path.is_file()) or any(x.startswith('.') for x in name.split('/')) or path.suffix == '.php':
            if (ROOT/'404.html').exists():
                self.send_response(404)
                self.send_header('Content-Type','text/html; charset=utf-8')
                self.end_headers()
                return (ROOT/'404.html').open('rb')
            return self.send_error(404)
        self.path = '/'+str(path.relative_to(ROOT))
        return super().send_head()

    def do_POST(self):
        self.send_error(405,'Preview only')

    def log_message(self, *args):
        pass


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv)>1 else 8798
    print('http://127.0.0.1:'+str(port), flush=True)
    ThreadingHTTPServer(('127.0.0.1',port),partial(Preview, directory=str(ROOT))).serve_forever()
