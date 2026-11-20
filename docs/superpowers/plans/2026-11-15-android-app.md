# Android / iOS Trial App Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Deliver an installable Android trial APK reusing the existing React dashboard and public API.

**Architecture:** A separate Capacitor/Vite app in mobile/ bundles the existing React client. A native location adapter supports explicit tracking, while the hosted server retains API secrets. The local WebView bundles assets at its default origin. An explicit native HTTP adapter sends only approved API paths to the hosted server. Kakao navigation uses a hosted /navigate handoff page through the system browser, preserving the already-registered domain on both Android and iOS. Existing web behavior remains the default.

**Tech Stack:** React 19, Vite 8, Capacitor 8, Android, community background-geolocation plugin.

**Spec:** User-approved React + Capacitor approach in this conversation; Android trial APK plus iOS Xcode source, current hospital/acceptance/navigation workflow retained. No app-store publication or clinical-readiness claim.

## Global Constraints
- No REST/NEMC credentials in the app; the configured JavaScript key is public by design.
- User-triggered tracking only, with visible Android notification and stop/unmount cleanup.
- Original web project, saved versions and backups remain usable.
- No patient data collection or automatic hospital acceptance integration.
- Local UI can load offline; live hospital/map/route services require connectivity.

## Review Focus
- Denied/coarse location permissions must preserve the last valid fix and show an error.
- Late native watcher registration after stop must be removed, not leaked.
- APK must contain the actual bundled React UI, not a blank WebView placeholder.
- Kakao navigation handoff must use the fixed registered HTTPS domain, validate coordinates and preserve the hospital name.
- Network aborts and unavailable services must not become stale success updates.

### Task 1: Bundled app and native transport
- [x] Create mobile/package.json, capacitor.config.ts, vite.config.ts, index.html and src/main.tsx; use the shared dashboard.
- [x] Configure native HTTP to the existing server and a distinct Android application ID.
- [x] Add Android project, permissions and tested navigation handling; confirm both web and app bundles build.

### Task 2: Location and lifecycle
- [x] Implement native watch/stop adapter and shared optional runtime contract.
- [x] Keep browser geolocation fallback, validate native fixes and clean up late callbacks.
- [x] Test denied/invalid fixes, start-stop races, request aborts and native handoff bounds.

### Task 3: Build and deliver
- [x] Build debug APK using workspace-local JDK/Android SDK; verify signature and manifest.
- [x] Run regression tests and inspect app bundle; document actual-phone checks and limitations.
- [x] Preserve source remotely and provide APK + source/build instructions. No store upload.

## Verification limits
Android APK verification is recorded in mobile/README.md and the final handoff. No physical phone or iOS/Xcode build available in this Linux workspace.
