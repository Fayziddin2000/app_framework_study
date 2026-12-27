#!/usr/bin/env python3
"""fdroid_sample: pick a stratified sample of labelled F-Droid apps and
download their newest APK (arm64 or universal build).

Usage:
  python3 fdroid_sample.py data/fdroid_labels.csv data/raw/index-v2.json \\
      --per-label 20 --native 40 --seed 1 -d data/fdroid_apks

Writes data/fdroid_apks/<package>.apk and sample.csv (what was picked).
Already downloaded files are kept, so the command can be re-run.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import random
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

MIRRORS = [
    "https://f-droid.org/repo",
    "https://ftp.agdsn.de/fdroid/repo",
    "https://fdroid.tetaneutral.net/fdroid/repo",
    "https://mirror.cyberbits.eu/fdroid/repo",
]


def newest_apk(entry: dict) -> str | None:
    best = None
    for v in (entry.get("versions") or {}).values():
        man = v.get("manifest", {})
        abis = man.get("nativecode") or []
        if abis and "arm64-v8a" not in abis:
            continue
        vc = man.get("versionCode", 0)
        name = (v.get("file") or {}).get("name")
        if name and (best is None or vc > best[0]):
            best = (vc, name)
    return best[1] if best else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("labels")
    ap.add_argument("index")
    ap.add_argument("--per-label", type=int, default=20)
    ap.add_argument("--native", type=int, default=40)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("-d", "--dest", required=True)
    ap.add_argument("-j", "--jobs", type=int, default=6)
    args = ap.parse_args()

    with open(args.index) as f:
        packages = json.load(f)["packages"]
    with open(args.labels) as f:
        rows = [r for r in csv.DictReader(f) if r["package"] in packages]

    by_label: dict[str, list] = {}
    for r in rows:
        by_label.setdefault(r["label"], []).append(r)

    rng = random.Random(args.seed)
    picked = []
    for lab, items in sorted(by_label.items()):
        n = args.native if lab == "Native" else args.per_label
        items = sorted(items, key=lambda r: r["package"])
        rng.shuffle(items)
        got = 0
        for r in items:
            if got >= n:
                break
            name = newest_apk(packages[r["package"]])
            if name:
                picked.append({**r, "apk": name.lstrip("/")})
                got += 1

    os.makedirs(args.dest, exist_ok=True)
    with open(os.path.join(args.dest, "sample.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["package", "label", "apk", "version_code", "evidence"])
        w.writeheader()
        for p in picked:
            w.writerow({k: p.get(k, "") for k in w.fieldnames})

    def fetch(job):
        i, p = job
        target = os.path.join(args.dest, p["package"] + ".apk")
        if os.path.exists(target):
            return None
        for k in range(len(MIRRORS)):
            mirror = MIRRORS[(i + k) % len(MIRRORS)]
            try:
                urllib.request.urlretrieve(f"{mirror}/{p['apk']}", target + ".part")
                os.replace(target + ".part", target)
                return None
            except Exception as e:
                err = e
        return f"failed {p['package']}: {err}"

    with ThreadPoolExecutor(args.jobs) as pool:
        for n, msg in enumerate(pool.map(fetch, enumerate(picked)), 1):
            if msg:
                print("  " + msg, file=sys.stderr)
            if n % 20 == 0:
                print(f"  {n}/{len(picked)}", file=sys.stderr, flush=True)
    print(f"sample: {len(picked)} apps in {args.dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
