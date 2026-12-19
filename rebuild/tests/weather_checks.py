"""Check an isolated weather build and seeded PHP cache without external calls."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
import hashlib

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
import weather


def test(directory, php):
    public = directory / 'public'
    weather.build(public)
    stations = json.loads((public/'weather-stations.json').read_text())
    assert len(stations) == 80
    assert len({v['id'] for v in stations.values()}) == 73
    maps = ET.parse(HERE/'assets/weather-map.svg')
    assert {g.attrib['id'] for g in maps.findall('{*}g')} == set(stations)
    for slug, station in stations.items():
        for topic in weather.TOPICS:
            body = weather.render(slug,topic)
            assert 'aria-current="page"' in body and 'data-wx-official' in body and 'WeatherCAN' in body
            assert weather.POINTS[slug] in body
    for fr in (False,True):
        for compact in (False,True):
            body = weather.render(fr=fr, compact=compact)
            assert body.count('<option ') == 80 and 'data-wx-postal' in body
    subprocess.run(['node', str(HERE/'tests/weather.cjs'),str(public/'assets/weather-data.js')],check=True)
    if not php:
        print('PHP not available, cache test skipped.')
        return
    cache = directory/('snow-weather-'+hashlib.sha256(str(public).encode()).hexdigest()[:16])
    cache.mkdir(mode=0o700)
    payload = {'properties':{'identifier':'on-143','lastUpdated':'2026-12-19T17:00:00Z','forecastGroup':{}}}
    (cache/'on-143.json').write_text(json.dumps(payload))
    command = [php,'-d','sys_temp_dir='+str(directory),'-d','allow_url_fopen=0','-d','disable_functions=curl_init','-r']
    def request(city,method='GET'):
        return json.loads(subprocess.check_output(command+[
            '$_GET["city"]=$argv[1];$_SERVER["REQUEST_METHOD"]=$argv[2];require "weather.php";',city,method],cwd=public))
    assert request('toronto') == request('toronto','HEAD') == payload
    for path in ('unknown','M5V 2T6','../toronto','', 'on-143'):
        assert request(path)=={'error':'unavailable'}
    assert request('toronto','POST')=={'error':'unavailable'}
    os.utime(cache/'on-143.json',(0,0))
    assert request('toronto')=={'error':'unavailable'}
    print('80 cities, 400 topic views, bilingual selectors, map IDs, PHP cache, expiry and invalid input passed.')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--php',default=os.getenv('PHP',shutil.which('php')))
    with TemporaryDirectory() as tmp:
        test(Path(tmp).resolve(),cli.parse_args().php)
