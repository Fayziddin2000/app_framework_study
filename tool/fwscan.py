#!/usr/bin/env python3
"""fwscan: find which development framework built an Android app.

Reads APK files (and split APKs, .xapk/.apks/.apkm bundles) without
running them, and writes one JSON line per app with:

  - the main framework (Flutter, React Native, .NET, Unity, ...)
  - every signal that was found, so each decision can be checked
  - native libraries, and Dart packages for Flutter apps
  - package name, version and SDK levels (when aapt2 is available)

Usage:
  python3 fwscan.py INPUT [INPUT ...] -o results.jsonl [--jobs 8]

An INPUT can be an .apk file, a bundle file, or a folder. In a folder,
every sub-folder that holds .apk files counts as one app (base.apk plus
its splits, as `adb pull` gives them); loose .apk files count one each.

Only the Python standard library is needed.
"""
from __future__ import annotations

import argparse
import glob
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor, as_completed

TOOL_VERSION = "0.2.0"

BUNDLE_EXT = (".xapk", ".apks", ".apkm")

# ------------------------------------------------------------------ rules
#
# Each rule is (signal name, kind, pattern). kind is:
#   "lib"    - file name of a native library (lib/<abi>/<name>)
#   "prefix" - start of an entry path inside the APK
#   "exact"  - full entry path
#   "regex"  - regular expression over the entry path
#
# A framework is detected when any of its signals is found. The order of
# FRAMEWORKS is the order of precedence when more than one matches (an app
# can embed, say, a Unity view inside a Flutter app).

FRAMEWORKS: list[tuple[str, list[tuple[str, str, str]]]] = [
    ("Flutter", [
        ("libflutter.so", "lib", "libflutter.so"),
        ("libapp.so", "lib", "libapp.so"),
        ("flutter_assets", "prefix", "assets/flutter_assets/"),
    ]),
    ("React Native", [
        ("libreactnativejni.so", "lib", "libreactnativejni.so"),
        ("libreactnative.so", "lib", "libreactnative.so"),
        ("libhermes.so", "lib", "libhermes.so"),
        ("index.android.bundle", "exact", "assets/index.android.bundle"),
    ]),
    (".NET (Xamarin/MAUI)", [
        ("libmonodroid.so", "lib", "libmonodroid.so"),
        ("libmonosgen-2.0.so", "lib", "libmonosgen-2.0.so"),
        ("assemblies/", "prefix", "assemblies/"),
        ("assemblies blob", "regex", r"^lib/[^/]+/libassemblies\..*\.blob\.so$"),
    ]),
    ("Unity", [
        ("libunity.so", "lib", "libunity.so"),
        ("unity data", "prefix", "assets/bin/Data/"),
    ]),
    ("Unreal Engine", [
        ("libUE4.so", "lib", "libUE4.so"),
        ("libUnreal.so", "lib", "libUnreal.so"),
    ]),
    ("Godot", [
        ("libgodot_android.so", "lib", "libgodot_android.so"),
    ]),
    ("Cocos", [
        ("libcocos", "regex", r"^lib/[^/]+/libcocos[^/]*\.so$"),
    ]),
    ("NativeScript", [
        ("libNativeScript.so", "lib", "libNativeScript.so"),
    ]),
    ("Qt", [
        ("libQtCore", "regex", r"^lib/[^/]+/libQt[56]Core[^/]*\.so$"),
    ]),
    ("Kotlin/Compose Multiplatform", [
        ("composeResources", "prefix", "assets/composeResources/"),
        ("composeResources (root)", "prefix", "composeResources/"),
    ]),
    ("Web hybrid (Cordova/Ionic/Capacitor)", [
        ("cordova.js", "regex", r"^assets/www/(.*/)?cordova\.js$"),
        ("capacitor.config.json", "exact", "assets/capacitor.config.json"),
        ("cordova plugins", "exact", "assets/www/cordova_plugins.js"),
    ]),
]

