#!/usr/bin/env python3
"""openalex_search: reproducible literature search in OpenAlex.

Usage:
  python3 tool/openalex_search.py -o litreview/openalex_records.csv

Runs the search string below against titles and abstracts (2018-2026),
downloads every record with its abstract, and writes one CSV row per work.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import subprocess
import time
import urllib.parse

QUERY = ('("cross-platform" OR "cross platform" OR Flutter OR "React Native" '
         'OR "Kotlin Multiplatform" OR Xamarin) AND (Android OR mobile) AND '
         '(empirical OR "large-scale" OR "app store" OR "Google Play" OR APK OR "in the wild")')
YEARS = "2018-2026"


def get(url: str) -> dict:
    for attempt in range(5):
        out = subprocess.run(["curl", "-s", "-m", "60", url], capture_output=True).stdout
        try:
            d = json.loads(out)
        except json.JSONDecodeError:
            d = {}
        if "results" in d:
            return d
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"OpenAlex error: {str(d)[:300]}")


def abstract(inv: dict | None) -> str:
    if not inv:
        return ""
    pos = sorted((p, w) for w, ps in inv.items() for p in ps)
    return " ".join(w for _, w in pos)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--output", required=True)
    args = ap.parse_args()
    flt = f"title_and_abstract.search:{QUERY},publication_year:{YEARS}"
    rows, page = [], 1
    while True:
        # page numbers, not cursors: cursor paging needs an API key
        url = ("https://api.openalex.org/works?" + urllib.parse.urlencode(
            {"filter": flt, "per-page": 200, "page": page, "sort": "publication_year:desc"}))
        d = get(url)
        for w in d["results"]:
            src = ((w.get("primary_location") or {}).get("source") or {})
            rows.append({
                "openalex_id": w["id"].rsplit("/", 1)[-1], "doi": (w.get("doi") or "").replace("https://doi.org/", ""),
                "year": w.get("publication_year"), "type": w.get("type"),
                "title": " ".join((w.get("title") or "").split()),
                "venue": src.get("display_name") or "",
                "authors": "; ".join(a["author"]["display_name"] for a in w.get("authorships", [])),
                "cited_by": w.get("cited_by_count"), "language": w.get("language"),
                "abstract": abstract(w.get("abstract_inverted_index")),
            })
        page += 1
        if len(rows) >= d["meta"]["count"] or not d["results"]:
            break
    with open(args.output, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} records, query run {dt.date.today()}: {QUERY} [{YEARS}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
