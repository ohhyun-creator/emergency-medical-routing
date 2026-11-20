# Kakao Navi handoff

The crew transport screen launches the official Kakao JavaScript SDK 2.8.5
`Kakao.Navi.start` with the selected (or locked) hospital name, longitude (x),
latitude (y), and `coordType: wgs84`. Preparation occurs before the click;
the launch call itself is synchronous. Demo mode never mounts the launcher.
The app uses the phone's current location and calculates its own route.
Launching the app does not change the site's acceptance or transfer state.
The original route screen and the version 11 backup remain available.

## Required owner configuration

1. In Kakao Developers, open the relevant app → 플랫폼 키 → JavaScript 키.
2. Under JavaScript SDK 도메인, register:
   `https://goldentime119-emergency-woh.topbull1.chatgpt.site`
3. Set the Site runtime variable `KAKAO_JAVASCRIPT_KEY` to that JavaScript key.
   It is a browser-public key. Never substitute the REST or Admin key.
4. Publish the configured version and verify on an actual Android/iOS phone.

`GET /api/kakao-navi-config` exposes only this designated public key, with
no-store caching. Missing configuration keeps the button disabled with a
plain-language status. Existing map directions remain a secondary link.
Network/SDK failures have a retry action. The pinned script has SRI matching
the official download. There is no automatic app launch or guessed deep link.

## Phone acceptance checks

- Select a real hospital, tap navigation, and verify its name and coordinates
  in Kakao Navi; repeat after selecting another hospital.
- Lock a destination, update routes, and verify the same hospital is passed.
- Check installed-app and no-app flows on Android and iOS. The official SDK
  opens an installation page when the app is missing.
- Confirm demo mode cannot launch navigation and returning to the website
  does not automatically start an ambulance transfer.

Automated checks cover coordinate order, destination changes, invalid input,
uninitialized SDK, public-config shape, type checking and production build.
They do not establish successful handoff on a physical phone or domain setup.

References:
- https://developers.kakao.com/docs/latest/ko/kakaonavi/js
- https://developers.kakao.com/docs/latest/ko/javascript/getting-started
- https://developers.kakao.com/docs/latest/ko/javascript/download

Pre-change source: 19cf1f2 (saved Site version 16).
Local backup branch: backup/before-kakaonavi-20261114.
