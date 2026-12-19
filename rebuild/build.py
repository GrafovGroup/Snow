"""Compile Snow.ca on a workstation. WHC serves static files with Apache-compatible rewrites."""
import argparse
import json
import shutil
import sys
from pathlib import Path
from functools import lru_cache
import seo
import templates
import planning
import weather

HERE = Path(__file__).resolve().parent
OUT = HERE/'out'/'public'
ROOT = HERE.parent
BRAND = HERE/'ice-crystal'/'01-polar'


@lru_cache(maxsize=None)
def load(name):
    return json.loads((ROOT/'archive/content'/name).read_bytes())


def assets():
    OUT.mkdir(parents=True, exist_ok=True)
    weather.build(OUT)
    metrics = (HERE/'server/metrics.php').read_text(encoding='utf-8')
    (OUT/'metrics.php').write_text(metrics.replace('__TOPICS__', ','.join(seo.TOPICS)), encoding='utf-8')
    dst = OUT/'assets'
    dst.mkdir(parents=True, exist_ok=True)
    for asset in (HERE/'assets').iterdir():
        if not asset.is_file() or asset.name.startswith('.'):
            continue
        folder = OUT if asset.name in ('apple-touch-icon.png', 'favicon.ico') else dst
        shutil.copyfile(asset, folder/asset.name)
    for src, dest in [('logo-standard', 'logo'), ('logo-reverse', 'reverse'), ('mark-standard', 'mark')]:
        shutil.copyfile(BRAND/(src+'.svg'), dst/(dest+'.svg'))
    shutil.copyfile(dst/'mark.svg', OUT/'icon.svg')
    shutil.copyfile(dst/'polar.webp', OUT/'og-default.webp')
    for src, dest in seo.MEDIA_ALIASES.items():
        shutil.copyfile(ROOT / 'site' / src[1:], OUT / dest[1:])
    if not (OUT/'images').exists():
        shutil.copytree(ROOT/'site/images', OUT/'images')


def build(args):
    index = load('page-index.json')
    assert set(index) == set(seo.PAGES) - set(seo.NEW_PAGES)
    if not (args.assets or args.sample) and OUT.exists():
        if OUT.is_symlink() or OUT.resolve() != OUT:
            sys.exit("Unexpected output path")
        shutil.rmtree(OUT)
    assets()
    if args.assets:
        return
    requested = args.sample or seo.PAGES
    for path in requested:
        if path in seo.NEW_PAGES:
            page = {'path': path, 'language': 'fr' if seo._fr(path) else 'en'}
        else:
            ref = index[path]
            page = dict(load(ref['file'])[ref['index']])
        assert page['path'] == path
        if path in templates.CUSTOM:
            body = templates.CUSTOM[path](page)
        else:
            import pages
            body = pages.render(page)
        if '<notify-form></notify-form>' in body:
            body = body.replace('<notify-form></notify-form>',templates.notify(page))
        doc = templates.shell(page, planning.fill(page, body))
        dest = OUT/path.lstrip('/')/'index.html'
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(doc, encoding='utf-8')
    print(len(requested), 'pages written to', OUT)
    if not args.sample:
        seo.finalize(OUT)
        if not args.no_package:
            for file in seo.package(OUT):
                print(file.name, file.stat().st_size, 'bytes')


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--assets', action='store_true', help='Refresh assets in a local build')
    cli.add_argument('--sample', nargs='+', help='Rebuild selected paths only for local inspection')
    cli.add_argument('--no-package', action='store_true', help='Skip the deployment ZIPs')
    build(cli.parse_args())
