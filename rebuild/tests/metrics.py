"""Test counters in isolation. Requires a PHP CLI with the built-in web server."""
import argparse
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import socket
import subprocess
import time


def test(root, php):
    public = root/'public'
    public.mkdir()
    (public/'index.html').touch()
    code = (Path(__file__).resolve().parents[1]/'out/public/metrics.php').read_bytes()
    assert b'__TOPICS__' not in code
    (public/'metrics.php').write_bytes(code)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    def post(expected, override=None, origin='https://snow.ca', **headers):
        row = dict(event='quote-success', path='/', lang='fr', device='mobile', topic='rock-salt')
        row.update(override or {})
        conn = HTTPConnection('127.0.0.1',port,timeout=2)
        conn.request('POST','/metrics.php',json.dumps(row),
                     dict({'Origin':origin,'Host':'snow.ca','Content-Type':'application/json'}, **headers))
        result = conn.getresponse()
        assert result.status == expected, (result.status, expected)
        assert not result.read()
        conn.close()
    server = subprocess.Popen([php,'-n','-S',f'127.0.0.1:{port}','-t',str(public)],
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                post(403, origin='https://example.org')
                break
            except ConnectionRefusedError:
                time.sleep(0.03)
        else:
            raise RuntimeError('PHP server unavailable')
        for bad in [{'path':'/quote?email=example'}, {'event':'hello'}, {'email':'redacted'},
                    {'device':'other'}, {'path':'/../'}, {'topic':'other@example.org'}]:
            post(400, bad)
        post(204, DNT='1')
        post(204, **{'Sec-GPC':'1'})
        assert not (root/'snow-counts').exists()
        for _ in range(3):
            post(204)
        post(204, {'event':'phone','topic':''})
        files = list((root/'snow-counts').glob('*.json'))
        assert len(files) == 1
        assert json.loads(files[0].read_text()) == {'/|fr|mobile|rock-salt|quote-success':3, '/|fr|mobile||phone':1}
        print('Aggregate totals, origin checks, field rejection, Do Not Track and Global Privacy Control passed.')
    finally:
        server.terminate()
        server.wait(timeout=5)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--php',default='php')
    with TemporaryDirectory() as tmp:
        test(Path(tmp).resolve(),cli.parse_args().php)
