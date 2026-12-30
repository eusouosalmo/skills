# Sources

Written from scratch, from the pages below, opened on 2026-12-29. The link of each rule is beside it in `references/`.

## Rules

- **Google Play**: the Play Console help pages (`support.google.com/googleplay/android-developer`), the Developer Program Policies in force since 2026-12-09, and developer.android.com.
- **Apple**: the App Review Guidelines of 2026-10-16, App Store Connect help, and developer.apple.com.
- **Brazil**: the texts of the laws and of the decree at planalto.gov.br, the ANPD's questions and answers of 2026-07-30, Portaria MJSP 1.048/2025 and the 5th edition of the rating guide.

## The method

- "Proof or unknown", the third-party terms and the second reader come from the seed case in `evals/corrections.md`.
- **Build it or take it out**, for what the app promises and lacks: App Review Guidelines, 2.1, 2.3.1 and 2.5.19, and Google Play's policies on deceptive behaviour and minimum functionality.
- The 60 days after which a page is read again are a choice of the author. No source sets a number.

## The script

`scripts/inspect_build.py` reads the bundle's and the package's own files with Python's standard library. The formats: [app bundle](https://developer.android.com/guide/app-bundle/app-bundle-format), [protobuf wire format](https://protobuf.dev/programming-guides/encoding/), [16 KB pages](https://developer.android.com/guide/practices/page-sizes), [Info.plist](https://developer.apple.com/documentation/bundleresources/information-property-list). A library's name found in the code proves that it is there. Not finding it proves nothing: R8 may rename it.
