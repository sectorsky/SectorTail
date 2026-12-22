# SectorTail v0.0.1 Documentation Architecture & Bilingual Synchronization Plan

**Language / 言語**: **English** | [日本語](DOCUMENTATION_PLAN.ja.md)

**v0.0.1 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Documentation Plan](DOCUMENTATION_PLAN.md) | [README Improvement Plan](README_IMPROVEMENT_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Doc Audit](DOCUMENTATION_FINAL_AUDIT.md) | [README Report](README_IMPROVEMENT_REPORT.md) | [Final Doc Index](FINAL_DOCUMENTATION_INDEX.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md) | [Final Cleanup Report](FINAL_CLEANUP_REPORT.md)

> [!NOTE]
> **Historical Phase 0 Snapshot (`2026-11-25`)**: This plan records the Phase 0 documentation blueprint before Phase 7 creation. Links to deleted legacy docs (`docs/CONFIGURATION.md`, `docs/logging.md`, `docs/commenting*.md`, `docs/licensing*.md`, `docs/releasing*.md`, `frontend/public/images/README.md`) were converted to inline code spans (`...`). For final completed statuses (`39` pairs as of `2026-12-02`), see [FINAL_DOCUMENTATION_INDEX.md](FINAL_DOCUMENTATION_INDEX.md) and [DOCUMENTATION_FINAL_AUDIT.md](DOCUMENTATION_FINAL_AUDIT.md).

---

## 1. Documentation Architecture & Naming Conventions

SectorTail's documentation serves both humans and model-agnostic AI coding assistants equally, with complete English/Japanese symmetry:

1. **Repository Root Entry & Governance Pairs** (`*.md` = English default, `*.ja.md` = Japanese counterpart, with bidirectional language links at the top):
   - Human Portal: `README.md` / `README.ja.md`
   - AI Coding Agent Entrypoint: `AGENTS.md` / `AGENTS.ja.md`
   - UI Design Guidelines SSOT: `DESIGN.md` / `DESIGN.ja.md` + [`docs/design-tokens.json`](../../../docs/design-tokens.json)
   - Community & Security Governance: `CONTRIBUTING.md` / `CONTRIBUTING.ja.md`, `SECURITY.md` / `SECURITY.ja.md`, `CODE_OF_CONDUCT.md` / `CODE_OF_CONDUCT.ja.md`, `CHANGELOG.md` / `CHANGELOG.ja.md`, plus [`LICENSE`](../../../LICENSE) and `NOTICE`.
2. **Subdirectory AI Guides (Minimal Scope + Explicit Precedence)**:
   - `backend/AGENTS.md` / `backend/AGENTS.ja.md` — Covers only backend-specific rules (SQLAlchemy async patterns, `joserfc`/`argon2-cffi`, [`backend/core/logging.py`](../../../backend/core/logging.py) logger namespaces, path confinement `resolve_within`, CSRF/auth guards, pytest usage). Explicitly states root `AGENTS.md` takes precedence on any conflict.
   - `frontend/AGENTS.md` / `frontend/AGENTS.ja.md` — Covers only frontend-specific rules (`DESIGN.md` tokens, `dark:` variants, 300-line UI/hook split, `@/lib/logger`, `withCredentials` + CSRF, `@serwist/next` PWA, `data/lang/*.json` i18n keys, Vitest/Playwright). Explicitly states root `AGENTS.md` takes precedence on any conflict.
3. **Permanent Guides (`docs/en/` and `docs/ja/`, 17 symmetric topics = 34 files)**:
   - Migrates and fixes the legacy root/mismatched `docs/CONFIGURATION.md`, `docs/logging.md`, `docs/commenting.md`/`.en.md`, `docs/licensing.md`/`.en.md`, and `docs/releasing.md`/`.en.md` into a single predictable `docs/{en,ja}/<topic>.md` structure so automated tooling can enforce 1:1 parity without suffix ambiguity.
4. **Release Engineering Records (`docs/release/v0.0.1/`)**:
   - Versioned release artifacts (`IMPLEMENTATION_PLAN`, `TEST_PLAN`, `DOCUMENTATION_PLAN`, `README_IMPROVEMENT_PLAN`, `RELEASE_CHECKLIST`, `RISK_REGISTER`, `AUDIT_EVIDENCE` in `.md` / `.ja.md` pairs).

