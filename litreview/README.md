# Systematic literature search (OpenAlex)

Run on 27 December 2026 with `python3 tool/openalex_search.py -o litreview/openalex_records.csv`.

**Search string** (titles and abstracts, publication years 2018–2026):

```
("cross-platform" OR "cross platform" OR Flutter OR "React Native" OR "Kotlin Multiplatform" OR Xamarin)
AND (Android OR mobile)
AND (empirical OR "large-scale" OR "app store" OR "Google Play" OR APK OR "in the wild")
```

**Inclusion:** an empirical study (or a review of empirical studies) of cross-platform
mobile development frameworks: their adoption in app stores, analysis of shipped apps,
developers' experience, or controlled comparisons of performance and quality.

**Exclusion:** papers that only build an app with a framework; overviews or opinion
pieces without data; protocols without results; non-English papers; dissertations,
datasets, software records and other non-paper types; duplicates.

## Flow (PRISMA)

| Step | Records |
|---|---:|
| Found in OpenAlex | 546 |
| Removed automatically (type, language, duplicate) | 158 |
| Screened by title | 388 |
| Excluded by title | 344 |
| Screened by abstract | 44 |
| Excluded by abstract | 13 |
| **Included** | **31** |

Included studies by theme:

| Theme | Studies |
|---|---:|
| A. Framework adoption in app stores | 4 |
| B. Analysis of shipped apps (security, configuration, reviews) | 3 |
| C. Developer perspective (surveys, Stack Overflow, issues) | 5 |
| D. Controlled performance / quality comparisons | 17 |
| E. Literature reviews | 2 |

Every record with its decision, stage and reason: `screening.csv`.
The first screening was done with an AI assistant. The author then screened a random,
stratified sample of 40 records blind (`second_screener.csv`, instructions in
`SECOND_SCREENER.md`). Agreement: 27 of 40 (67.5%), Cohen's kappa = 0.38
(95% CI 0.10–0.66). All 13 disagreements were resolved by discussion, which changed
five decisions in `screening.csv` (four added, one removed; marked in `reason`).
Both screeners' ratings and the consensus: `second_screener_results.csv`.
