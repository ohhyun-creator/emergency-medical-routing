# Android trial download

Latest: **0.1.3**, versionCode 4. Chatbot explains departments and manual steps, then opens the existing search screen. Chatbot automatic GPS and facility lookup removed; dashboard and ambulance GPS retained.

Download: /downloads/GoldenTime119-android-trial-0.1.3.apk
SHA-256: 9117e9b166941fb2471998e68337adc877e7e1ea9eca01ed3a4ab26bc9b17aae

Same application ID and signing certificate; physical-device UI remains to be checked.

## Previous releases

Previous: **0.1.2**, versionCode 3. Symptom-assisted hospital search with brief
clarification, explicit regions/districts, pharmacy/AED, same-query dashboard
handoff and native assistant API transport. Optional AI explanations use the
existing server configuration; public-data search works without AI availability.

Download: /downloads/GoldenTime119-android-trial-0.1.2.apk
SHA-256: 8b4e0db0554ce1e89049a32d67d2f44bf2d32e6f31914d836463805ebb4f2c92

Same application ID and certificate as previous trial APKs. Unit tests, typechecks,
web/mobile builds, signature and bundled-feature checks passed. Actual phone
installation/GPS/navigation/keyboard interactions still require device testing.
Symptoms are bounded search shortcuts, not validated diagnosis or triage.


The previous trial is 0.1.1 (Android versionCode 2): pharmacy and AED tabs,
regional/nearby search, map links and pharmacy weekly hours. The native HTTP
bridge includes /api/facilities. Package ID and signing certificate match 0.1.0
for an in-place update. Physical-phone installation and new feature checks
remain to be performed by the tester.

Download: /downloads/GoldenTime119-android-trial-0.1.1.apk
SHA-256: cef405261bc27b93e6c85cb897f8c65109d63fd3995b3a79631059fe0986a5e9

The previous artifact below is preserved.

This is the verified 0.1.0 debug APK from the mobile app build, published at
/downloads/GoldenTime119-android-trial-0.1.0.apk so a browser can download it.
It is a trial build, not a store release. Physical-phone GPS/navigation checks
are still required. No patient records or server API credentials are bundled.

SHA-256: e760c1a4baaa7ae1d62081b09198fbdb271b4497dbd5de32d8972d47ce349c8d

The root postbuild step verifies and copies this artifact to dist/client.
It intentionally lives outside public/ so the mobile Vite build does not copy
an APK into the next APK. The original local artifact and source history remain.