---

## 2. Role-Based Coverage & Grounding Rules

Every guide below is written strictly from verified implemented behavior in `HEAD 636241d` + Phases 1–6 changes. Unimplemented capabilities (Passkeys/WebAuthn, user OAuth SSO login, UPnP/NAT-PMP/tunneling, Hangar/SpigotMC providers, Datapacks management, non-console WebSockets) MUST appear only in an explicit "Known Limitations & Roadmap" section, never documented as working features.

### 2.1 End-User Guides (`docs/{en,ja}/getting-started.md`, `user-guide.md`, `import-and-backup.md`, `automation-and-monitoring.md`, `troubleshooting-and-faq.md`)
- Overview & 16 supported server types across 6 categories (`vanilla`, `bedrock`, `forge`, `neoforge`, `fabric`, `paper`, `purpur`, `folia`, `velocity`, `bungeecord`, `waterdogpe`, `viaproxy`, `geyser_standalone`, `bedrock_connect`, `mc_xbox_broadcast`, `youer`).
- System requirements & platform matrix (Windows 10/11, Ubuntu 22.04/24.04, Docker, Termux Experimental).
- Installation & initial setup (Docker Compose, OS setup/start scripts, first-boot random password + forced `/security` password change).
- Basic operations, console streaming / HTTP fallback, `server.properties`, players, Mods/Plugins (Modrinth/CurseForge), World/Dimension reset & ZIP import/export.
- Import & re-registration (`archive`, `folder`, `directory`, `orphan`), Backup & Restore across all 10 storage backends (`Local`, `S3`, `Google Drive`, `OneDrive`, `Dropbox`, `FTP`, `FTPS`, `SFTP`, `SMB/CIFS`, `WebDAV`), and `BACKUP_ALLOWED_LOCAL_ROOTS`.
- System update & rollback, troubleshooting, and FAQ.

### 2.2 Developer Guides (`docs/{en,ja}/architecture.md`, `development.md`, `api-and-websocket.md`, `database.md`, `testing-and-licensing.md`, `DESIGN.{md,ja.md}`, `CONTRIBUTING.{md,ja.md}`, `glossary.md`)
- System architecture & directory structure (Backend 42 routers, background services, startup supervisor; Frontend 35 routes, 45 hooks, Serwist PWA).
- Development environment setup (unified Python 3.11+, Node.js 20.9+, `.venv`, env vars), debugging workflows, frontend/backend development guides.
- REST API overview & WebSocket ticket protocol (42 routers, hybrid `HttpOnly` Cookie + CSRF / Bearer auth, `X-Reauth-Token`, rate limits, `i18n:` errors).
- Database & migrations (`43` SQLAlchemy models in final `v0.0.1` vs `37` at baseline, SQLite WAL/`foreign_keys=ON`, idempotent `_run_migrations` steps without unused Alembic boilerplate).
- i18n development rules (`data/lang/{en_US,ja_JP}.json`, custom language safety), pastel UI design tokens (`DESIGN.md`, `dream-neon-*`), bilingual coding/commenting rules, testing policy (pytest, Vitest, Playwright, static scripts), and OSS dependency/license generation & SPDX enforcement.

### 2.3 Operations, Maintenance & Release Guides (`docs/{en,ja}/deployment.md`, `operations.md`, `updating-and-rollback.md`, `configuration.md`, `security-model.md`, `CHANGELOG.{md,ja.md}`)
- Production deployment across Ubuntu (`--install-systemd` & systemd units), Windows, Docker (`Dockerfile` / `docker-compose.yml`), Termux Experimental, plus Nginx/Caddy HTTPS + WebSocket Upgrade reverse proxy templates.
- Operations & incident response (8 admin log endpoints, 5 log levels, rotation/archiving, DB maintenance, `SECRET_KEY` rotation caveats, embedded SFTP configuration `SFTP_ENABLED`).
- Updating & Rollback (version SSOT, `.sha256` & CycloneDX SBOM release artifacts, container-mode update behavior, manual ZIP update, CLI `rollback.{sh,bat}` emergency recovery).
- Security architecture (threat model, RBAC/scope/delegation boundaries, MFA policy, archive/ZipSlip/SSRF/JVM defenses, production hardening checklist).

