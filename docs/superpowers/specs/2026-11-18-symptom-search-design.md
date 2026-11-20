# Symptom-assisted facility search

User-approved goal: ordinary users describe symptoms, get a short clarification only when necessary, then find real nearby or named-region institutions and call/open directions. Finish web and updated Android trial; retain prior code/artifacts.

Use existing React/Capacitor and public APIs. Keep model for optional site-use explanations; no model-generated facilities or medical diagnoses. Existing server API configuration is retained; no new keys. Deterministic intent and conservative warning detection run locally, including when AI is unavailable. A keyword rule is not a validated triage tool: never describe absence of a match as safe/nonurgent. Display 119 and diagnostic limits clearly.

Approaches: free-form model triage is unsuitable for unverified clinical decisions; expanding only keyword matches leaves ambiguity; use local bounded intent + explicit clarifications/department choice with real API search. This implements the workflow accepted in conversation; detailed implementation choices are engineering decisions.

Flows: urgent warning -> 119 first, optional ER lookup; clear search -> supplied region/district or GPS with manual fallback; ambiguous symptom -> choices; explanation -> static guide or existing AI. Recognize negated department requests and explanations; do not silently discard unsupported place text. Pharmacy/AED use their real endpoint. Search context transfers to the full dashboard with same region/district or captured coordinates.

No diagnoses, prescribing, occupancy/acceptance guarantees, autonomous emergency decisions, persistent patient data, or claims of clinical readiness. No repository-secret changes, Github writes, or iOS IPA. Native API Origin integration retains rejection of unknown origins and fixed HTTPS host. Public AI endpoint remains rate limited; Origin is not authentication.
