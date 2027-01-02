#!/usr/bin/env python3
"""compare_report: Uzbek-made vs global top-10 apps under the same method.

Both samples: top 10 apps per Google Play category by installs; APKs from
APKPure that passed the signature checks, plus copies pulled from a phone
that installed the app from Google Play when APKPure lacks it.

Usage: python3 tool/compare_report.py [--md results/uz_vs_global.md]
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import math
import os

SAMPLES = {
    "Uzbekistan": ("data/uz_top10.csv", "data/uz_apks/verify.csv", "results/uz.jsonl"),
    "Global": ("data/global_top10.csv", "data/global_apks/verify.csv", "results/global.jsonl"),
}
STATE = {"BLoC": {"flutter_bloc", "bloc"}, "GetX": {"get"}, "Riverpod": {"flutter_riverpod",
         "riverpod", "hooks_riverpod"}, "MobX": {"mobx", "flutter_mobx"}}
LIBS = ["firebase_core", "dio", "get_it", "injectable", "go_router", "auto_route", "freezed",
        "equatable", "hive", "sqflite", "drift", "flutter_secure_storage", "google_maps_flutter",
        "yandex_mapkit", "webview_flutter", "in_app_purchase", "google_mobile_ads"]


def wilson(k: int, n: int, z: float = 1.96) -> str:
    if n == 0:
        return "–"
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return f"{100 * (c - h):.0f}–{100 * (c + h):.0f}%"


def fisher(a: int, b: int, c: int, d: int) -> float:
    """Two-sided Fisher exact test for [[a, b], [c, d]]."""
    n1, n2, k, n = a + b, c + d, a + c, a + b + c + d

    def p(x):
        return math.comb(n1, x) * math.comb(n2, k - x) / math.comb(n, k)
    obs = p(a)
    return min(1.0, sum(p(x) for x in range(max(0, k - n2), min(k, n1) + 1)
                        if p(x) <= obs * (1 + 1e-9)))


def load(top_csv, verify_csv, jsonl):
    top = {r["app_id"]: r for r in csv.DictReader(open(top_csv))}
    ver = {r["app_id"]: r for r in csv.DictReader(open(verify_csv))}
    files = {ver[a]["file"]: a for a in top if ver.get(a, {}).get("status") == "ok"}
    rec = {}
    for line in open(jsonl):
        r = json.loads(line)
        a = files.get(os.path.basename(r["input"]))
        if a and r["framework"] != "Unknown":
            rec[a] = r
    if os.path.exists("results/phone.jsonl"):
        for line in open("results/phone.jsonl"):
            r = json.loads(line)
            if r["package"] in top and r["package"] not in rec:
                rec[r["package"]] = r
    return top, rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--md")
    args = ap.parse_args()
    data = {k: load(*v) for k, v in SAMPLES.items()}
    out = []

    # coverage
    out += ["## Coverage", "", "| Sample | Top-10 apps | Analysed | Non-game installs covered |",
            "|---|---:|---:|---:|"]
    for k, (top, rec) in data.items():
        ng = [a for a in top if not top[a]["genre_id"].startswith("GAME")]
        tot = sum(int(top[a]["installs"]) for a in ng)
        cov = sum(int(top[a]["installs"]) for a in ng if a in rec)
        out.append(f"| {k} | {len(top)} | {len(rec)} | {100 * cov / tot:.0f}% |")
    out.append("")

    # framework shares, non-games and games
    fw_sets = {}
    for label, game in [("Non-game apps", False), ("Games", True)]:
        cnt, ns = {}, {}
        for k, (top, rec) in data.items():
            ids = [a for a in rec if top[a]["genre_id"].startswith("GAME") == game]
            cnt[k] = collections.Counter(rec[a]["framework"] for a in ids)
            ns[k] = len(ids)
        fw_sets[label] = (cnt, ns)
        fws = sorted(set().union(*cnt.values()), key=lambda f: -sum(c[f] for c in cnt.values()))
        u, g = "Uzbekistan", "Global"
        out += [f"## {label} (Uzbekistan n={ns[u]}, Global n={ns[g]})", "",
                "| Framework | Uzbekistan | 95% CI | Global | 95% CI | Fisher p |",
                "|---|---:|---|---:|---|---:|"]
        for f in fws:
            a, c = cnt[u][f], cnt[g][f]
            pv = fisher(a, ns[u] - a, c, ns[g] - c)
            out.append(f"| {f} | {a} ({100 * a / ns[u]:.1f}%) | {wilson(a, ns[u])} | "
                       f"{c} ({100 * c / ns[g]:.1f}%) | {wilson(c, ns[g])} | {pv:.3g} |")
        out.append("")

    # install-weighted
    out += ["## Non-game apps weighted by installs", "", "| Framework | Uzbekistan | Global |",
            "|---|---:|---:|"]
    w = {}
    for k, (top, rec) in data.items():
        c = collections.Counter()
        for a in rec:
            if not top[a]["genre_id"].startswith("GAME"):
                c[rec[a]["framework"]] += int(top[a]["installs"])
        w[k] = {f: 100 * v / sum(c.values()) for f, v in c.items()}
    for f in sorted(set(w["Uzbekistan"]) | set(w["Global"]),
                    key=lambda f: -(w["Uzbekistan"].get(f, 0) + w["Global"].get(f, 0))):
        out.append(f"| {f} | {w['Uzbekistan'].get(f, 0):.1f}% | {w['Global'].get(f, 0):.1f}% |")
    out.append("")

    # cross-platform total
    out += ["## Any cross-platform framework (non-game apps)", ""]
    for k, (top, rec) in data.items():
        ids = [a for a in rec if not top[a]["genre_id"].startswith("GAME")]
        x = sum(1 for a in ids if not rec[a]["framework"].startswith("Native"))
        out.append(f"- {k}: {x} of {len(ids)} ({100 * x / len(ids):.1f}%, CI {wilson(x, len(ids))})")
    out.append("")

    # Flutter internals
    out += ["## Flutter apps", "", "| | Uzbekistan | Global |", "|---|---:|---:|"]
    stats = {}
    for k, (top, rec) in data.items():
        fl = [a for a in rec if rec[a]["framework"] == "Flutter"]
        readable = [set(rec[a].get("dart_packages") or []) for a in fl
                    if len(rec[a].get("dart_packages") or []) >= 8]
        s = {"Flutter apps": str(len(fl)),
             "obfuscated (likely)": f"{sum(bool(rec[a].get('dart_obfuscated_likely')) for a in fl)}",
             "readable package list": str(len(readable))}
        for name, pk in STATE.items():
            s[name] = f"{sum(1 for p in readable if p & pk)}"
        s["Provider without BLoC/GetX/Riverpod/MobX"] = str(sum(
            1 for p in readable if "provider" in p and not (p & set().union(*STATE.values()))))
        for lib in LIBS:
            s[lib] = str(sum(1 for p in readable if lib in p))
        s = {key: (v if key in ("Flutter apps", "readable package list", "obfuscated (likely)")
                   or not readable else f"{v} ({100 * int(v) / len(readable):.0f}%)")
             for key, v in s.items()}
        stats[k] = s
    for key in stats["Uzbekistan"]:
        out.append(f"| {key} | {stats['Uzbekistan'][key]} | {stats['Global'][key]} |")
    out.append("")

    # global apps by framework (for the text)
    top, rec = data["Global"]
    out += ["## Global non-native, non-game apps", ""]
    for a in sorted(rec, key=lambda a: -int(top[a]["installs"])):
        if not top[a]["genre_id"].startswith("GAME") and not rec[a]["framework"].startswith("Native"):
            out.append(f"- {rec[a]['framework']}: {top[a]['title']} (`{a}`, "
                       f"{int(top[a]['installs']):,}, {top[a]['genre_id']})")
    text = "\n".join(out) + "\n"
    if args.md:
        open(args.md, "w").write("# Uzbek-made vs global top apps\n\n" + text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