### 2.4 Model- & IDE-Agnostic AI Guide (`AGENTS.md` / `AGENTS.ja.md` + Subdirectory `AGENTS`)
`AGENTS.md` (and `AGENTS.ja.md`) contains zero AI vendor names (no Claude, Gemini, GPT, Codex, etc.), zero IDE product assumptions (no Copilot/Cursor config paths), and zero interactive chat-tool shortcuts. It guarantees direct markdown links to all `13` required areas:
1. Project Purpose & Structure (`README.md`, `architecture.md`)
2. Mandatory Rules & Prohibitions (Security, SSOT, no secrets, no phase comments, standard tooling only)
3. Architecture (`architecture.md`)
4. Functional Specifications (`user-guide.md`, `automation-and-monitoring.md`)
5. API & Database (`api-and-websocket.md`, `database.md`)
6. Development Environment (`development.md`)
7. Testing & Quality Gates (`testing-and-licensing.md`)
8. Security Rules (`security-model.md`)
9. i18n Update Rules (`development.md#internationalization-i18n`)
10. UI & Design Tokens (`DESIGN.md`, `docs/design-tokens.json`)
11. Licensing & SPDX Attribution (`testing-and-licensing.md`, `NOTICE`)
12. Bilingual Doc Sync Rules (`docs/en/index.md`, `scripts/check_docs_sync.py`)
13. Release & Update Whitelist Rules (`updating-and-rollback.md`)

**Standard Agent Protocol Sections inside `AGENTS.{md,ja.md}`**:
- **Pre-Work Verification Checklist**: Inspect actual target code and existing behavior before editing so existing features are never regressed.
- **No-Guessing Rule**: Never fabricate APIs, file paths, or test results; ask concise clarifying choices when user policy input is genuinely needed.
- **Inaccessible Information / Tool / Permission Reporting Format**: Require explicit `[Unverified: <what could not be verified>, reason: <missing tool/permission/hardware>, how to verify: <exact command or manual check>]` reporting; strictly forbid reporting unexecuted checks as passes.
- **Standard Completion Report Template**: Structured file list, change summary, exact commands executed and verbatim counts, security/i18n/bilingual sync checks, and unverified items.

---

## 3. Master Bilingual Correspondence Table (Root, Subdirs, `docs/{en,ja}/`, `docs/release/v0.0.1/`)

*(Historical baseline snapshot from Phase 0; see [FINAL_DOCUMENTATION_INDEX.md](FINAL_DOCUMENTATION_INDEX.md) for the live post-audit correspondence table covering all `39` synced pairs.)*

