# Portable capstone delivery

User-approved outcome: iOS excluded. Preserve the deployed Site and Android APK; ship latest source, Docker/PostgreSQL reproducibility, GitHub review branch, README and a truthful final report. No existing GitHub branches or files are deleted, no main merge or production replacement.

Approaches considered: D1 fits the existing Worker but ties reproduction to its host. PostgreSQL + Node + Docker Compose supports third-party execution and was selected in conversation. Reuse the React dashboards and pure API handlers rather than rewrite UI or medical rules.

Portable service: Vite builds the existing React UI with a small browser entrypoint; Node 24 serves static files and existing API handlers. PostgreSQL stores normalized institutions, query snapshots, bounded raw public API responses, collection outcomes and timestamps. Exact-query fresh snapshots are read from SQL; stale snapshots never silently replace failed requests. NULL remains unknown. A snapshot cache is not proof of medical freshness. Source timestamps and collection timestamps remain distinct.

Default demo mode uses clearly named synthetic institutions, no real phones, no live route/navigation/AI requests. Live mode requires user-supplied keys. Fixtures and real records are separated by mode in SQL. No user/patient records, conversations, route origins or credentials are persisted. Raw collection provenance excludes query strings and auth headers; retention defaults to 7 days. SQL persistence is transactional. Partial records do not erase known institution metadata.

Docker Compose starts PostgreSQL 17 and app; healthcheck, automatic idempotent migration, persistent named volume, loopback default port. Optional Caddy production override supplies HTTPS using operator's domain and cloud VM. Deployment instructions do not assert a new cloud VM was provisioned.

Deliverables: README with clean-clone procedure and env template, SQL schema/data lifecycle, architecture, final report, contribution worksheet (unverified human work left explicit), test ledger, CI, source release archive. Keep original Sites configuration and source behavior; APK continues using existing host. Test fresh database, restart persistence, demo/live separation, failure rollback, missing keys, expired snapshots, routing failures, invalid inputs, secret exclusion, Docker health and original tests.