# Extra facts about the app, kept next to the framework.
TAGS: list[tuple[str, str, str]] = [
    ("Kotlin", "prefix", "kotlin/"),
    ("Kotlin", "regex", r"^META-INF/.*\.kotlin_module$"),
    ("Jetpack Compose", "prefix", "META-INF/androidx.compose."),
    ("Expo", "lib", "libexpo-modules-core.so"),
    ("Expo", "exact", "assets/app.config"),
    ("Hermes", "lib", "libhermes.so"),
    ("JavaScriptCore", "lib", "libjsc.so"),
    ("IL2CPP", "lib", "libil2cpp.so"),
    # Flutter debug build: Dart kept as a kernel snapshot, no AOT libapp.so
    ("Flutter debug build", "exact", "assets/flutter_assets/kernel_blob.bin"),
]

_COMPILED: dict[str, list] = {}

CMP = "Kotlin/Compose Multiplatform"
CMP_NS = re.compile(r"^(?:assets/)?composeResources/([^/]+)/")
# Parts of a package name that say nothing about who owns it.
_GENERIC = {"com", "org", "net", "io", "dev", "app", "apps", "android", "mobile",
            "uz", "ru", "me", "co", "de", "github", "www", "ad", "pro", "lite", "free"}



def _shown_path(path: str) -> str:
    """Path as written to the output: relative to the working folder when
    inside it, so results do not carry the local user's home folder."""
    p = os.path.abspath(path)
    rel = os.path.relpath(p)
    return p if rel.startswith("..") else rel

def _tokens(name: str) -> set[str]:
    return {t for t in re.split(r"[._\-]+", name.lower()) if len(t) > 2 and t not in _GENERIC}


def _owned_namespace(ns: str, package: str) -> bool:
    """True when a composeResources namespace looks like the app's own module:
    the default `composeapp` module, or a name sharing a token with the package."""
    low = ns.lower()
    return "composeapp" in low or bool(_tokens(ns) & _tokens(package))


def _name_from_path(path: str) -> str:
    base = os.path.basename(os.path.normpath(path))
    for ext in (".apk",) + BUNDLE_EXT:
        if base.lower().endswith(ext):
            return base[: -len(ext)]
    return base


def _compile(rules):
    out = []
    for name, kind, pat in rules:
        out.append((name, kind, re.compile(pat) if kind == "regex" else pat))
    return out


def _match(entry: str, base: str, kind: str, pat) -> bool:
    if kind == "lib":
        return entry.startswith("lib/") and base == pat
    if kind == "prefix":
        return entry.startswith(pat)
    if kind == "exact":
        return entry == pat
    return bool(pat.match(entry))


# ---------------------------------------------------------------- reading

DART_PKG = re.compile(rb"package:([a-z][a-z0-9_]{0,63})/")


def _iter_apks(path: str):
    """Yields (label, ZipFile) for every APK that makes up one app."""
    if os.path.isdir(path):
        for apk in sorted(glob.glob(os.path.join(path, "*.apk"))):
            yield os.path.basename(apk), zipfile.ZipFile(apk)
        return
    if path.lower().endswith(BUNDLE_EXT):
        outer = zipfile.ZipFile(path)
        for info in outer.infolist():
            if info.filename.lower().endswith(".apk"):
                data = outer.read(info)
                yield info.filename, zipfile.ZipFile(io.BytesIO(data))
        return
    yield os.path.basename(path), zipfile.ZipFile(path)


def _base_apk_file(path: str, tmpdir: str) -> str | None:
    """A file path to the base APK, for aapt2."""
    if os.path.isdir(path):
        apks = sorted(glob.glob(os.path.join(path, "*.apk")))
        base = [a for a in apks if os.path.basename(a) == "base.apk"]
        return (base or [a for a in apks if "split" not in os.path.basename(a)] or apks or [None])[0]
    if path.lower().endswith(BUNDLE_EXT):
        with zipfile.ZipFile(path) as outer:
            names = [n for n in outer.namelist() if n.lower().endswith(".apk")]
            pick = [n for n in names if "split" not in os.path.basename(n).lower()
                    and "config." not in os.path.basename(n).lower()] or names
            if not pick:
                return None
            target = os.path.join(tmpdir, "base.apk")
            with open(target, "wb") as f:
                f.write(outer.read(pick[0]))
            return target
    return path