| English File | Japanese File | Target Audience | Purpose | Update Ownership & Trigger | Status | Last Sync Verified |
|---|---|---|---|---|---|---|
| `README.md` | `README.ja.md` | All Visitors, Users, Devs | Primary human repository entry & 6-persona hub | Maintainer / Release & feature changes | Planned (Phase 7) | Pending |
| `AGENTS.md` | `AGENTS.ja.md` | AI Coding Agents, Contributors | Model-agnostic 13-domain engineering rulebook | Maintainer / Rule, stack, or script changes | Planned (Phase 7) | Pending |
| `backend/AGENTS.md` | `backend/AGENTS.ja.md` | Backend AI / Devs | FastAPI, async DB, auth/security, pytest rules | Maintainer / Backend architecture changes | Planned (Phase 7) | Pending |
| `frontend/AGENTS.md` | `frontend/AGENTS.ja.md` | Frontend AI / Devs | Design tokens, 300L split, CSRF, Playwright rules | Maintainer / Frontend architecture changes | Planned (Phase 7) | Pending |
| `DESIGN.md` | `DESIGN.ja.md` | Frontend Devs, Designers | UI design guidelines & tokens (`dream-neon-*`) | UI Author / Every `globals.css` change | Planned (Phase 7) | Pending |
| `CONTRIBUTING.md` | `CONTRIBUTING.ja.md` | External Contributors | Issue policy, copyright policy, code/doc rules | Maintainer / Governance changes | Planned (Phase 7) | Pending |
| `SECURITY.md` | `SECURITY.ja.md` | Security Researchers, Users | Vulnerability reporting & supported versions | Maintainer / Security contact or scope change | Planned (Phase 7) | Pending |
| `CODE_OF_CONDUCT.md` | `CODE_OF_CONDUCT.ja.md` | Community | Contributor Covenant participation standards | Maintainer / Policy update | Planned (Phase 7) | Pending |
| `CHANGELOG.md` | `CHANGELOG.ja.md` | Users, Operators | Version history starting at `v0.0.1` | Release Manager / Every release tag | Planned (Phase 7) | Pending |
| `docs/en/index.md` | `docs/ja/index.md` | All Readers | Complete topic index & live EN/JA sync matrix | Doc Owner / Any `docs/` add/rename/delete | Planned (Phase 7) | Pending |
| `docs/en/getting-started.md` | `docs/ja/getting-started.md` | Users, Installers | OS/Docker prerequisites, setup & bootstrap admin | Feature/Installer Owner | Planned (Phase 7) | Pending |
| `docs/en/user-guide.md` | `docs/ja/user-guide.md` | End Users | 16 server types, console, files, players, mods, worlds | Feature Owner / UI or server capability change | Planned (Phase 7) | Pending |
| `docs/en/import-and-backup.md` | `docs/ja/import-and-backup.md` | Users, Operators | Server import, backup profiles, 10 destinations, restore | Storage/Import Owner | Planned (Phase 7) | Pending |
| `docs/en/automation-and-monitoring.md` | `docs/ja/automation-and-monitoring.md` | Users, Operators | Scheduler, dry-run, metrics, alerts, Discord/SMTP | Automation/Metrics Owner | Planned (Phase 7) | Pending |
| `docs/en/deployment.md` | `docs/ja/deployment.md` | Operators, Installers | Ubuntu systemd, Windows, Docker, Termux, Reverse Proxy | Ops/Infra Owner | Planned (Phase 7) | Pending |
| `docs/en/operations.md` | `docs/ja/operations.md` | Operators | Daily ops, logging API/archives, SFTP, DB care, recovery | Ops Owner | Planned (Phase 7) | Pending |
| `docs/en/updating-and-rollback.md` | `docs/ja/updating-and-rollback.md` | Operators, Release Mgrs | Online `.sha256` updates, ZIP/Docker updates, rollback, SSOT | Release/Updater Owner | Planned (Phase 7) | Pending |
| `docs/en/troubleshooting-and-faq.md` | `docs/ja/troubleshooting-and-faq.md` | Users, Operators | Health gate, ports, WS polling, Java, Termux, FAQ | Support/Maintainer | Planned (Phase 7) | Pending |
| `docs/en/architecture.md` | `docs/ja/architecture.md` | Developers, AI Agents | System design, modules, background tasks, supervisor | Architect | Planned (Phase 7) | Pending |
| `docs/en/development.md` | `docs/ja/development.md` | Developers, AI Agents | Dev setup, debugging, commenting, i18n rules | Dev Owner | Planned (Phase 7) | Pending |
| `docs/en/api-and-websocket.md` | `docs/ja/api-and-websocket.md` | Developers | 42 REST routers, Cookie/CSRF auth, WS ticket, errors | Backend API Owner | Planned (Phase 7) | Pending |
| `docs/en/database.md` | `docs/ja/database.md` | Developers | `38` ORM models at authoring time (37 baseline + 1), SQLite WAL, lightweight migrations | Backend DB Owner | Planned (Phase 7) | Pending |
| `docs/en/configuration.md` | `docs/ja/configuration.md` | Installers, Operators, Devs | All `.env` keys, `app-info.json` SSOT, precedence | Config Owner / Any `Settings` key change | Planned (Phase 7) | Pending |
| `docs/en/security-model.md` | `docs/ja/security-model.md` | Operators, Auditors, Devs | Threat model, RBAC, MFA, SSRF, archive/JVM bounds | Security Owner | Planned (Phase 7) | Pending |
| `docs/en/testing-and-licensing.md` | `docs/ja/testing-and-licensing.md` | Developers, QA | pytest/Vitest/Playwright, linters, OSS license sync | QA/Legal Owner | Planned (Phase 7) | Pending |
| `docs/en/glossary.md` | `docs/ja/glossary.md` | Translators, AI, Devs | Controlled EN/JA terminology & invariant identifiers | Doc Owner / Any new domain term | Planned (Phase 7) | Pending |
| [`docs/release/v0.0.1/IMPLEMENTATION_PLAN.md`](IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](IMPLEMENTATION_PLAN.ja.md) | Release Mgrs, AI, Devs | Phased release execution specification | Release Mgr / Plan updates | Complete (Phase 0) | 2026-11-25 |
| [`docs/release/v0.0.1/TEST_PLAN.md`](TEST_PLAN.md) | [`TEST_PLAN.ja.md`](TEST_PLAN.ja.md) | QA, Devs | Automated & cross-OS QA matrix | QA Owner / Test additions | Complete (Phase 0) | 2026-11-25 |
| [`docs/release/v0.0.1/DOCUMENTATION_PLAN.md`](DOCUMENTATION_PLAN.md) | [`DOCUMENTATION_PLAN.ja.md`](DOCUMENTATION_PLAN.ja.md) | Technical Writers, AI | Doc architecture & sync tracking | Doc Owner / Doc changes | Complete (Phase 0) | 2026-11-25 |
| [`docs/release/v0.0.1/README_IMPROVEMENT_PLAN.md`](README_IMPROVEMENT_PLAN.md) | [`README_IMPROVEMENT_PLAN.ja.md`](README_IMPROVEMENT_PLAN.ja.md) | Maintainers | Human portal wireframe & assets | Doc Owner | Complete (Phase 0) | 2026-11-25 |
| [`docs/release/v0.0.1/RELEASE_CHECKLIST.md`](RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](RELEASE_CHECKLIST.ja.md) | Release Mgrs | Go/No-Go sign-off checklist | Release Mgr / Phase 8–9 | Complete (Phase 0) | 2026-11-25 |
| [`docs/release/v0.0.1/RISK_REGISTER.md`](RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](RISK_REGISTER.ja.md) | Maintainers, Security | Risk tracking & mitigations | Risk Owner / Phase 1–8 | Complete (Phase 0) | 2026-11-25 |
| [`docs/release/v0.0.1/AUDIT_EVIDENCE.md`](AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](AUDIT_EVIDENCE.ja.md) | Auditors, Maintainers | Baseline audit citations (`HEAD 636241d`) | Auditor / Reference snapshot | Complete (Phase 0) | 2026-11-25 |

