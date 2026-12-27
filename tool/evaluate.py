#!/usr/bin/env python3
"""evaluate: compare fwscan output with ground-truth labels (RQ4).

Usage:
  python3 evaluate.py data/fdroid_apks/sample.csv results/fdroid.jsonl \\
      [--md results/accuracy.md]

Prints a confusion matrix and precision, recall and F1 per framework,
and lists every disagreement so it can be checked by hand.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import os


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("labels")
    ap.add_argument("results")
    ap.add_argument("--md")
    args = ap.parse_args()

    with open(args.labels) as f:
        truth = {r["package"]: r for r in csv.DictReader(f)}
    pred = {}
    with open(args.results) as f:
        for line in f:
            r = json.loads(line)
            key = os.path.basename(r["input"]).removesuffix(".apk")
            pred[key] = r

    pairs = [(truth[p]["label"], pred[p]["framework"], p) for p in truth if p in pred]
    labels = sorted({t for t, _, _ in pairs} | {q for _, q, _ in pairs})
    conf = collections.Counter((t, q) for t, q, _ in pairs)

    lines = [f"Apps compared: {len(pairs)} (missing results: {len(truth) - len(pairs)})", "",
             "| Framework | Support | Precision | Recall | F1 |", "|---|---:|---:|---:|---:|"]
    f1s = []
    for lab in labels:
        tp = conf[(lab, lab)]
        fp = sum(conf[(t, lab)] for t in labels if t != lab)
        fn = sum(conf[(lab, q)] for q in labels if q != lab)
        support = tp + fn
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / support if support else 0.0
        f1 = 2 * p * r / (p + r) if p + r else 0.0
        if support:
            f1s.append(f1)
        lines.append(f"| {lab} | {support} | {p:.3f} | {r:.3f} | {f1:.3f} |")
    acc = sum(conf[(l, l)] for l in labels) / len(pairs) if pairs else 0.0
    macro = sum(f1s) / len(f1s) if f1s else 0.0
    lines += ["", f"Accuracy: **{acc:.3f}**, macro F1: **{macro:.3f}**", "",
              "## Confusion matrix (rows: truth, columns: fwscan)", "",
              "| | " + " | ".join(labels) + " |", "|---" * (len(labels) + 1) + "|"]
    for t in labels:
        lines.append(f"| {t} | " + " | ".join(str(conf[(t, q)] or "") for q in labels) + " |")
    wrong = [(t, q, p) for t, q, p in pairs if t != q]
    if wrong:
        lines += ["", "## Disagreements (check by hand)", "",
                  "| Package | Truth | fwscan | Recipe evidence | fwscan signals |",
                  "|---|---|---|---|---|"]
        for t, q, p in sorted(wrong):
            ev = truth[p].get("evidence", "").replace("|", "\\|")
            sig = json.dumps(pred[p].get("signals", {})).replace("|", "\\|")
            lines.append(f"| {p} | {t} | {q} | {ev} | {sig} |")

    text = "\n".join(lines) + "\n"
    print(text)
    if args.md:
        with open(args.md, "w") as f:
            f.write("# fwscan accuracy on F-Droid ground truth\n\n" + text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
