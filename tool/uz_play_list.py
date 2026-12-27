#!/usr/bin/env python3
"""uz_play_list: build the list of Uzbek apps on Google Play (RQ5).

Google Play has no public "all apps of a country" list, so the list is
collected in two steps:

1. Search Google Play (country=uz) with many queries in Uzbek, Russian
   and English that cover every app category, and collect the app ids.
2. Read each app's details page and keep the apps whose developer is in
   Uzbekistan: developer address, e-mail or website in Uzbekistan, or a
   `uz.` package name. Apps that are only popular in Uzbekistan (WhatsApp,
   Telegram) are kept in a second file for comparison.

Needs: pip install google-play-scraper (an unofficial client of the
public Google Play web pages). Requests are spaced out to stay polite.

Usage:
  python3 uz_play_list.py -o data/uz_apps.csv [--queries extra.txt]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import re
import socket
import sys
import time

# The Play client sets no timeout, so one stuck request would hang forever.
socket.setdefaulttimeout(30)

from google_play_scraper import app as play_app
import urllib.parse
from concurrent.futures import ProcessPoolExecutor

import subprocess

from google_play_scraper.exceptions import NotFoundError
from google_play_scraper.utils import request as _play_request


def fetch(url: str, data: bytes | None = None, headers: dict | None = None,
          timeout: float = 30) -> str:
    """HTTP through curl: this Python's urllib reads Play pages about 30x
    slower than curl (38 s against 1.2 s for one search page)."""
    cmd = ["curl", "-s", "-L", "--compressed", "-m", str(int(timeout)), "-A", "Mozilla/5.0",
           "-w", "\n%{http_code}"]
    for k, v in (headers or {}).items():
        cmd += ["-H", f"{k}: {v}"]
    if data is not None:
        cmd += ["--data-binary", "@-"]
    out = subprocess.run(cmd + [url], input=data if isinstance(data, bytes) else
                         (data.encode() if data else None), capture_output=True).stdout
    body, _, code = out.rpartition(b"\n")
    if code == b"404":
        raise NotFoundError("App not found(404).")
    if not code.startswith(b"2"):
        raise OSError(f"HTTP {code.decode() or 'timeout'} for {url}")
    return body.decode("utf-8", "replace")


def fetch_polite(url: str, data=None, headers=None, timeout: float = 30) -> str:
    """fetch(), waiting and retrying when Google answers 429 (too many requests)."""
    wait = 30
    for attempt in range(6):
        try:
            return fetch(url, data, headers, timeout)
        except OSError as e:
            if "HTTP 429" not in str(e) or attempt == 5:
                raise
            print(f"  429, waiting {wait}s", file=sys.stderr, flush=True)
            time.sleep(wait)
            wait = min(wait * 2, 600)


def _curl_urlopen(obj, timeout=30):
    if isinstance(obj, str):
        return fetch_polite(obj, timeout=timeout)
    return fetch_polite(obj.full_url, obj.data, dict(obj.header_items()), timeout)


_play_request._urlopen = _curl_urlopen  # used by play_app()

APP_LINK = re.compile(r"/store/apps/details\?id=([A-Za-z0-9_.]+)")


def play_search(query: str, lang: str) -> list[str]:
    """App ids on a Google Play search page, in page order. (The client
    library's search hangs on some pages, so the page is read directly.)"""
    url = ("https://play.google.com/store/search?c=apps&gl=uz&hl=" + lang
           + "&q=" + urllib.parse.quote(query))
    html = fetch_polite(url)
    return list(dict.fromkeys(APP_LINK.findall(html)))


def _search_job(job):
    cat, q, lang, delay = job
    time.sleep(delay)
    try:
        return cat, q, lang, play_search(q, lang), None
    except Exception as e:
        return cat, q, lang, None, f"{type(e).__name__}: {e}"


def _details_job(job):
    app_id, delay = job
    time.sleep(delay)
    try:
        return app_id, play_app(app_id, lang="ru", country="uz"), None
    except Exception as e:
        return app_id, None, e

# Queries per category. Brand names are included because Play search
# ranks them first, and generic words in three languages catch the rest.
QUERIES = {
    "finance": ["bank", "банк", "bank ilovasi", "to'lov", "оплата", "платежи", "кошелек",
                "hamyon", "karta", "карта uzcard humo", "kredit", "кредит", "микрозайм",
                "nasiya", "рассрочка", "valyuta kursi", "курс валют", "sug'urta", "страхование",
                "investitsiya", "биржа", "Payme", "Click", "Paynet", "Uzum", "Humo",
                "Uzcard", "Anorbank", "TBC uz", "Kapitalbank", "Agrobank", "Xalq banki",
                "Ipak yo'li", "Hamkorbank", "Davr bank", "Aloqabank", "Asakabank",
                "Turonbank", "Infinbank", "Orient Finans", "Trastbank", "Tenge bank",
                "Octobank", "Ipoteka bank", "Mikrokreditbank", "Universalbank", "Garant bank",
                "Apelsin", "Oson", "Beepul", "Upay", "Paymart", "Alif nasiya", "Zoodpay",
                "solfy"],
    "government": ["davlat xizmatlari", "госуслуги узбекистан", "my.gov.uz", "OneID",
                   "soliq", "налоговая узбекистан", "jarima", "штрафы гаи", "Road24",
                   "YHXBB", "e-imzo", "ЭЦП узбекистан", "pensiya", "kadastr", "notarius",
                   "sud", "prokuratura", "IIV", "MyID", "e-gov uz", "xatlov", "uy-joy",
                   "kommunal to'lov", "коммунальные платежи", "elektr energiya", "gaz hisob",
                   "suv ta'minoti", "EHF", "Mening uyim", "biometrik"],
    "transport": ["taksi", "такси ташкент", "Yandex Go", "MyTaxi", "Uklon", "Fasten",
                  "avtobus", "metro toshkent", "poezd chipta", "Uzrailway", "aviachipta",
                  "Uzbekistan Airways", "avtomobil sotish", "авто объявления узбекистан",
                  "avtoelon", "parkovka", "yo'l harakati", "haydovchilik", "водитель тест ПДД узбекистан",
                  "yuk tashish", "logistika", "kargo", "доставка груза", "Uzum Tezkor", "car rental uz",
                  "AutoDrive", "benzin", "metan zapravka", "Chevrolet uz", "UzAuto"],
    "shopping": ["onlayn do'kon", "интернет магазин узбекистан", "marketplace", "Uzum Market",
                 "OLX uz", "e'lonlar", "объявления", "kiyim", "texnika do'koni", "Texnomart",
                 "Mediapark", "Asaxiy", "Olcha", "Idea uz", "Artel", "Makro", "Korzinka",
                 "Havas", "chegirma", "скидки", "kupon", "dorixona", "аптека ташкент",
                 "Arzon apteka", "kosmetika", "mebel", "qurilish mollari", "Glotr", "Sello",
                 "Zood", "bozor"],
    "food": ["ovqat yetkazib berish", "доставка еды ташкент", "Wolt", "Express24", "Yemak",
             "Bellissimo", "Evos", "Oqtepa lavash", "KFC uz", "Les Ailes", "Max Way", "pizza",
             "restoran", "кафе ташкент", "oziq-ovqat", "produkty", "non", "Aroma bakery", "Safia",
             "Chopar", "Feed Up", "Kfc", "Yandex Eda"],
    "communication": ["messenjer", "мессенджер", "Beeline uz", "Ucell", "Mobiuz", "Uzmobile",
                      "Uztelecom", "Perfectum", "Humans", "internet provayder", "Sarkor",
                      "Turon telecom", "Comnet", "TPS", "Sola", "ishonch telefoni", "aloqa"],
    "education": ["ta'lim", "образование узбекистан", "ingliz tili", "английский язык узбекский",
                  "rus tili", "matematika", "abituriyent", "test DTM", "DTM", "Bilimdon", "kitob",
                  "kutubxona", "audiokitob", "maktab", "eMaktab", "kundalik", "universitet",
                  "IELTS uz", "Najot Ta'lim", "PDP", "dasturlash o'rganish", "Qur'on", "namoz",
                  "islom", "azon", "lug'at", "tarjimon", "uzbek dictionary", "o'zbek tili",
                  "Uzbek keyboard", "lotin kirill"],
    "health": ["shifokor", "врач онлайн ташкент", "klinika", "tibbiyot", "sog'liq", "dori",
               "analiz", "laboratoriya", "Med24", "DoctorUz", "fitnes", "sport zal", "dietolog",
               "homiladorlik", "bolalar shifokori", "stomatologiya"],
    "media": ["yangiliklar", "новости узбекистан", "Kun.uz", "Daryo", "Gazeta.uz", "Qalampir",
              "Uzreport", "TV uz", "televizor", "kino", "фильмы узбекские", "uzbek kino",
              "Allplay", "Itv uz", "Mediabay", "Amediateka uz", "Spec", "musiqa", "uzbek music",
              "radio uz", "podcast uzbek", "uzbek tarjima kino", "multfilm", "Tas-ix"],
    "lifestyle": ["ish qidirish", "работа ташкент", "vakansiya", "HeadHunter uz", "Ishkop",
                  "ko'chmas mulk", "недвижимость ташкент", "kvartira ijara", "uy sotish", "Uybor",
                  "turizm", "туры", "mehmonxona", "ob-havo", "погода узбекистан", "taqvim",
                  "ramazon taqvimi", "to'y", "salon", "sartarosh", "Bron", "kinoteatr", "tadbirlar",
                  "Ticketon", "xarita", "карта ташкента", "navigator", "2GIS", "Yandex Maps"],
    "business": ["biznes", "бухгалтерия узбекистан", "kassa", "онлайн касса", "1C uz", "Didox",
                 "Faktura", "e-faktura", "Soliq servis", "Multibank", "CRM", "ombor", "склад",
                 "dokon dasturi", "Billz", "Smartup", "qarz daftar", "hisob-kitob", "kuryer",
                 "dehqon", "fermer", "agro"],
    "games": ["o'zbek o'yin", "uzbek game", "игра узбекистан", "shashka", "nard", "durak",
              "so'z o'yini", "viktorina uz", "Millioner uz"],
}

UZ_ADDRESS = re.compile(r"uzbekistan|o['ʻ`’]?zbekiston|узбекистан|ўзбекистон|tashkent|toshkent|ташкент"
                        r"|samarkand|samarqand|самарканд|bukhara|buxoro|бухара|namangan|andijan"
                        r"|andijon|fergana|farg['ʻ]?ona|фергана|nukus|qarshi|karshi|navoi|navoiy"
                        r"|termez|termiz|jizzakh|jizzax|urgench|urganch|gulistan", re.I)
UZ_DOMAIN = re.compile(r"(@|//|\.)[a-z0-9.-]*\.uz(/|$)", re.I)

FIELDS = ["app_id", "title", "developer", "developer_country_evidence", "uzbek",
          "min_installs", "real_installs", "score", "ratings", "genre", "genre_id",
          "free", "released", "updated", "version", "developer_email", "developer_website",
          "developer_address", "queries", "collected_at"]


def uz_evidence(d: dict) -> str:
    """Why the developer counts as Uzbek ("" = not Uzbek).

    The developer address on Google Play is the strongest signal. When an
    address is given and it is not in Uzbekistan, the app is made abroad
    even if it has a `uz.` package or a .uz website (Kolesa Group in
    Almaty publishes `uz.avtoelon`, for example): such apps target the
    Uzbek market but are not Uzbek-made, so they are left out.
    """
    addr = (d.get("developerAddress") or "").strip()
    if addr and not UZ_ADDRESS.search(addr):
        return ""
    ev = []
    if d.get("developerAddress") and UZ_ADDRESS.search(d["developerAddress"]):
        ev.append("address")
    if d.get("developerEmail") and UZ_DOMAIN.search(d["developerEmail"] + "/"):
        ev.append("email .uz")
    if d.get("developerWebsite") and UZ_DOMAIN.search(d["developerWebsite"].rstrip("/") + "/"):
        ev.append("website .uz")
    if d["appId"].startswith("uz.") or d["appId"].endswith(".uz"):
        ev.append("package uz")
    return ";".join(ev)


def write_csv(output, found, cache):
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    rows = []
    for app_id, qs in found.items():
        d = cache.get(app_id) or {}
        if d.get("error") or not d.get("title"):
            continue
        ev = uz_evidence(d)
        upd = d.get("updated")
        rows.append({
            "app_id": app_id, "title": d.get("title"), "developer": d.get("developer"),
            "developer_country_evidence": ev, "uzbek": bool(ev),
            "min_installs": d.get("minInstalls"), "real_installs": d.get("realInstalls"),
            "score": d.get("score"), "ratings": d.get("ratings"), "genre": d.get("genre"),
            "genre_id": d.get("genreId"), "free": d.get("free"), "released": d.get("released"),
            "updated": dt.datetime.fromtimestamp(upd, dt.timezone.utc).strftime("%Y-%m-%d") if upd else "",
            "version": d.get("version"), "developer_email": d.get("developerEmail"),
            "developer_website": d.get("developerWebsite"),
            "developer_address": (d.get("developerAddress") or "").replace("\n", ", "),
            "queries": ";".join(sorted(qs)), "collected_at": now,
        })
    rows.sort(key=lambda r: -(r["real_installs"] or r["min_installs"] or 0))
    with open(output, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    uz = [r for r in rows if r["uzbek"]]
    print(f"apps found: {len(rows)}, developer in Uzbekistan: {len(uz)}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--queries", help="file with extra queries, one per line")
    ap.add_argument("--delay", type=float, default=2.0, help="pause before each request")
    ap.add_argument("-j", "--jobs", type=int, default=1, help="parallel requests")
    ap.add_argument("--cache", default="data/raw/play_cache.jsonl",
                    help="app details already fetched (re-runs skip them)")
    args = ap.parse_args()

    queries = [(cat, q) for cat, qs in QUERIES.items() for q in qs]
    if args.queries:
        with open(args.queries) as f:
            queries += [("extra", line.strip()) for line in f if line.strip()]

    # 1. search (results are cached per query, so a re-run continues)
    found: dict[str, set[str]] = {}
    search_cache = args.cache.replace(".jsonl", "_search.jsonl")
    done: set[str] = set()
    os.makedirs(os.path.dirname(search_cache), exist_ok=True)
    if os.path.exists(search_cache):
        with open(search_cache) as f:
            for line in f:
                rec = json.loads(line)
                done.add(rec["key"])
                for a in rec["apps"]:
                    found.setdefault(a, set()).add(rec["tag"])
    jobs = [(cat, q, lang, args.delay) for cat, q in queries for lang in ("ru", "uz")
            if f"{q}|{lang}" not in done]
    with open(search_cache, "a") as sf, ProcessPoolExecutor(args.jobs) as pool:
        for i, (cat, q, lang, apps, err) in enumerate(pool.map(_search_job, jobs), 1):
            if err:
                print(f"  search failed {q!r}/{lang}: {err}", file=sys.stderr, flush=True)
                continue
            for a in apps:
                found.setdefault(a, set()).add(f"{cat}:{q}")
            sf.write(json.dumps({"key": f"{q}|{lang}", "tag": f"{cat}:{q}", "apps": apps},
                                ensure_ascii=False) + "\n")
            sf.flush()
            if i % 25 == 0 or i == len(jobs):
                print(f"  searches {i}/{len(jobs)}, apps {len(found)}", file=sys.stderr, flush=True)

    # 2. details (cached)
    cache: dict[str, dict] = {}
    if os.path.exists(args.cache):
        with open(args.cache) as f:
            for line in f:
                d = json.loads(line)
                cache[d["appId"]] = d
    os.makedirs(os.path.dirname(args.cache), exist_ok=True)
    with open(args.cache, "a") as cf, ProcessPoolExecutor(args.jobs) as pool:
        # Likely Uzbek apps first, so a partial run is already useful:
        # `uz` in the package name, then apps found by more queries.
        def priority(a):
            parts = a.lower().split(".")
            return (0 if "uz" in parts or any(p.startswith("uz") for p in parts) else 1,
                    -len(found[a]))
        todo = [(a, args.delay) for a in sorted(found, key=priority) if a not in cache]
        for i, (app_id, d, e) in enumerate(pool.map(_details_job, todo), 1):
            if e is not None:
                if isinstance(e, (socket.timeout, TimeoutError, OSError)):
                    continue  # network trouble: not cached, tried again next run
                d = {"appId": app_id, "error": f"{type(e).__name__}: {e}"}
            keep = {k: d.get(k) for k in ("appId", "title", "developer", "developerEmail",
                                          "developerWebsite", "developerAddress", "minInstalls",
                                          "realInstalls", "score", "ratings", "genre", "genreId",
                                          "free", "released", "updated", "version", "error")}
            cache[app_id] = keep
            cf.write(json.dumps(keep, ensure_ascii=False) + "\n")
            cf.flush()
            if i % 50 == 0 or i == len(todo):
                print(f"  details {i}/{len(todo)}", file=sys.stderr, flush=True)
            if i % 500 == 0:
                write_csv(args.output, found, cache)

    write_csv(args.output, found, cache)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