---

## 4. Automated One-Sided Update Detection & Glossary Rules

### 4.1 `scripts/check_docs_sync.py` Checks (Added Phase 6, Enforced Phase 7+)
1. **Symmetric Pair Presence**: Every English doc in the correspondence map MUST have its Japanese pair on disk (`docs/en/*` === `docs/ja/*`, root pairs, subdirectory pairs, `docs/release/v0.0.1/*`).
2. **Bidirectional Switcher & Link Validity**: Every doc carries a top switcher link to its counterpart, and every relative `[...](...)` link resolves to an existing file on disk.
3. **Structural Parity**: H1 count equals `1` and H2 section count + fenced code-block count match across EN/JA pairs (`--strict`).
4. **One-Sided Git Diff Guard (`--check-git-diff`)**: In CI PR/push checks, if one file of a bilingual pair is modified in a commit range while its counterpart is untouched, CI fails cleanly with an explicit reminder (unless an explicit `[docs-sync-exempt]` rationale is approved).

### 4.2 Glossary & Invariant Identifier Rules
`docs/{en,ja}/glossary.md` defines immutable technical identifiers that MUST NEVER be translated differently across languages: CLI script filenames, `.env` keys (`APP_PORT`, `SECRET_KEY`, `SFTP_ENABLED`, `BACKUP_ALLOWED_LOCAL_ROOTS`), HTTP routes (`/api/health`, `/api/console/{server_id}/ws-ticket`), DB model/table names, i18n dot-keys, and design tokens (`dream-neon-pink`, `.card-puffy`, `.btn-puffy*`).

