#!/usr/bin/env python3
"""global_play_list: a global comparison sample of top Google Play apps.

Usage:
  .venv/bin/python tool/global_play_list.py -o data/global_top10.csv \\
      --md results/global_top10.md [-n 10] [--delay 1.5]

For each category used in the Uzbek study, candidates come from
  1. the Google Play category page (country=us, English), and
  2. two English search queries per category,
and the top N per category are kept by the exact install count
(realInstalls) that Google Play reports, the same ranking rule as
uz_top.py. Uzbek-made apps (uz_evidence) are left out, so the two samples
do not overlap. Everything is cached, so an interrupted run resumes.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import os
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(__file__))
from uz_play_list import APP_LINK, NotFoundError, fetch_polite, play_app, uz_evidence  # noqa: E402
from uz_top import human  # noqa: E402

# Same 35 categories as the Uzbek top-10 list; two English queries each.
QUERIES = {
    "ART_AND_DESIGN": ["drawing", "photo editor art"],
    "AUTO_AND_VEHICLES": ["car", "used cars"],
    "BEAUTY": ["beauty", "makeup"],
    "BOOKS_AND_REFERENCE": ["books", "dictionary"],
    "BUSINESS": ["business", "work"],
    "COMMUNICATION": ["messenger", "browser"],
    "EDUCATION": ["learn", "language learning"],
    "ENTERTAINMENT": ["movies", "streaming"],
    "EVENTS": ["events", "tickets"],
    "FINANCE": ["bank", "payments"],
    "FOOD_AND_DRINK": ["food delivery", "recipes"],
    "GAME_ADVENTURE": ["adventure game", "rpg"],
    "GAME_BOARD": ["board game", "chess"],
    "GAME_EDUCATIONAL": ["kids game", "educational game"],
    "GAME_PUZZLE": ["puzzle", "match 3"],
    "GAME_RACING": ["racing", "car game"],
    "GAME_SIMULATION": ["simulator", "simulation game"],
    "GAME_TRIVIA": ["trivia", "quiz"],
    "GAME_WORD": ["word game", "crossword"],
    "HEALTH_AND_FITNESS": ["fitness", "workout"],
    "HOUSE_AND_HOME": ["home", "smart home"],
    "LIFESTYLE": ["lifestyle", "dating"],
    "MAPS_AND_NAVIGATION": ["maps", "navigation"],
    "MEDICAL": ["medical", "doctor"],
    "MUSIC_AND_AUDIO": ["music", "podcast"],
    "NEWS_AND_MAGAZINES": ["news", "magazine"],
    "PARENTING": ["baby", "parenting"],
    "PRODUCTIVITY": ["productivity", "notes"],
    "SHOPPING": ["shopping", "online store"],
    "SOCIAL": ["social", "social network"],
    "SPORTS": ["sports", "football"],
    "TOOLS": ["tools", "vpn"],
    "TRAVEL_AND_LOCAL": ["travel", "hotels"],
    "VIDEO_PLAYERS": ["video player", "video editor"],
    "WEATHER": ["weather", "forecast"],
}

BASE = "https://play.google.com/store"


def ids_on(url: str) -> list[str]:
    return list(dict.fromkeys(APP_LINK.findall(fetch_polite(url))))


def load(path: str) -> dict:
    out = {}
    if os.path.exists(path):
        for line in open(path):
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            out[r["key"]] = r
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--md")
    ap.add_argument("-n", type=int, default=10)
    ap.add_argument("--delay", type=float, default=1.5)
    ap.add_argument("--min-installs", type=int, default=1000)
    ap.add_argument("--pages", default="data/raw/global_pages.jsonl")
    ap.add_argument("--cache", default="data/raw/global_cache.jsonl")
    args = ap.parse_args()
    os.makedirs(os.path.dirname(args.cache), exist_ok=True)

    # 1. candidate lists
    pages = load(args.pages)
    jobs = []
    for genre, qs in QUERIES.items():
        jobs.append((genre, f"category:{genre}",
                     f"{BASE}/apps/category/{genre}?gl=us&hl=en"))
        for q in qs:
            jobs.append((genre, f"search:{q}",
                         f"{BASE}/search?c=apps&gl=us&hl=en&q={urllib.parse.quote(q)}"))
    with open(args.pages, "a") as pf:
        for i, (genre, key, url) in enumerate(jobs, 1):
            if key in pages:
                continue
            time.sleep(args.delay)
            try:
                apps = ids_on(url)
            except Exception as e:  # noqa: BLE001
                print(f"  page failed {key}: {e}", file=sys.stderr, flush=True)
                continue
            pages[key] = {"key": key, "genre": genre, "apps": apps}
            pf.write(json.dumps(pages[key]) + "\n")
            pf.flush()
            print(f"[{i}/{len(jobs)}] {key}: {len(apps)}", flush=True)
    candidates = list(dict.fromkeys(a for p in pages.values() for a in p["apps"]))
    print(f"candidates: {len(candidates)}", flush=True)

    # 2. details (installs, genre, developer address)
    cache = load(args.cache)
    todo = [a for a in candidates if a not in cache]
    with open(args.cache, "a") as cf:
        for i, app_id in enumerate(todo, 1):
            time.sleep(args.delay)
            try:
                d = play_app(app_id, lang="en", country="us")
                rec = {"key": app_id, **{k: d.get(k) for k in (
                    "appId", "title", "developer", "developerAddress", "developerEmail",
                    "developerWebsite", "realInstalls", "minInstalls", "genre", "genreId",
                    "score", "ratings", "updated", "version")}}
            except NotFoundError:
                rec = {"key": app_id, "error": "not found"}
            except Exception as e:  # noqa: BLE001
                print(f"  details failed {app_id}: {e}", file=sys.stderr, flush=True)
                continue
            cache[app_id] = rec
            cf.write(json.dumps(rec) + "\n")
            cf.flush()
            if i % 50 == 0 or i == len(todo):
                print(f"details {i}/{len(todo)}", flush=True)

    # 3. top N per category (Uzbek-made apps excluded)
    by_genre = collections.defaultdict(list)
    for app_id in candidates:
        d = cache.get(app_id) or {}
        if d.get("error") or not d.get("title") or d.get("genreId") not in QUERIES:
            continue
        if uz_evidence(d):
            continue
        inst = d.get("realInstalls") or d.get("minInstalls") or 0
        if inst >= args.min_installs:
            by_genre[d["genreId"]].append((inst, d))
    rows = []
    for genre in QUERIES:
        for rank, (inst, d) in enumerate(sorted(by_genre[genre], key=lambda x: -x[0])[:args.n], 1):
            rows.append({"genre_id": genre, "genre": d.get("genre"), "rank": rank,
                         "app_id": d["appId"], "title": d["title"],
                         "developer": d.get("developer"), "installs": inst,
                         "score": round(d["score"], 2) if d.get("score") else "",
                         "address": (d.get("developerAddress") or "").replace("\n", ", ")})
    with open(args.output, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"top-{args.n} rows: {len(rows)} in {len(by_genre)} categories -> {args.output}")
    if args.md:
        lines = [f"# Global top {args.n} apps per category (Google Play, US store)\n"]
        for genre in QUERIES:
            rs = [r for r in rows if r["genre_id"] == genre]
            if rs:
                lines.append(f"\n## {rs[0]['genre']} ({genre})\n")
                lines += [f"{r['rank']}. {r['title']} — `{r['app_id']}` — {human(r['installs'])}"
                          for r in rs]
        open(args.md, "w").write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
