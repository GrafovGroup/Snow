"""Compare the WHC virtual host or public Snow.ca with the current local release."""
import argparse
from http.client import HTTPSConnection, HTTPConnection
from pathlib import Path
from urllib.parse import urlsplit
from concurrent.futures import ThreadPoolExecutor
import socket
import time
import ssl
import sys

root = Path(__file__).resolve().parents[1]/'out/public'
cli = argparse.ArgumentParser()
cli.add_argument('--staging', metavar='IP', help='Check the HTTP virtual host at WHC, before the switch')
cli.add_argument('--origin', metavar='IP', help='Check production HTTPS against this IP, with full validation')
cli.add_argument('--all', action='store_true',help='Fetch all remaining page paths at low concurrency')
args = cli.parse_args()
ctx = ssl.create_default_context()

def check(path,code=200,to=None,host='snow.ca',plain=False):
    c = HTTPConnection(host,timeout=15) if args.staging or plain else HTTPSConnection(host,context=ctx,timeout=15)
    if args.staging or args.origin:
        c._create_connection = lambda addr,timeout,*a: socket.create_connection((args.staging or args.origin,addr[1]),timeout)
    try:
        c.request('GET',path,headers={'User-Agent':'Snow.ca release check','Accept-Encoding':'identity'})
        r = c.getresponse()
        data = r.read()
        assert r.status==code,(path,code,r.status,r.getheader('Location'),len(data))
        if to is not None:
            loc = r.getheader('Location')
            if args.staging and loc.startswith('http://snow.ca/'):
                loc = loc[len('http://snow.ca'):]
            assert loc==to,(path,to,loc)
        if code in (200,404):
            file = root/('404.html' if code==404 else urlsplit(path).path.lstrip('/'))
            if file.is_dir(): file = file/'index.html'
            assert data==file.read_bytes(),(path,'differs from release',len(data),file.stat().st_size)
            if file.suffix=='.html':
                assert bool('noindex' in (r.getheader('X-Robots-Tag') or '')) == bool(args.staging),(path,'indexing')
                csp = r.getheader('Content-Security-Policy') or ''
                assert 'frame-ancestors' in csp,(path,'CSP')
                for directive in ('form-action','connect-src'):
                    sources = "'self'" if args.staging else "'self' https://formspree.io"
                    if directive == 'connect-src':
                        sources += ' https://api.weather.gc.ca https://geo.weather.gc.ca'
                    assert directive+' '+sources in [d.strip() for d in csp.split(';')],(path,directive,csp)
    finally:
        c.close()


if __name__=='__main__':
    paths=['/','/fr','/services','/cities','/fr/villes','/cities/toronto','/montreal/snow-removal','/fr/montreal/deneigement',
           '/fr/equipement/location/bobcat','/tenders/on','/toronto/snow-forecast','/supplies','/insurance','/equipment/rentals',
           '/resources/guides/roof-snow-load','/crew','/marketplace','/fr/cabinet','/contact','/fr/contact','/quote?product=Plow',
           '/fr/soumission','/tools','/fr/outils','/assets/tools.js','/assets/tools.css','/assets/editorial.css',
           '/assets/weather-data.js','/assets/weather.js','/assets/weather.css','/assets/weather-map.svg','/assets/polar-640.webp','/assets/polar-1024.webp',
           '/weather-stations.json','/resources/guides/best-snow-blower','/resources/guides/best-snow-blower-2026','/privacy','/terms','/robots.txt','/llms.txt','/fr/llms.txt','/sitemap.xml','/assets/logo.svg',
           '/assets/mark.svg','/assets/reverse.svg','/assets/site.css','/assets/site.js','/assets/interior.js','/assets/interior.css',
           '/assets/geist.woff2','/assets/polar.webp','/favicon.ico','/apple-touch-icon.png','/manifest.webmanifest',
           '/images/hero/service-commercial.webp']
    for p in paths:
        check(p)
    check('/not-a-snow-page',404)
    for endpoint in ('/submit.php','/api/notify','/api/quote','/api/contact'):
        check(endpoint,404)
    base = '' if args.staging else 'https://snow.ca'
    check('/services/',308,base+'/services')
    check('/quote?lang=fr',308,base+'/fr/soumission')
    check('/fr/equipement/location/location-bobcat',301,base+'/fr/equipement/location/bobcat')
    if args.staging:
        check('/',host='www.snow.ca')
    else:
        for variant in [False,True]:
            check('/services?from=www',301,base+'/services?from=www',host='www.snow.ca',plain=variant)
        check('/',301,base+'/',plain=True)
    print(len(paths),'release files verified. Redirects, Formspree policy, retired endpoints and 404 passed.')
    if args.all:
        items=['/'+f.parent.relative_to(root).as_posix() for f in root.rglob('index.html') if f.parent!=root]
        def verify(path):
            time.sleep(.055 if args.staging else .12)
            check(path)
        with ThreadPoolExecutor(max_workers=3) as pool:
            for i,_ in enumerate(pool.map(verify,items),1):
                if i%500==0: print(i,flush=True)
        print(len(items)+1,'public pages verified')