def find_aapt2() -> str | None:
    found = shutil.which("aapt2")
    if found:
        return found
    sdk = os.environ.get("ANDROID_HOME") or os.path.expanduser("~/Library/Android/sdk")
    cands = sorted(glob.glob(os.path.join(sdk, "build-tools", "*", "aapt2")))
    return cands[-1] if cands else None


BADGING = {
    "package": re.compile(r"package: name='([^']*)'"),
    "version_code": re.compile(r"versionCode='([^']*)'"),
    "version_name": re.compile(r"versionName='([^']*)'"),
    "min_sdk": re.compile(r"^(?:sdkVersion|minSdkVersion):'([^']*)'", re.M),
    "target_sdk": re.compile(r"^targetSdkVersion:'([^']*)'", re.M),
    "label": re.compile(r"^application-label:'([^']*)'", re.M),
}


def badging(aapt2: str | None, apk: str | None) -> dict:
    if not aapt2 or not apk:
        return {}
    try:
        out = subprocess.run([aapt2, "dump", "badging", apk], capture_output=True,
                             text=True, errors="replace", timeout=120).stdout
    except Exception:
        return {}
    meta = {}
    for key, rx in BADGING.items():
        m = rx.search(out)
        if m:
            meta[key] = m.group(1)
    return meta


# --------------------------------------------------------------- analysis

def analyze(path: str, aapt2: str | None = None, dart_packages: bool = True) -> dict:
    if not _COMPILED:
        _COMPILED["fw"] = [(fw, _compile(rules)) for fw, rules in FRAMEWORKS]
        _COMPILED["tags"] = _compile(TAGS)

    started = time.time()
    signals: dict[str, set[str]] = {}
    tags: set[str] = set()
    libs: set[str] = set()
    abis: set[str] = set()
    dart: set[str] = set()
    cmp_ns: set[str] = set()
    apk_count = 0
    total_bytes = 0
    errors = []

    try:
        for label, zf in _iter_apks(path):
            apk_count += 1
            with zf:
                libapp = []
                for info in zf.infolist():
                    entry = info.filename
                    total_bytes += info.file_size
                    base = entry.rsplit("/", 1)[-1]
                    if entry.startswith("lib/") and base.endswith(".so"):
                        libs.add(base)
                        parts = entry.split("/")
                        if len(parts) == 3:
                            abis.add(parts[1])
                        if base == "libapp.so":
                            libapp.append(info)
                    for fw, rules in _COMPILED["fw"]:
                        for name, kind, pat in rules:
                            if _match(entry, base, kind, pat):
                                signals.setdefault(fw, set()).add(name)
                    for name, kind, pat in _COMPILED["tags"]:
                        if _match(entry, base, kind, pat):
                            tags.add(name)
                    m = CMP_NS.match(entry)
                    if m:
                        cmp_ns.add(m.group(1))
                if dart_packages and libapp and not dart:
                    libapp.sort(key=lambda i: 0 if "arm64" in i.filename else 1)
                    data = zf.read(libapp[0])
                    dart.update(m.decode() for m in DART_PKG.findall(data))
    except Exception as e:  # unreadable or broken archive
        errors.append(f"{type(e).__name__}: {e}")

    meta = {}
    if aapt2:
        with tempfile.TemporaryDirectory() as tmp:
            meta = badging(aapt2, _base_apk_file(path, tmp))
    package = meta.get("package") or _name_from_path(path)

    # Compose Multiplatform resources can come from a library the app uses
    # (an ad SDK, a UI kit). Count CMP as the app's framework only when some
    # resource namespace belongs to the app itself.
    cmp_own = sorted(ns for ns in cmp_ns if _owned_namespace(ns, package))
    if CMP in signals and not cmp_own:
        del signals[CMP]
        tags.add("Compose Multiplatform library")

    detected = [fw for fw, _ in FRAMEWORKS if fw in signals]
    framework = detected[0] if detected else ("Native" if apk_count and not errors else "Unknown")
    if framework == "Native":
        language = "Kotlin" if "Kotlin" in tags else "Java"
    else:
        language = None

    return {
        "input": _shown_path(path),
        "package": package,
        "label": meta.get("label"),
        "version_name": meta.get("version_name"),
        "version_code": meta.get("version_code"),
        "min_sdk": meta.get("min_sdk"),
        "target_sdk": meta.get("target_sdk"),
        "framework": framework,
        "native_language": language,
        "all_frameworks": detected,
        "signals": {k: sorted(v) for k, v in signals.items()},
        "tags": sorted(tags),
        "abis": sorted(abis),
        "native_libs": sorted(libs),
        "dart_packages": sorted(dart - {"flutter"}) if dart else [],
        "compose_resource_namespaces": sorted(cmp_ns),
        # AOT Flutter app with almost no package: URIs left: built with
        # --obfuscate (names are replaced), so its library list is not usable.
        "dart_obfuscated_likely": bool(framework == "Flutter" and "libapp.so" in libs
                                       and len(dart - {"flutter"}) < 8),
        "apk_count": apk_count,
        "uncompressed_bytes": total_bytes,
        "errors": errors,
        "seconds": round(time.time() - started, 3),
        "tool_version": TOOL_VERSION,
    }


