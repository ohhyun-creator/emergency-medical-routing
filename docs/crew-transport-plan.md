# Crew transport implementation plan

Goal: Add a paramedic-oriented transport workspace solely within the ambulance-route tab, while preserving the exact previous screen and baseline source.
Baseline: c984d454ee9ce5b8a60f83e7f4f9d63bc1e5c838, published Sites version 11.

Design: Retain the existing React/Vinext/Leaflet stack. The new default workspace compares up to eight nearby candidates by public resource information and road ETA, records manual contact outcomes, then locks the chosen destination for tracking. A separate, prominently marked synthetic demo exercises the flow without contacting hospital systems. No 119/hospital integration is claimed. Manual records are limited to the open workspace and are not shared with hospitals.

Scope and constraints:
- Only route-tab files, a route-only helper and tests, optional RoadMap props, scoped CSS and rollback documentation change.
- Preserve emergency/clinic screens, medical source data, existing API contracts and public access.
- Preserve old transport component byte-for-byte as transport-legacy.tsx, with an immediate mode switch.
- Keep source backup branch, a full Git bundle, ZIP and existing saved deployment version. Never force-push or remove old versions.
- Use structured resource requirements (general ER, pediatric ER, ICU, OR), not diagnosis or automatic clinical triage. Unknown data remains visible.
- Compare all selected candidates through batches of at most three using the existing /api/routes contract; no fake ETA fallback for live requests.
- Require an explicit manual accepted record matching selected hospital, requirements and demo/live mode before starting a transfer. Never automatically change a locked destination.
- GPS tracking requires explicit start, rejects invalid/outside-Korea/coarse fixes, stops on unmount/legacy switch, and throttles reroutes. Keep last successful route on network failure with a visible stale notice.
- Refresh public hospital data at 60s and selected transfer route at 30s while visible; track rerouting after 200m movement or 150m deviation, with a minimum 10s interval. These are prototype tuning values, not official operational protocols.

Tasks:
1. RED/GREEN domain tests: resource/age evaluation, candidate inclusion before bounding, all-eight routing batches with partial failures/abort, ETA ranking, manual acceptance binding, reroute movement/deviation. Implement lib/crew-transport.mjs.
2. Preserve legacy screen and build new workspace, tracking hook, explicit demo fixtures, scoped styles and optional map-follow support. No source credentials or patient identifiers in the UI.
3. Run node tests, typecheck/build and browser scenarios: live region route, synthetic compare/accept/start/finish, acceptance-required, resource-change invalidation, partial route failure, refresh failures preserve route, GPS move reroute/cleanup, legacy switch and 390px layout.
4. Independent whole-change review; fix material findings with reproductions. Commit and push exact verified source and backup ref, package, publish existing Site, verify production. Keep full baseline available for rollback.

Ruling: The user approved the previously described flow and explicitly asked to implement/test with rollback, so execution continues without another design or publication approval gate.
Ruling: Existing task-only clone is isolated on feature/crew-transport; no additional worktree is needed. Sites helper files are absent; retain the verified ordinary Git/build/archive workflow used in previous deployments.

Verification ledger:
- Baseline 20/20 tests green; Git backup branch, verified full bundle and source ZIP retained.
- Domain RED: 7/7 new tests failed before implementation; GREEN: 27/27 suite passed.
- Browser harness (isolated bundled component, no preview server) passed demo flow, manual acceptance guard, eight-candidate batching/ETA ordering, criteria invalidation, destination lock, GPS rejection, network retention, mobile width and legacy cleanup.
- Independent review found failed reroutes bypassed throttle and old ETA was not labeled after aging. Browser reproduction failed (10 requests vs expected9), and route-freshness RED test failed. Fixed with per-attempt clock, shared route freshness checks and old-ETA labels/ranking. Suite 28/28 green; repeated-failure browser test green.
- Manual acceptance has no invented protocol-based expiry. The UI always shows its timestamp, explicitly requires pre-transfer reconfirmation, supports updating it during transfer, and clears records on criteria changes, transfer completion or screen/data-mode changes. Destination remains locked if a manual status is changed.
- Final component browser checks passed: partial-routing failures are disclosed, repeated failures stay throttled, and aged ETA is labeled and blocks transfer start even without network errors. 390px layout and legacy GPS cleanup passed.
- Real public API check at a simulated Seoul origin: eight actual hospital candidates, three routing batches all HTTP200, no page errors. This validates the information/route APIs, not field GPS accuracy or hospital acceptance.
- Production verification found a Leaflet 1.9.4 delayed zoom completion firing after map removal on rapid screen switches. Reproduced in an isolated browser test (zoom, switch within50ms, wait350ms → _leaflet_pos error). Disabled zoom animation for both route screens and guarded deferred resize callbacks. The same browser regression now passes in both switch directions; full flow and unit suite rechecked before follow-up deployment.
