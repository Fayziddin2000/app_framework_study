#!/usr/bin/env python3
"""fdroid_labels: ground-truth framework labels from F-Droid build recipes.

F-Droid builds every app from source, and its recipes (fdroiddata,
metadata/<package>.yml) show how: a Flutter app is built with the
`flutter` srclib, a React Native app runs npm/yarn and react-native, and
so on. This script reads the **latest** build block of each recipe and
labels the app, keeping the line that decided it as evidence.

Usage:
  git clone --depth 1 --filter=blob:none --sparse \\
      https://gitlab.com/fdroid/fdroiddata.git
  (cd fdroiddata && git sparse-checkout set metadata)
  python3 fdroid_labels.py fdroiddata/metadata -o fdroid_labels.csv

Apps that are disabled, archived or have no build are left out. Labels
from a recipe are strong evidence, not proof: check a random sample by
hand and report the agreement in the paper.
"""
from __future__ import annotations

import argparse
import csv
import os
import re

# (label, regex over the latest build block), checked in order.
RULES = [
    ("Flutter", re.compile(r"\$\$flutter\$\$|flutter@|\bflutter build\b", re.I)),
    ("React Native", re.compile(r"react-native|reactnative|@react-native", re.I)),
    ("Web hybrid (Cordova/Ionic/Capacitor)",
     re.compile(r"capacitor|\bcap (sync|copy)\b|cordova|ionic", re.I)),
    (".NET (Xamarin/MAUI)", re.compile(r"\bdotnet\b|xamarin|\bmaui\b", re.I)),
    ("Godot", re.compile(r"godot", re.I)),
    ("Unity", re.compile(r"\bunity\b", re.I)),
    ("Qt", re.compile(r"androiddeployqt|qt-android|android_qt|QT_ANDROID", re.I)),
    ("Kotlin/Compose Multiplatform",
     re.compile(r"composeApp|compose-multiplatform|kotlin multiplatform", re.I)),
]

BUILD_START = re.compile(r"^  - versionName:", re.M)


def latest_build(text: str) -> str | None:
    if "\nBuilds:" not in text:
        return None
    builds = text.split("\nBuilds:", 1)[1]
    end = re.search(r"^\S", builds, re.M)  # next top-level key
    if end:
        builds = builds[:end.start()]
    starts = [m.start() for m in BUILD_START.finditer(builds)]
    if not starts:
        return None
    block = builds[starts[-1]:]
    if re.search(r"^    disable:", block, re.M):
        return None
    return block


def label(block: str) -> tuple[str, str]:
    for name, rx in RULES:
        m = rx.search(block)
        if m:
            line = block[block.rfind("\n", 0, m.start()) + 1: block.find("\n", m.end())]
            return name, line.strip()[:160]
    return "Native", ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("metadata_dir")
    ap.add_argument("-o", "--output", required=True)
    args = ap.parse_args()

    counts: dict[str, int] = {}
    skipped = 0
    with open(args.output, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["package", "label", "version_code", "evidence"])
        for name in sorted(os.listdir(args.metadata_dir)):
            if not name.endswith(".yml"):
                continue
            with open(os.path.join(args.metadata_dir, name), errors="replace") as fh:
                text = fh.read()
            if re.search(r"^(Disabled|NoSourceSince|ArchivePolicy: 0)", text, re.M):
                skipped += 1
                continue
            block = latest_build(text)
            if not block:
                skipped += 1
                continue
            lab, ev = label(block)
            vc = re.search(r"^    versionCode: (\d+)", block, re.M)
            w.writerow([name[:-4], lab, vc.group(1) if vc else "", ev])
            counts[lab] = counts.get(lab, 0) + 1

    total = sum(counts.values())
    print(f"labelled {total} apps, skipped {skipped}")
    for k, v in sorted(counts.items(), key=lambda kv: -kv[1]):
        print(f"  {k:40s} {v:6d}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
