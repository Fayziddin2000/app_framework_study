# Paper 1: Cross-platform framework adoption in Android apps (2026)

Working title: *"Flutter, React Native or Native? A 2026 Large-Scale Study of
Cross-Platform Framework and Library Adoption in Android Apps"*

## 1. Related work (check and extend before writing)

- Biørn-Hansen et al., "The Use of Cross-Platform Frameworks for Google Play
  Store Apps", HICSS 2022. 661,705 apps (data from about 2020), 13 frameworks.
  About 15% of apps were cross-platform. **This is the main paper to compare
  against.**
- Biørn-Hansen et al., "An empirical investigation of performance overhead in
  cross-platform mobile development frameworks", EMSE 25(4), 2020.
- Zeier, "Identifying Frameworks in Android Applications using binary code
  function similarity", TU Wien thesis, 2024 (524 labelled apps).
- Telegram underground-app study (arXiv 2408.03482): Flutter 39.0% there
  against 4.88% in regular apps.

Search further on Google Scholar and Scopus: "cross-platform" AND
("Android" OR "mobile") AND ("empirical" OR "large-scale"), 2021-2026.

## 2. What is new in this paper

1. **Fresh data (2026).** The market changed after 2020: Flutter grew,
   React Native moved to the New Architecture, Xamarin became .NET MAUI,
   Kotlin/Compose Multiplatform appeared.
2. **Library level, not only framework level.** Which Dart packages Flutter
   apps actually ship (state management, networking, storage, Firebase).
   Earlier work stopped at the framework.
3. **A validated open tool.** `fwscan` with precision and recall measured on
   apps whose source code is known (F-Droid), published with the paper.
4. **Optional regional slice.** Apps popular in Uzbekistan/Central Asia
   against the global set. No earlier study covers this region.

## 3. Research questions

- **RQ1.** How common is each framework in Android apps in 2026, and how has
  this changed since about 2020?
- **RQ2.** Does adoption differ by app category, popularity and app size?
- **RQ3.** Which libraries do Flutter apps use, and how concentrated is the
  ecosystem (top 10 packages, Firebase, state management)?
- **RQ4.** How accurate is static APK-based framework detection?
- **RQ5 (optional).** Does the Uzbek market differ from the global one?

## 4. Method

1. **Tool:** `tool/fwscan.py` reads APKs (no running needed), records every
   signal it used, native libraries, Dart packages and SDK levels.
2. **Ground truth for RQ4:** F-Droid apps, where the framework is known from
   the build recipe (fdroiddata) and the source repository. Measure precision,
   recall and F1 per framework.
3. **Main dataset:** AndroZoo (academic access, millions of APKs with Google
   Play metadata). Sample stratified by year and by download count.
4. **Pilot:** the apps on our own test phone (about 130), to tune the rules.
5. **Statistics:** shares with 95% confidence intervals, chi-squared tests
   for RQ2, trend over the years for RQ1.
6. **Threats to validity:** obfuscation, apps with several frameworks
   (hybrid), sampling bias of the dataset.

## 5. Paper outline (IMRaD, about 12-16 pages)

1. Introduction (problem, RQs, contributions)
2. Background (how each framework packs an APK) and related work
3. Method (tool, datasets, ground truth)
4. Results (RQ1-RQ5, tables and figures)
5. Discussion (what it means for developers and researchers)
6. Threats to validity
7. Conclusion; data and tool availability

## 6. Target journals (check the quartile on scimagojr.com before sending)

- IEEE Access
- PeerJ Computer Science
- Applied Sciences / Electronics / Future Internet (MDPI)
- Software: Practice and Experience; Journal of Systems and Software
  (higher tier, slower)

## 7. Steps

- [x] Detection tool `fwscan` and summary script
- [x] Pilot on the phone's apps (73 apps)
- [x] F-Droid ground truth and accuracy (145 apps, accuracy 0.945)
- [ ] AndroZoo access request (needs a university e-mail)
- [ ] Main dataset run
- [ ] Analysis, figures, writing
- [x] Uzbek app list (8,316 apps, 1,131 Uzbek-made) and top 10 per category (243)
- [x] APKPure download with signature checks; 174 apps analysed
- [x] First draft of the paper: paper/main.tex (Uzbek-market scope)
