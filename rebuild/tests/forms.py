#!/usr/bin/env python3
"""Run with Python 3.9+ and PHP 8.1+ (set PHP to the CLI binary if needed).

All HTTP requests go to a temporary loopback-only server. The PHP process
uses a local mail stub. It never reads production configuration or sends mail.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from email import policy
from email.parser import BytesParser
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep
from urllib.parse import urlencode
import base64
import json
import os
import shutil
import socket
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
HANDLER = ROOT / 'rebuild/server/submit.php'
PHP = os.environ.get('PHP') or shutil.which('php')
QUOTE = json.loads((ROOT / 'archive/content/quote-form.json').read_text())
SIGNUPS = json.loads((ROOT / 'archive/content/notifications.json').read_text())
PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')
WEBP = (ROOT / 'site/images/hero/home-hero.webp').read_bytes()


def quote(lang='en'):
    opts = QUOTE[lang]
    return dict(kind='quote', locale=lang, website='', name='Maëlle Test', email='maelle@example.invalid',
                city='Montréal', address='124 rue Test', postal='h2x1y4', phone='+1 (514) 555-0112',
                property_type=opts['propertyOptions'][0], scope=opts['scopeOptions'][0],
                frequency=opts['freqOptions'][0], notes='Please quote.\nTwo sidewalks.',
                product='Snow blower', page=opts['path'])


def multipart(fields, files):
    marker = '----snowformstest'
    body = bytearray()
    for name, value in fields.items():
        body.extend(f'--{marker}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    for data in files:
        body.extend(f'--{marker}\r\nContent-Disposition: form-data; name="images[]"; filename="visitor.png"\r\n'.encode())
        body.extend(b'Content-Type: image/png\r\n\r\n' + data + b'\r\n')
    body.extend(f'--{marker}--\r\n'.encode())
    return body, 'multipart/form-data; boundary=' + marker


@contextmanager
def server(temp, *, config=None, mail_ok=True):
    home = Path(temp).resolve()
    public = home / 'public_html' / 'snow'
    public.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HANDLER, public / 'submit.php')
    (home / 'router.php').write_text(
        '<?php if (!str_starts_with($_SERVER["REQUEST_URI"], "/api/")) return false; '
        'require $_SERVER["DOCUMENT_ROOT"] . "/submit.php";')
    stub = home / 'stub'
    stub.write_text('#!/bin/sh\ncat >> "$HOME/mail.txt"\nexit ' + ('0' if mail_ok else '1') + '\n')
    stub.chmod(0o700)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    host = f'127.0.0.1:{port}'
    args = [PHP, '-n', '-d', f'sendmail_path={stub}', '-d', 'upload_max_filesize=6M',
            '-d', 'post_max_size=28M', '-d', 'max_file_uploads=10', '-d', 'display_errors=Off',
            '-S', host, '-t', str(public), str(home / 'router.php')]
    env = {'PATH': os.environ.get('PATH', ''), 'HOME': str(home), **(config or {})}
    with (home / 'server.log').open('ab') as log:
        proc = subprocess.Popen(args, cwd=home, env=env, stdout=log, stderr=log)

        def request(data=None, *, method='POST', path='/submit.php', files=None, as_json=False,
                    headers=None, body=None, mime='application/x-www-form-urlencoded'):
            if files is not None:
                body, mime = multipart(data, files)
            elif as_json:
                body, mime = json.dumps(data).encode(), 'application/json'
            elif body is None and data is not None:
                body = urlencode(data).encode()
            client = HTTPConnection('127.0.0.1', port, timeout=10)
            try:
                client.request(method, path, body, {'Content-Type': mime,
                               'Origin': f'http://{host}', **(headers or {})})
                response = client.getresponse()
                raw = response.read()
                if response.status == 404:
                    return 404, {}
                assert response.headers.get('Cache-Control') == 'no-store'
                assert response.headers.get_content_type() == 'application/json'
                return response.status, json.loads(raw)
            finally:
                client.close()

        try:
            for _ in range(100):
                if proc.poll() is not None:
                    raise RuntimeError((home / 'server.log').read_text())
                try:
                    request(method='GET')
                    break
                except OSError:
                    sleep(.025)
            else:
                raise RuntimeError('Local test server did not start')
            yield request
        finally:
            proc.terminate()
            proc.wait(timeout=4)


class FormTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory(prefix='snow-forms-')
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.private = self.home / '.snow-ca'
        self.mail = self.home / 'mail.txt'

    def records(self):
        return [json.loads(file.read_text()) for file in sorted(self.private.glob('*/request.json'))]

    def test_quotes_photos_and_legacy_path(self):
        with server(self.home) as post:
            data = quote('fr')
            data.pop('kind')
            data.update(image_count='5', attribution=json.dumps({'utm': {'utm_medium': 'Print', 'gclid': 'skip-me'}}))
            photos = [PNG, WEBP, PNG, PNG, PNG]
            self.assertEqual(post(data, files=photos, path='/api/quote'), (200, {'ok': True}))
            saved, = self.records()
            folder = self.private / saved['id']
            self.assertEqual(saved['locale'], 'fr')
            self.assertEqual(saved['postal'], 'H2X 1Y4')
            self.assertEqual(saved['attribution'], {'utm_medium': 'Print'})
            self.assertEqual((folder / 'mail-status.txt').read_text().strip(), 'capture-only')
            self.assertEqual(len(saved['images']), 5)
            for image, contents in zip(saved['images'], photos):
                self.assertEqual((folder / image['file']).read_bytes(), contents)
            self.assertEqual(saved['images'][1]['file'], 'photo-2.webp')
            self.assertFalse(self.mail.exists())
            for entry in [self.private, *self.private.rglob('*')]:
                self.assertEqual(entry.stat().st_mode & 0o777, 0o700 if entry.is_dir() else 0o600)
            self.assertEqual(post(path=f"/.snow-ca/{saved['id']}/request.json", method='GET')[0], 404)
            self.assertEqual(post(dict(quote(), attribution='{"utm_source":"Local"}'), files=[]), (200, {'ok': True}))
            self.assertEqual(len(self.records()), 2)
            self.assertIn({'utm_source': 'Local'}, [r['attribution'] for r in self.records()])

    def test_archived_select_values(self):
        for lang in ('en', 'fr'):
            with self.subTest(lang=lang), TemporaryDirectory(prefix='snow-options-') as home, server(home) as post:
                opts = QUOTE[lang]
                for i, choice in enumerate(opts['propertyOptions']):
                    data = dict(quote(lang), property_type=choice, scope=opts['scopeOptions'][i],
                                frequency=(opts['freqOptions'] + ['', ''])[i])
                    self.assertEqual(post(data), (200, {'ok': True}))

    def test_notifications(self):
        with server(self.home) as post:
            for i, control in enumerate(SIGNUPS['forms']):
                data = {key: control[key] for key in ('locale', 'feature', 'source')}
                data['email'] = f'test{i}@example.invalid'
                self.assertEqual(post(data, as_json=True, path='/api/notify'), (200, {'ok': True}))
            self.assertEqual(len(self.records()), len(SIGNUPS['forms']))
            self.assertTrue(all(row['kind'] == 'notify' for row in self.records()))
            self.assertEqual(post(dict(data, feature='unknown', kind='notify'))[0], 422)

    def test_local_mail_stub_and_failure_recovery(self):
        self.private.mkdir(mode=0o700)
        config = self.private / 'recipient.txt'
        config.write_text('operator@example.invalid\n')
        config.chmod(0o600)
        with server(self.home) as post:
            data = dict(kind='contact', locale='fr', name='Maëlle', email='contact@example.invalid',
                        message='Deux entrées à dégager.', recipient='ignored@example.invalid')
            self.assertEqual(post(data), (200, {'ok': True}))
            message = BytesParser(policy=policy.default).parsebytes(self.mail.read_bytes())
            self.assertEqual(str(message['To']), 'operator@example.invalid')
            self.assertEqual(str(message['Reply-To']), data['email'])
            self.assertIn(data['message'], message.get_content())
            self.assertNotIn(data['recipient'], message.get_content())
            initial = self.mail.read_bytes()
            self.assertEqual(post(data), (200, {'ok': True}))
            self.assertEqual(initial, self.mail.read_bytes())
            self.assertEqual(len(self.records()), 1)
        with server(self.home, mail_ok=False) as post:
            self.assertEqual(post(quote()), (200, {'ok': True}))
        with server(self.home, config={'SNOW_RECIPIENT': 'bad\naddress'}) as post:
            self.assertEqual(post(quote('fr')), (200, {'ok': True}))
        states = {(p.read_text().strip()) for p in self.private.glob('*/mail-status.txt')}
        self.assertEqual(states, {'queued', 'failed', 'configuration-error'})
        self.assertEqual(len(self.records()), 3)

    def test_input_errors_and_origin(self):
        with server(self.home) as post:
            self.assertEqual(post(method='GET')[0], 405)
            for headers in [{'Origin': ''}, {'Origin': 'https://example.invalid'}, {'Sec-Fetch-Site': 'cross-site'}]:
                self.assertEqual(post(quote(), headers=headers)[0], 403)
            self.assertEqual(post(body=b'x', mime='text/plain')[0], 415)
            self.assertEqual(post(body=b'{', mime='application/json')[0], 400)
            self.assertEqual(post(body=b'X' * 66000, mime='application/json')[0], 413)
            self.assertEqual(post(dict(quote(), website='filled'))[0], 400)
            for key, value in {'email': 'invalid', 'phone': '23', 'notes': 'short', 'postal': '00000',
                               'city': '', 'name': ['bad'], 'page': 'https://example.invalid/',
                               'frequency': 'unknown', 'scope': 'unknown', 'property_type': 'unknown',
                               'address': '', 'locale': 'xx'}.items():
                with self.subTest(field=key):
                    status, body = post(dict(quote('fr'), **{key: value}), as_json=True)
                    self.assertEqual(status, 422)
                    self.assertIn(key, body['fields'])
                    if key != 'locale':
                        self.assertIn('Veuillez', body['message'])
            self.assertEqual(post(dict(quote(), email='test@example.invalid\r\nBcc:foo@example.invalid'))[0], 422)
            self.assertEqual(post(dict(quote(), image_count='2'), files=[PNG])[0], 422)
            for files in [[b'not a photo'], [PNG[:-12]], [WEBP[:-8]], [PNG] * 6, [PNG + bytes(5 * 1048576)]]:
                self.assertEqual(post(quote(), files=files)[0], 422)
            self.assertEqual(self.records(), [])
            self.assertFalse(self.mail.exists())

    def test_retry_and_limits(self):
        with server(self.home) as post, ThreadPoolExecutor(max_workers=4) as pool:
            self.assertTrue(all(r == (200, {'ok': True}) for r in pool.map(post, [quote()] * 4)))
            self.assertEqual(len(self.records()), 1)
            for i in range(9):
                self.assertEqual(post(dict(quote(), name=f'Test {i}'))[0], 200)
            self.assertEqual(post(quote())[0], 200)
            self.assertEqual(post(dict(quote(), name='Another'))[0], 429)
            self.assertEqual(len(self.records()), 10)

    def test_storage_outside_webroot(self):
        for path in [self.home / 'public_html' / 'bad', self.home / 'public_html' / 'snow' / 'bad']:
            with server(self.home, config={'SNOW_PRIVATE_DIR': str(path)}) as post:
                status, response = post(quote())
                self.assertEqual(status, 503)
                self.assertFalse(path.exists())
                self.assertNotIn(str(path), str(response))
        directory = self.home / 'custom'
        with server(self.home, config={'SNOW_PRIVATE_DIR': str(directory)}) as post:
            self.assertEqual(post(quote())[0], 200)
            self.assertEqual(len(list(directory.glob('*/request.json'))), 1)
        self.assertFalse(self.private.exists())


if __name__ == '__main__':
    if not PHP:
        raise SystemExit('Set PHP to the location of the PHP 8.1+ CLI binary.')
    unittest.main(verbosity=2)
