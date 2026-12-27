#!/usr/bin/env python3
"""uz_top: top N Uzbek-made apps per Google Play category, by installs.

Usage:
  python3 uz_top.py data/raw/play_cache.jsonl data/raw/play_cache_search.jsonl \\
      -n 10 -o data/uz_top10.csv [--md results/uz_top10.md]

Reads the details cache written by uz_play_list.py, keeps apps whose
developer is in Uzbekistan, and ranks them inside each category by the
exact install count (realInstalls) that Google Play reports.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from uz_play_list import uz_evidence  # noqa: E402


def human(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.0f}K"
    return str(n)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("details")
    ap.add_argument("-n", type=int, default=10)
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--md")
    ap.add_argument("--min-installs", type=int, default=1000)
    args = ap.parse_args()

    apps = {}
    with open(args.details) as f:
        for line in f:
            d = json.loads(line)
            if d.get("title") and not d.get("error"):
                apps[d["appId"]] = d

    by_genre: dict[str, list] = collections.defaultdict(list)
    for d in apps.values():
        ev = uz_evidence(d)
        installs = d.get("realInstalls") or d.get("minInstalls") or 0
        if ev and installs >= args.min_installs:
            by_genre[d.get("genreId") or "UNKNOWN"].append((installs, d, ev))

    rows = []
    for genre_id, items in by_genre.items():
        items.sort(key=lambda t: -t[0])
        for rank, (installs, d, ev) in enumerate(items[: args.n], 1):
            rows.append({"genre_id": genre_id, "genre": d.get("genre"), "rank": rank,
                         "app_id": d["appId"], "title": d.get("title"),
                         "developer": d.get("developer"), "installs": installs,
                         "score": round(d["score"], 2) if d.get("score") else "",
                         "evidence": ev})
    # categories with the most installs first
    order = {g: -sum(i for i, _, _ in v[: args.n]) for g, v in by_genre.items()}
    rows.sort(key=lambda r: (order[r["genre_id"]], r["rank"]))

    with open(args.output, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["app_id"])
        w.writeheader()
        w.writerows(rows)

    total_uz = sum(len(v) for v in by_genre.values())
    md = [f"Uzbek-made apps with at least {args.min_installs} installs: **{total_uz}** "
          f"in {len(by_genre)} categories (from {len(apps)} app pages read).", ""]
    cur = None
    for r in rows:
        if r["genre_id"] != cur:
            cur = r["genre_id"]
            md += ["", f"### {r['genre']} ({cur})", "",
                   "| # | App | Developer | Installs |", "|---:|---|---|---:|"]
        md.append(f"| {r['rank']} | {r['title'][:40]} (`{r['app_id']}`) | "
                  f"{(r['developer'] or '')[:30]} | {human(r['installs'])} |")
    text = "\n".join(md) + "\n"
    if args.md:
        with open(args.md, "w") as f:
            f.write("# Top Uzbek-made apps per category\n\n" + text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
