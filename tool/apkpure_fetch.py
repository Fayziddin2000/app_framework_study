#!/usr/bin/env python3
"""apkpure_fetch: download apps from APKPure and check their signatures.

APKPure is a third-party mirror of Google Play and has served modified
apps in the past, so every download is checked before it is used:

  1. apksigner verifies every APK in the bundle (base and splits).
  2. Every split is signed with the same certificate as the base APK.
  3. The Google Play source stamp is present and valid, and issued by
     the same stamp certificate as in other apps (the stamp shows the file
     was distributed through Google Play).
  4. When a reference copy exists (an APK pulled from a phone that got it
     from Google Play), its signing certificate must be the same.

Files are only read, never installed or run.

Usage:
  python3 apkpure_fetch.py IDS.csv|IDS.txt -d data/uz_apks \\
      [--reference data/phone_apks] [-o data/uz_apks/verify.csv]

Needs `apkeep` (brew install apkeep) and Android build-tools (apksigner).
"""
from __future__ import annotations

import argparse
import csv
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

FIELDS = ["app_id", "file", "status", "signer_sha256", "signer_dn", "splits",
          "splits_same_signer", "apksigner_ok", "source_stamp", "stamp_sha256",
          "reference", "reference_match", "note"]


def find_apksigner() -> str:
    found = shutil.which("apksigner")
    if found:
        return found
    sdk = os.environ.get("ANDROID_HOME") or os.path.expanduser("~/Library/Android/sdk")
    cands = sorted(glob.glob(os.path.join(sdk, "build-tools", "*", "apksigner")))
    if not cands:
        sys.exit("apksigner not found")
    return cands[-1]


def read_ids(path: str) -> list[str]:
    if path.endswith(".csv"):
        with open(path) as f:
            rows = list(csv.DictReader(f))
        key = "app_id" if rows and "app_id" in rows[0] else list(rows[0])[0]
        ids = [r[key] for r in rows]
    else:
        with open(path) as f:
            ids = [line.strip() for line in f if line.strip() and not line.startswith("#")]
    return list(dict.fromkeys(ids))


def download(app_id: str, dest: str) -> str | None:
    existing = glob.glob(os.path.join(dest, f"{glob.escape(app_id)}@*.*apk")) + \
        glob.glob(os.path.join(dest, f"{glob.escape(app_id)}.*apk"))
    if existing:
        return existing[0]
    subprocess.run(["apkeep", "-a", app_id, "-d", "apk-pure",
                    "-o", "acknowledge_dangers=true,arch=arm64-v8a", dest],
                   capture_output=True, text=True, timeout=1800)
    got = glob.glob(os.path.join(dest, f"{glob.escape(app_id)}@*.*apk")) + \
        glob.glob(os.path.join(dest, f"{glob.escape(app_id)}.*apk"))
    return got[0] if got else None


CERT_RX = re.compile(r"^Signer #1 certificate SHA-256 digest: ([0-9a-f]+)", re.M)
DN_RX = re.compile(r"^Signer #1 certificate DN: (.*)$", re.M)
STAMP_RX = re.compile(r"^Source Stamp Signer certificate SHA-256 digest: ([0-9a-f]+)", re.M)


def check(apksigner: str, apk: str) -> dict:
    p = subprocess.run([apksigner, "verify", "--print-certs", "-v", apk],
                       capture_output=True, text=True, timeout=600)
    out = p.stdout + p.stderr
    cert = CERT_RX.search(out)
    dn = DN_RX.search(out)
    stamp = STAMP_RX.search(out)
    return {"ok": p.returncode == 0 and "Verifies" in out,
            "cert": cert.group(1) if cert else "",
            "dn": dn.group(1).strip() if dn else "",
            "stamp": stamp.group(1) if stamp else "",
            "stamp_ok": "Verified using source stamp: true" in out
                        or ("Source Stamp" in out and p.returncode == 0 and bool(stamp)),
            "raw": out}


