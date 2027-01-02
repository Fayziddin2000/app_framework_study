# App framework study

Research code and data for the paper *"Flutter on a Par with Native: An
APK-Level Study of Development Framework Adoption among Uzbek-Made Android
Apps"* (Fayziddin Buriyev, in preparation). See [PLAN.md](PLAN.md) for the
research questions and method, and [paper/](paper/) for the draft.

## Tools

The detector and analysis scripts need Python 3.9+ and the standard library;
`aapt2` and `apksigner` come from the Android SDK build-tools. The Google Play
scripts also need `google-play-scraper` (`python3 -m venv .venv && .venv/bin/pip
install google-play-scraper`), and `apkpure_fetch.py` needs
[apkeep](https://github.com/EFForg/apkeep).

| Script | What it does |
|---|---|
| `tool/fwscan.py` | Reads APKs (also split APKs and .xapk/.apks bundles) and finds the framework, signals, native libraries, Dart packages and SDK levels. Output: JSON Lines. |
| `tool/summarize.py` | Turns fwscan output into CSV tables and a Markdown summary. |
| `tool/fdroid_labels.py` | Ground-truth labels from F-Droid build recipes. |
| `tool/fdroid_sample.py` | Stratified sample of labelled F-Droid apps, downloads the APKs. |
| `tool/evaluate.py` | Precision, recall, F1 and confusion matrix against the labels. |
| `tool/uz_play_list.py` | Finds Uzbek-made apps on Google Play through search and developer details. |
| `tool/uz_top.py` | Top 10 Uzbek-made apps per category by installs. |
| `tool/global_play_list.py` | Global comparison sample: top 10 apps per category (US store). |
| `tool/apkpure_fetch.py` | Downloads apps from APKPure and verifies signatures, splits and the Google Play source stamp. |
| `tool/compare_report.py` | Uzbek vs global comparison with Fisher's exact tests. Output: `results/uz_vs_global.md`. |
| `tool/openalex_search.py` | Reproducible literature search in OpenAlex (see `litreview/`). |
| `tool/uz_report.py` | Framework shares with 95% Wilson intervals and install-weighted shares. |
| `tool/pull_phone.sh` | Pulls installed apps (base and split APKs) from a phone over adb. |

## Data

- `data/fdroid_labels.csv`, `data/fdroid_apks/sample.csv`: ground truth and the evaluated sample.
- `data/uz_apps.csv`: Google Play metadata of all apps found (collected December 2026).
- `data/uz_top10.csv`: the top-10 Uzbek-made apps per category.
- `data/uz_apks/verify.csv`: download and signature-check result per app.
- `results/`: detector output (`*.jsonl`), accuracy, framework shares and the top lists.

APK files are not redistributed. Four of the analysed apps were taken from a
personal phone; that phone's app list is not published.

## Reproduce the accuracy check

```bash
git clone --depth 1 --filter=blob:none --sparse https://gitlab.com/fdroid/fdroiddata.git
(cd fdroiddata && git sparse-checkout set metadata)
python3 tool/fdroid_labels.py fdroiddata/metadata -o data/fdroid_labels.csv
curl -o data/raw/index-v2.json https://f-droid.org/repo/index-v2.json
python3 tool/fdroid_sample.py data/fdroid_labels.csv data/raw/index-v2.json \
    --per-label 20 --native 40 --seed 1 -d data/fdroid_apks
python3 tool/fwscan.py data/fdroid_apks -o results/fdroid.jsonl
python3 tool/evaluate.py data/fdroid_apks/sample.csv results/fdroid.jsonl \
    --md results/accuracy.md
```

## Reproduce the Uzbek study

```bash
.venv/bin/python tool/uz_play_list.py -o data/uz_apps.csv
.venv/bin/python tool/uz_top.py data/raw/play_cache.jsonl -o data/uz_top10.csv --md results/uz_top10.md
python3 tool/apkpure_fetch.py data/uz_top10.csv -d data/uz_apks -o data/uz_apks/verify.csv
python3 tool/fwscan.py data/uz_apks -o results/uz.jsonl -j 8
python3 tool/uz_report.py --md results/uz_frameworks.md

# global comparison sample
.venv/bin/python tool/global_play_list.py -o data/global_top10.csv --md results/global_top10.md
python3 tool/apkpure_fetch.py data/global_top10.csv -d data/global_apks -o data/global_apks/verify.csv
python3 tool/fwscan.py data/global_apks -o results/global.jsonl -j 8
python3 tool/compare_report.py --md results/uz_vs_global.md
```

## License

Code: MIT (see [LICENSE](LICENSE)). Data and results: CC BY 4.0.