---

## 5. Remediation Map for Audited Documentation Defects

| Audited File | Defect Observed (`[Verified]`) | Phase 7 Resolution |
|---|---|---|
| [`README.md`](../../../README.md#L13-L196) | JA-only; cites nonexistent `scripts/reencrypt_oauth_secrets.py` (L82); lists 6/16 server types (L13); outdated `start-*-prod.sh` / `design-lint.yml` claims; wrong `HOST` var (L46); unlinked `docs/` | Split into `README.md` (EN) + `README.ja.md` (JA); fix all links, vars, 16 types, supervisor behavior, and Mojang disclaimer |
| [`AGENTS.md`](../../../AGENTS.md#L3-L75) | JA-only; lists vendor/IDE tools & missing `.github/copilot-instructions.md` / `.cursor/rules`; chat copy-paste workflow; wrong path `frontend/src/generated/app-info.json` (L75); legacy `旧憲法` wording | Split into model-agnostic `AGENTS.{md,ja.md}` + `backend/`/`frontend/` sub-guides; fix path to `frontend/src/lib/appInfo.generated.json`; link all 13 topics |
| [`DESIGN.md`](../../../DESIGN.md) & [`docs/design-tokens.json`](../../../docs/design-tokens.json) | Uses `neon-*` instead of [`globals.css`](../../../frontend/src/app/globals.css#L21-L25) `dream-neon-*`; documents 7 status dots vs 5 implemented; omits `.custom-scrollbar`; pre-release notes | Update tokens to `dream-neon-*`, match 5 status states, add `.custom-scrollbar`, remove pre-release notes, add English `DESIGN.md` & Japanese `DESIGN.ja.md` |
| `docs/CONFIGURATION.md` (`#L30-L62`, legacy) | JA-only; claims `APP_DEBUG=false` hides Swagger (L62, false at baseline—fixed in Phase 2); wrong `scripts/sync-app-info.js` path (L30) | Migrate to `docs/{en,ja}/configuration.md`; align with Phase 2/3/5 env vars and fix `frontend/scripts/sync-app-info.js` |
| `docs/logging.md` (`#L57-L219`, legacy) | JA-only; omits 6 of 8 admin log endpoints; inaccurate runtime `PATCH /settings` `DEBUG` behavior; references `backend/.venv` | Migrate to `docs/{en,ja}/operations.md` covering all 8 endpoints, exact handler levels, and root `.venv` |
| `docs/commenting.md` / `.en.md` (legacy) | Missing mutual EN/JA links | Migrate to `docs/{en,ja}/development.md` (or standalone linked section) with `check_comments.py --strict` updates |
| `docs/licensing.md` / `.en.md` (legacy) | Claims license UI is separate task (L176); claims Node extraction is direct-only; cites `backend/.venv` & `アプローチA` | Migrate to `docs/{en,ja}/testing-and-licensing.md` aligned with actual `AboutAppModal`, `NOTICE`, SPDX, and SBOM |
| `docs/releasing.md` / `.en.md` (legacy) | Cites `frontend/src/generated/app-info.json` (L39); narrower `ruff` path (L28); EN lacks offline dependency note | Migrate to `docs/{en,ja}/updating-and-rollback.md` with `.sha256`, CycloneDX SBOM, and container-mode updates |
| [`.github/pull_request_template.md`](../../../.github/pull_request_template.md#L5-L7) | `[CONTRIBUTING.md](CONTRIBUTING.md)` relative path broken from `.github/`; checklist JA-only | Update to `../CONTRIBUTING.md` / `../CONTRIBUTING.ja.md` and full bilingual checklist |
| `frontend/public/images/README.md` (legacy) | Exposed at `/images/README.md`; lists 14/26 SVGs; mislabels `icon-pwa.svg` as rocket; contradictory `2026-08-31` notes | Removed in Phase 1 (asset inventory moved cleanly into `DESIGN.{md,ja.md}`) |
