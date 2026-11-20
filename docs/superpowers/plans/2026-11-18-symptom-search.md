# Symptom-assisted search Implementation Plan

> For agentic workers: apply executing-plans; independent modules may run in parallel with explicit file ownership, then review the integrated implementation.

Goal: symptom-assisted public institution lookup on web and Android 0.1.2.
Architecture: local structured intent, controlled follow-up choices, public API results, optional existing AI guide. Share React UI and carry query context to dashboards.
Tech: React/TypeScript, JS pure modules, Capacitor, Worker.
Spec: ../specs/2026-11-18-symptom-search-design.md

## Global constraints
- Existing site origin and APIs; no new keys, dependencies, or clinical claims.
- Preserve previous trial APKs and backup branch.
- No free-form model-generated search parameters or facilities.

## Review focus
- Explanation/negation interpreted as search; explicit region ignored.
- Red-flag phrasing and ambiguous/multiple symptom groups routed routinely.
- AI outage disables public-data search; canceled query returns stale results.
- Native Origin/status/timeout failures.
- Dashboard loses location or source query; source data fails/partial/missing coordinates.

## Tasks
- [x] 1. Intent module and tests. Extend searchTargets to er/internal/pediatric/dental/skin/ent/orthopedic/eye/obgyn/general/pharmacy/aed. conversationSearch(messages) returns null (guide conversation) or {action:'search'|'clarify'|'urgent'|'cancel',target?:string,urgent:boolean,note:string,question?:string,choices?:string[],region?:string,district?:string}. Preserve searchShortcut compatibility for existing test cases. Test review findings, explanation/negation, regions, follow-up, unsupported place and concerning symptoms before implementation.
- [x] 2. Native/backend connection and tests: allow /api/assistant, fixed native Origin https://localhost, accept only known web/native origins, preserve secret-only server behavior, reject unknown/missing origins, keep deadlines. No new auth token embedded in APK.
- [x] 3. Search execution and UI: findChatHospitals supports district and facilities (return hospitals normalized for cards), short result limit with disclosed total; generic onSearch context {target,region,district,point?}; retain captured coordinates and selected region. UI operates independently of model availability; choices, cancellation, timeout, explanations; no late state updates. Tests for public-data search contracts and handoff.
- [x] 4. Validation/review: full node tests, both typechecks, web/mobile builds; bounded existing-service live checks; fresh code review. No actual-phone claim without device testing.
- [ ] 5. APK versionCode 3/versionName 0.1.2, same ID/signing cert, inspect assets; host verified APK alongside older versions, commit/push exact source, save/deploy and download/hash verify.

## Progress / decisions
- Preserved shared source checkout on dedicated feature branch plus baseline backup; existing toolchain paths reused. No new dependencies.
- Parallel ownership: intent/parser and native/backend, root integrates UI/search.
- Reviewer identified six important issues: punctuation warning, explanations/negative search, empty clarification choices, rejected-region correction, choice history scope, dashboard GPS race. All addressed; parser and location race regressions were observed failing then passing.
- No browser automation tool is available in managed environment; no unsupported browser workaround or actual-device claim.
- Existing public endpoint live checks: Busan Haeundae internal medicine, Seoul Jongno pharmacy and AED return named real records.

- Final validation: 95/95 tests, root/mobile typechecks; reviewed fixes verified. APK 0.1.2 same signing certificate, bundled feature validation passed.
