#!/usr/bin/env python3
"""Inventory local source graphics and the successful responsive widths they serve."""
import csv
import re
from collections import defaultdict
from urllib.parse import urlsplit

from preview import ROOT, RECORDS, VARIANTS, read_record


def dimensions(data, fmt):
    if fmt == 'svg':
        view = re.search(rb'viewBox="[^"]+"', data)
        if view:
            return tuple(map(int, view[0].split(b'"')[1].split()[-2:]))
        return tuple(int(re.search(key + rb'="(\d+)"', data)[1]) for key in (b'width', b'height'))
    if fmt == 'ico' and data[:4] == b'\0\0\1\0':
        count = int.from_bytes(data[4:6], 'little')
        return max((data[i] or 256, data[i+1] or 256) for i in range(6, 6+count*16, 16))
    if fmt == 'webp' and data[12:16] == b'VP8 ':
        return tuple(int.from_bytes(data[i:i+2], 'little') & 0x3fff for i in (26, 28))
    if fmt == 'png':
        return tuple(int.from_bytes(data[i:i+4], 'big') for i in (16, 20))
    if fmt == 'jpeg' and data.startswith(b'\xff\xd8'):
        i = 2
        while i + 9 <= len(data):
            if data[i+1] in (0xc0, 0xc1, 0xc2):
                return tuple(int.from_bytes(data[i+j:i+j+2], 'big') for j in (7, 5))
            i += 2 + int.from_bytes(data[i+2:i+4], 'big')
    raise ValueError('Unsupported file header for ' + fmt)


def image_rows():
    widths = defaultdict(set)
    for src, width, _ in VARIANTS:
        widths[src].add(int(width))
    for row in RECORDS:
        mime = row['headers'].get('content-type', '').split(';')[0]
        if row['path'].startswith('site/') and mime.startswith('image/'):
            path = urlsplit(row['url']).path
            fmt = mime.split('/')[1].split('+')[0]
            data = read_record(row)
            if path == '/favicon.ico':
                fmt = 'png' if data.startswith(b'\x89PNG') else 'ico'
            width, height = dimensions(data, fmt)
            yield dict(path=path, url=row['url'], width=width, height=height, bytes=row['bytes'],
                       sha256=row['sha256'], format=fmt, variant_count=len(widths[path]),
                       requested_widths=' '.join(map(str, sorted(widths[path]))), archive_path=row['path'])


if __name__ == '__main__':
    rows = list(image_rows())
    with (ROOT / 'docs/images.csv').open('w', newline='', encoding='utf-8') as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), 'originals and', sum(r['variant_count'] for r in rows), 'responsive images')
