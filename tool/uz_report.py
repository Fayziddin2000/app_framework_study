#!/usr/bin/env python3
"""uz_report: framework shares for the top-10 Uzbek-made apps (RQ5).

Uses APKPure downloads that passed the signature checks
(data/uz_apks/verify.csv, status ok) and, for apps APKPure lacks, copies
pulled from a phone that installed them from Google Play.

Usage: python3 uz_report.py [--md results/uz_frameworks.md]
"""
import argparse, collections, csv, json, math, os

def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return f"{100 * (c - h):.0f}–{100 * (c + h):.0f}%"

ap = argparse.ArgumentParser(); ap.add_argument("--md"); args = ap.parse_args()
top = {r["app_id"]: r for r in csv.DictReader(open("data/uz_top10.csv"))}
ver = {r["app_id"]: r for r in csv.DictReader(open("data/uz_apks/verify.csv"))}
files = {ver[a]["file"]: a for a in top if ver.get(a, {}).get("status") == "ok"}
rec = {}
for line in open("results/uz.jsonl"):
    r = json.loads(line); a = files.get(os.path.basename(r["input"]))
    if a and r["framework"] != "Unknown":
        rec[a] = dict(r, source="APKPure (verified)")
if os.path.exists("results/phone.jsonl"):
    for line in open("results/phone.jsonl"):
        r = json.loads(line)
        if r["package"] in top and r["package"] not in rec:
            rec[r["package"]] = dict(r, source="phone (Google Play)")

games = {a for a in rec if top[a]["genre_id"].startswith("GAME")}
out = [f"Top-10 Uzbek-made apps per category: **{len(top)}**; analysed: **{len(rec)}** "
       f"({sum(1 for r in rec.values() if r['source'].startswith('phone'))} from the phone); "
       f"not available: {len(top) - len(rec)}.", ""]
for name, ids in [("All apps", set(rec)), ("Non-game apps", set(rec) - games), ("Games", games)]:
    c = collections.Counter(rec[a]["framework"] for a in ids); n = len(ids)
    out += [f"### {name} (n={n})", "", "| Framework | Apps | % | 95% CI (Wilson) |", "|---|---:|---:|---|"]
    out += [f"| {k} | {v} | {100 * v / n:.1f} | {wilson(v, n)} |" for k, v in c.most_common()] + [""]
ng = set(rec) - games
w = collections.Counter()
for a in ng: w[rec[a]["framework"]] += int(top[a]["installs"])
tot = sum(w.values())
out += ["### Non-game apps weighted by installs", "",
        "| Framework | Share of installs |", "|---|---:|"]
out += [f"| {k} | {100 * v / tot:.1f}% |" for k, v in w.most_common()] + [""]
fl = [a for a in rec if rec[a]["framework"] == "Flutter"]
out += [f"Flutter apps built with --obfuscate (likely): {sum(rec[a].get('dart_obfuscated_likely', False) for a in fl)} of {len(fl)}", ""]
miss = sorted((a for a in top if a not in rec), key=lambda a: -int(top[a]["installs"]))
out += ["### Not analysed (not on APKPure, not on the phone)", "",
        "| App | Category | Installs |", "|---|---|---:|"]
out += [f"| {top[a]['title'][:40]} (`{a}`) | {top[a]['genre']} | {int(top[a]['installs']):,} |" for a in miss]
text = "\n".join(out) + "\n"
if args.md:
    open(args.md, "w").write("# Frameworks of top Uzbek-made Android apps\n\n" + text)
print(text[:2500])
