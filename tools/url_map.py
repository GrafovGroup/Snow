#!/usr/bin/env python3
"""Build the Snow.ca URL handoff from archived responses and the page audit."""
import csv
import json
import xml.etree.ElementTree as ET
from collections import Counter
from urllib.parse import parse_qs, urljoin, urlsplit

from audit import DOCS, ROOT, SITE

META = ["canonical", "en_ca", "fr_ca", "x_default", "robots", "in_sitemap", "section"]
FIELDS = ["url", "kind", "http_status", "next_status", "redirect_to", *META, "selection", "archive_path"]


def make_rows():
    sitemap = {loc.text.rstrip("/") for loc in ET.parse(SITE / "sitemap.xml").iterfind(".//{*}loc")}
    with (DOCS / "pages.csv").open(encoding="utf-8", newline="") as f:
        inventory = {r["path"]: r for r in csv.DictReader(f)}
    with (ROOT / "archive/responses.jsonl").open(encoding="utf-8") as f:
        for r in map(json.loads, f):
            url, dest, status = r["url"], r["path"], r["status"]
            parts = urlsplit(url)
            path, query = parts.path or "/", parse_qs(parts.query)
            row = dict.fromkeys(FIELDS, "")
            row.update(url=url, http_status=str(status), archive_path=dest,
                       in_sitemap=str(url.rstrip("/") in sitemap and (path == "/" or not path.endswith("/"))),
                       selection=next((query[k][0] for k in ("product", "property_type", "subject", "lang") if k in query), ""))
            if dest.startswith("site/") and dest.endswith("/index.html"):
                page = inventory[path]
                row.update({key: page[key] for key in META})
                if page["page_kind"] == "content":
                    row["kind"] = "canonical page" if page["canonical_ok"] == "True" else "alternate path"
                else:
                    row["kind"] = page["page_kind"]
                if page["next_redirect"]:
                    row["next_status"] = page["next_status"]
                    row["redirect_to"] = urljoin(url, page["next_redirect"])
            elif 300 <= status < 400:
                row.update(kind="HTTP redirect", redirect_to=urljoin(url, r["headers"]["location"]))
            elif status >= 400:
                row["kind"] = "missing at source" if status == 404 else "HTTP error"
            elif parts.hostname == "www.snow.ca":
                row["kind"] = "www sample"
                if path in inventory:
                    row.update({key: inventory[path][key] for key in META if key != "in_sitemap"})
            elif path in ("/robots.txt", "/llms.txt", "/sitemap.xml", "/manifest.webmanifest"):
                row["kind"] = "discovery file"
            elif dest.startswith("archive/queries/") and dest.endswith(".html"):
                # The language and metadata of each saved form match its base page.
                row.update(kind="quote option", **{key: inventory[path][key] for key in META if key != "in_sitemap"})
            else:
                continue  # Successful binary assets and client code are in the manifest.
            yield row


if __name__ == "__main__":
    rows = list(make_rows())
    with (DOCS / "url-map.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), "URLs", dict(Counter(r["kind"] for r in rows)))