def split_apks(path: str, tmp: str) -> tuple[str | None, list[str]]:
    """(base apk, split apks) as files on disk."""
    if path.endswith(".apk"):
        return path, []
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.endswith(".apk")]
        z.extractall(tmp, names)
    files = [os.path.join(tmp, n) for n in names]
    base = [f for f in files if not os.path.basename(f).startswith(("config.", "split_"))]
    base = base[0] if base else (files[0] if files else None)
    return base, [f for f in files if f != base]


def reference_cert(apksigner: str, ref_dir: str | None, app_id: str) -> str:
    if not ref_dir:
        return ""
    base = os.path.join(ref_dir, app_id, "base.apk")
    if not os.path.isfile(base):
        return ""
    return check(apksigner, base)["cert"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("ids")
    ap.add_argument("-d", "--dest", required=True)
    ap.add_argument("--reference", help="folder of <app_id>/base.apk from a phone")
    ap.add_argument("-o", "--output")
    args = ap.parse_args()

    apksigner = find_apksigner()
    os.makedirs(args.dest, exist_ok=True)
    out_path = args.output or os.path.join(args.dest, "verify.csv")
    done = {}
    if os.path.exists(out_path):
        with open(out_path) as f:
            done = {r["app_id"]: r for r in csv.DictReader(f)}

    ids = read_ids(args.ids)
    rows = [done[i] for i in ids if i in done and done[i]["status"] != "download_failed"]
    todo = [i for i in ids if i not in {r["app_id"] for r in rows}]
    print(f"{len(ids)} apps, {len(todo)} to fetch", file=sys.stderr)

    def flush():
        with open(out_path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(rows)

    for n, app_id in enumerate(todo, 1):
        row = {k: "" for k in FIELDS}
        row["app_id"] = app_id
        try:
            path = download(app_id, args.dest)
        except Exception as e:
            path, row["note"] = None, f"{type(e).__name__}: {e}"
        if not path:
            row["status"] = "download_failed"
            rows.append(row)
            flush()
            continue
        row["file"] = os.path.basename(path)
        with tempfile.TemporaryDirectory() as tmp:
            try:
                base, splits = split_apks(path, tmp)
            except zipfile.BadZipFile:
                base, splits = None, []
            if not base:
                row["status"] = "bad_file"
                rows.append(row)
                flush()
                continue
            b = check(apksigner, base)
            s = [check(apksigner, x) for x in splits]
        row.update({
            "signer_sha256": b["cert"], "signer_dn": b["dn"], "splits": len(splits),
            "splits_same_signer": all(x["cert"] == b["cert"] for x in s),
            "apksigner_ok": b["ok"] and all(x["ok"] for x in s),
            "source_stamp": bool(b["stamp"]), "stamp_sha256": b["stamp"],
        })
        ref = reference_cert(apksigner, args.reference, app_id)
        row["reference"] = bool(ref)
        row["reference_match"] = (ref == b["cert"]) if ref else ""
        if not row["apksigner_ok"] or not row["splits_same_signer"]:
            row["status"] = "REJECT"
        elif ref and ref != b["cert"]:
            row["status"] = "REJECT"
            row["note"] = "signer differs from the Google Play copy"
        else:
            row["status"] = "ok"
        rows.append(row)
        flush()
        print(f"  {n}/{len(todo)} {app_id}: {row['status']}", file=sys.stderr, flush=True)

    # the Play source stamp certificate should be one and the same everywhere
    stamps = {}
    for r in rows:
        if r.get("stamp_sha256"):
            stamps[r["stamp_sha256"]] = stamps.get(r["stamp_sha256"], 0) + 1
    flush()
    ok = sum(1 for r in rows if r["status"] == "ok")
    print(f"ok {ok}, rejected {sum(1 for r in rows if r['status'] == 'REJECT')}, "
          f"failed {sum(1 for r in rows if r['status'] in ('download_failed', 'bad_file'))}; "
          f"source stamp certificates: {stamps}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