# -------------------------------------------------------------------- CLI

def _is_split_app(folder: str) -> bool:
    """A folder is one app when it holds base.apk (as `adb pull` gives it)."""
    return os.path.isfile(os.path.join(folder, "base.apk"))


def collect_inputs(inputs: list[str]) -> list[str]:
    apps = []
    for item in inputs:
        if os.path.isfile(item):
            apps.append(item)
            continue
        if not os.path.isdir(item):
            print(f"skip (not found): {item}", file=sys.stderr)
            continue
        if _is_split_app(item):
            apps.append(item)  # the folder itself is one split app
            continue
        for name in sorted(os.listdir(item)):
            p = os.path.join(item, name)
            if os.path.isdir(p) and _is_split_app(p):
                apps.append(p)
            elif os.path.isfile(p) and p.lower().endswith((".apk",) + BUNDLE_EXT):
                apps.append(p)
    return apps


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("-o", "--output", required=True, help="JSON Lines output file")
    ap.add_argument("-j", "--jobs", type=int, default=os.cpu_count() or 4)
    ap.add_argument("--no-aapt2", action="store_true", help="skip package metadata")
    ap.add_argument("--no-dart", action="store_true", help="skip Dart package scan")
    ap.add_argument("--resume", action="store_true",
                    help="skip inputs already in the output file and append")
    args = ap.parse_args()

    apps = collect_inputs(args.inputs)
    done = set()
    if args.resume and os.path.exists(args.output):
        with open(args.output) as f:
            done = {json.loads(line)["input"] for line in f if line.strip()}
    apps = [a for a in apps if _shown_path(a) not in done]

    aapt2 = None if args.no_aapt2 else find_aapt2()
    print(f"{len(apps)} apps, {args.jobs} jobs, aapt2: {aapt2 or 'off'}", file=sys.stderr)

    mode = "a" if args.resume else "w"
    n = 0
    with open(args.output, mode) as out, ProcessPoolExecutor(args.jobs) as pool:
        futs = {pool.submit(analyze, a, aapt2, not args.no_dart): a for a in apps}
        for fut in as_completed(futs):
            try:
                rec = fut.result()
            except Exception as e:
                rec = {"input": _shown_path(futs[fut]), "framework": "Unknown",
                       "errors": [f"{type(e).__name__}: {e}"], "tool_version": TOOL_VERSION}
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out.flush()
            n += 1
            if n % 50 == 0 or n == len(apps):
                print(f"  {n}/{len(apps)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
