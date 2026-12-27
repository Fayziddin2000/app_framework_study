#!/usr/bin/env python3
"""summarize: turn fwscan JSON Lines into tables for the paper.

Usage:
  python3 summarize.py results.jsonl [--out-dir DIR] [--top 30]

Writes, in DIR (default: next to the input):
  apps.csv            one row per app
  frameworks.csv      share of each framework
  dart_packages.csv   how many Flutter apps use each Dart package
  native_libs.csv     most common native libraries
  summary.md          the same numbers as Markdown, for a quick look
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import os


def load(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def pct(n, total):
    return f"{100.0 * n / total:.1f}" if total else "0.0"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("--out-dir")
    ap.add_argument("--top", type=int, default=30)
    args = ap.parse_args()

    rows = load(args.input)
    out = args.out_dir or os.path.dirname(os.path.abspath(args.input))
    os.makedirs(out, exist_ok=True)

    ok = [r for r in rows if r.get("framework") != "Unknown"]
    failed = len(rows) - len(ok)
    total = len(ok)

    with open(os.path.join(out, "apps.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["package", "version_name", "min_sdk", "target_sdk", "framework",
                    "native_language", "all_frameworks", "tags", "dart_package_count",
                    "uncompressed_mb"])
        for r in rows:
            w.writerow([r.get("package"), r.get("version_name"), r.get("min_sdk"),
                        r.get("target_sdk"), r.get("framework"), r.get("native_language"),
                        ";".join(r.get("all_frameworks", [])), ";".join(r.get("tags", [])),
                        len(r.get("dart_packages", [])),
                        round((r.get("uncompressed_bytes") or 0) / 1e6, 1)])

    fw = collections.Counter(r["framework"] for r in ok)
    lang = collections.Counter(r["native_language"] for r in ok if r["framework"] == "Native")
    multi = sum(1 for r in ok if len(r.get("all_frameworks", [])) > 1)
    with open(os.path.join(out, "frameworks.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["framework", "apps", "percent"])
        for name, n in fw.most_common():
            w.writerow([name, n, pct(n, total)])

    flutter = [r for r in ok if r["framework"] == "Flutter"]
    dart = collections.Counter(p for r in flutter for p in set(r.get("dart_packages", [])))
    with open(os.path.join(out, "dart_packages.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["package", "flutter_apps", "percent_of_flutter_apps"])
        for name, n in dart.most_common():
            w.writerow([name, n, pct(n, len(flutter))])

    libs = collections.Counter(l for r in ok for l in set(r.get("native_libs", [])))
    with open(os.path.join(out, "native_libs.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["library", "apps", "percent"])
        for name, n in libs.most_common():
            w.writerow([name, n, pct(n, total)])

    md = [f"# Summary of {os.path.basename(args.input)}", "",
          f"Apps analysed: **{total}** (failed to read: {failed}); "
          f"apps with more than one framework: {multi}", "",
          "| Framework | Apps | % |", "|---|---:|---:|"]
    md += [f"| {k} | {n} | {pct(n, total)} |" for k, n in fw.most_common()]
    if lang:
        md += ["", "Native apps by language: " +
               ", ".join(f"{k} {n} ({pct(n, sum(lang.values()))}%)" for k, n in lang.most_common())]
    if flutter:
        md += ["", f"## Top Dart packages ({len(flutter)} Flutter apps)", "",
               "| Package | Apps | % |", "|---|---:|---:|"]
        md += [f"| {k} | {n} | {pct(n, len(flutter))} |" for k, n in dart.most_common(args.top)]
    with open(os.path.join(out, "summary.md"), "w") as f:
        f.write("\n".join(md) + "\n")
    print("\n".join(md[:8 + len(fw)]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
