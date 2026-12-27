# fwscan accuracy on F-Droid ground truth

Apps compared: 145 (missing results: 0)

| Framework | Support | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| Flutter | 20 | 1.000 | 1.000 | 1.000 |
| Godot | 20 | 1.000 | 1.000 | 1.000 |
| Kotlin/Compose Multiplatform | 20 | 0.773 | 0.850 | 0.810 |
| Native | 40 | 0.921 | 0.875 | 0.897 |
| Qt | 5 | 1.000 | 1.000 | 1.000 |
| React Native | 20 | 1.000 | 1.000 | 1.000 |
| Web hybrid (Cordova/Ionic/Capacitor) | 20 | 1.000 | 1.000 | 1.000 |

Accuracy: **0.945**, macro F1: **0.958**

## Confusion matrix (rows: truth, columns: fwscan)

| | Flutter | Godot | Kotlin/Compose Multiplatform | Native | Qt | React Native | Web hybrid (Cordova/Ionic/Capacitor) |
|---|---|---|---|---|---|---|---|
| Flutter | 20 |  |  |  |  |  |  |
| Godot |  | 20 |  |  |  |  |  |
| Kotlin/Compose Multiplatform |  |  | 17 | 3 |  |  |  |
| Native |  |  | 5 | 35 |  |  |  |
| Qt |  |  |  |  | 5 |  |  |
| React Native |  |  |  |  |  | 20 |  |
| Web hybrid (Cordova/Ionic/Capacitor) |  |  |  |  |  |  | 20 |

## Disagreements (check by hand)

| Package | Truth | fwscan | Recipe evidence | fwscan signals |
|---|---|---|---|---|
| com.dnfapps.arrmatey | Kotlin/Compose Multiplatform | Native | subdir: composeApp | {} |
| dev.micr0.localmathy | Kotlin/Compose Multiplatform | Native | subdir: composeApp | {} |
| it.fast4x.riplay | Kotlin/Compose Multiplatform | Native | - sed -i -e '/media3.cast/d' ../modules/aypcast/build.gradle.kts ../composeApp/build.gradle.kts | {} |
| com.a10miaomiao.bilimiao | Native | Kotlin/Compose Multiplatform |  | {"Kotlin/Compose Multiplatform": ["composeResources"]} |
| com.android.xrayfa | Native | Kotlin/Compose Multiplatform |  | {"Kotlin/Compose Multiplatform": ["composeResources"]} |
| com.divinelink.scenepeek | Native | Kotlin/Compose Multiplatform |  | {"Kotlin/Compose Multiplatform": ["composeResources"]} |
| com.vectorlogic.blackjackcounter | Native | Kotlin/Compose Multiplatform |  | {"Kotlin/Compose Multiplatform": ["composeResources"]} |
| vadimerenkov.autasker | Native | Kotlin/Compose Multiplatform |  | {"Kotlin/Compose Multiplatform": ["composeResources"]} |

## Manual check of the disagreements (2026-12-25)

- **Labelled Native, fwscan says Compose Multiplatform (5 apps).** The source
  repositories of bilimiao2, XrayFA and Autasker use the
  `org.jetbrains.compose` plugin (GitHub code search: 26, 28 and 49 hits), and
  every one of the 5 APKs ships its own `assets/composeResources/<app>...`
  folder. So the **ground-truth label is wrong** here, not fwscan: the F-Droid
  recipe rule only sees `composeApp` in the build block. card-counter: code
  search found nothing, still to check by hand. scenepeek is on Codeberg,
  still to check by hand.
- **Labelled Compose Multiplatform, fwscan says Native (3 apps).** These APKs
  have no `composeResources` folder. A Kotlin Multiplatform app that keeps no
  Compose resources compiles to ordinary DEX on Android and cannot be told
  apart from a native Kotlin app by packaging alone. Report as a limitation
  (threat to validity), or add a DEX-level check later.

If the 3 confirmed label errors are corrected, accuracy rises from 0.945 to
0.966.
