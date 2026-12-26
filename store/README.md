# Play Store release files

- `../fastlane/metadata/android/` holds the store listing in fastlane's standard folder layout: English (`en-US`) and Hindi (`hi-IN`) text, icon, feature graphic, screenshots and release notes.
- `../public/privacy.html` is the privacy policy, served at https://snowfight.kapadiya.tech/privacy.html. Update it before any release that handles data differently. `snow-fight.html`, `support.html` and `terms.html` sit beside it and share `../public/snow-fight/`.
- `make-release-key.ps1` makes the upload key, once. The key stays outside this repository.
- `build-release.ps1` builds the signed `.aab` from the Unity project through `SnowFight.Setup.Bundle`. It gives each build the next version code and refuses the test key.
- `make-art.mjs` makes the feature graphic and frames 1920x1080 game captures as store screenshots, using the fonts and art in `../unity/SnowFight`.
- `tenInchScreenshots/` holds plain 4:3 and 16:10 captures, for tablets and for the foldable screenshots Google asks games for from April 2027.

The full release guide: https://claude.ai/artifact/ErzrhVJiA2v8UAtpNyoycg
