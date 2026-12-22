# SectorTail v0.0.1 Final Documentation Index

**Language / 言語**: **English** | [日本語](FINAL_DOCUMENTATION_INDEX.ja.md)

**v0.0.1 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Documentation Plan](DOCUMENTATION_PLAN.md) | [README Improvement Plan](README_IMPROVEMENT_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Doc Audit](DOCUMENTATION_FINAL_AUDIT.md) | [README Report](README_IMPROVEMENT_REPORT.md) | [Final Doc Index](FINAL_DOCUMENTATION_INDEX.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md) | [Final Cleanup Report](FINAL_CLEANUP_REPORT.md)

> [!NOTE]
> **`v0.0.1` snapshot**: The current index is [docs/en/index.md](../../en/index.md). Counts in the `v0.0.1` records differ because each was measured at a different time: bilingual pairs `36` (first audit, `2026-11-28`) -> `38` (cleanup, `2026-11-28`) -> `39` (from `2026-12-02`); release ZIP `774` files (`2026-11-28`) -> `820` (`2026-12-06`); ORM models `37` (baseline) -> `38` (`2026-11-28`) -> `43` (`v0.0.1` tag).

---

## 1. Documentation Coverage & Status Summary (`2026-12-02`)

| Bilingual Status Category | Count | Details |
|---|---|---|
| **Both languages present & parity verified** | **39 pairs (78 files)** | `7` root governance/portal pairs + `2` subdirectory `AGENTS` pairs + `18` `docs/{en,ja}/` pairs + `12` `docs/release/v0.0.1/` pairs |
| **Both languages present with differences** | **0** | Zero structural or content divergences remaining after final audit |
| **Japanese-only** | **0** | All Japanese docs have verified English counterparts |
| **English-only** | **0** | All English docs have verified Japanese counterparts |
| **Deprecated / Consolidated (Removed)** | **9 legacy files** | Migrated into symmetric `docs/{en,ja}/` and `DESIGN.{md,ja.md}`; zero broken references remain |
| **Out of Scope / Single-File / Non-Markdown Assets** | **57 files** | Machine-readable JSONs + `LICENSE`/`NOTICE`/`.env.example` (`7`), bilingual single-file `.github/` templates (`4`), screenshots/SVGs/PNGs (`46`) |

---

## 2. Synchronized Bilingual Documentation Inventory (`39` Pairs)

### 2.1 Repository Root & Subdirectory Guides (`9` Pairs)

| English File | Japanese File | Target Audience | Status | Reachable from `README` | Reachable from `AGENTS` | Last Verified |
|---|---|---|---|---|---|---|
| [`README.md`](../../../README.md) | [`README.ja.md`](../../../README.ja.md) | All Visitors, Users, Devs | Parity Verified | Self (Root) | Section 1 (`#1`) | 2026-11-28 |
| [`AGENTS.md`](../../../AGENTS.md) | [`AGENTS.ja.md`](../../../AGENTS.ja.md) | AI Coding Agents, Contributors | Parity Verified | Documentation Hub | Self (Root) | 2026-11-28 |
| [`backend/AGENTS.md`](../../../backend/AGENTS.md) | [`backend/AGENTS.ja.md`](../../../backend/AGENTS.ja.md) | Backend AI Agents, Devs | Parity Verified | Documentation Hub | First-Read + Section 4 | 2026-11-28 |
| [`frontend/AGENTS.md`](../../../frontend/AGENTS.md) | [`frontend/AGENTS.ja.md`](../../../frontend/AGENTS.ja.md) | Frontend AI Agents, Devs | Parity Verified | Documentation Hub | First-Read + Section 4 | 2026-11-28 |
| [`DESIGN.md`](../../../DESIGN.md) | [`DESIGN.ja.md`](../../../DESIGN.ja.md) | UI Developers, Designers | Parity Verified | Visual Preview + Hub | Section 1 (`#10`) | 2026-11-28 |
| [`CONTRIBUTING.md`](../../../CONTRIBUTING.md) | [`CONTRIBUTING.ja.md`](../../../CONTRIBUTING.ja.md) | External Contributors | Parity Verified | Dev & Contributing + Hub | Section 1 -> Testing/Docs | 2026-11-28 |
| [`SECURITY.md`](../../../SECURITY.md) | [`SECURITY.ja.md`](../../../SECURITY.ja.md) | Users, Security Reporters | Parity Verified | Security Reporting + Hub | Section 1 (`#8`) | 2026-11-28 |
| [`CODE_OF_CONDUCT.md`](../../../CODE_OF_CONDUCT.md) | [`CODE_OF_CONDUCT.ja.md`](../../../CODE_OF_CONDUCT.ja.md) | Community Members | Parity Verified | Dev & Contributing + Hub | Linked via `CONTRIBUTING` | 2026-11-28 |
| [`CHANGELOG.md`](../../../CHANGELOG.md) | [`CHANGELOG.ja.md`](../../../CHANGELOG.ja.md) | Users, Operators | Parity Verified | Documentation Hub | Linked via `index` | 2026-11-28 |

### 2.2 Topic Documentation (`docs/en/` & `docs/ja/`, `18` Pairs)

| English File | Japanese File | Target Audience | Status | Reachable from `README` | Reachable from `AGENTS` | Last Verified |
|---|---|---|---|---|---|---|
| [`docs/en/index.md`](../../en/index.md) | [`docs/ja/index.md`](../../ja/index.md) | All Readers | Parity Verified | Documentation Hub | Section 1 (`#12`) | 2026-11-28 |
| [`docs/en/getting-started.md`](../../en/getting-started.md) | [`docs/ja/getting-started.md`](../../ja/getting-started.md) | End Users, Installers | Parity Verified | Documentation Hub | Linked via `index` | 2026-11-28 |
| [`docs/en/user-guide.md`](../../en/user-guide.md) | [`docs/ja/user-guide.md`](../../ja/user-guide.md) | End Users | Parity Verified | Core Capabilities + Hub | Section 1 (`#4`) | 2026-11-28 |
| [`docs/en/import-and-backup.md`](../../en/import-and-backup.md) | [`docs/ja/import-and-backup.md`](../../ja/import-and-backup.md) | Users, Operators | Parity Verified | Documentation Hub | Section 1 (`#4` + Map) | 2026-11-28 |
| [`docs/en/automation-and-monitoring.md`](../../en/automation-and-monitoring.md) | [`docs/ja/automation-and-monitoring.md`](../../ja/automation-and-monitoring.md) | Users, Operators | Parity Verified | Documentation Hub | Section 1 (`#4` + Map) | 2026-11-28 |
| [`docs/en/deployment.md`](../../en/deployment.md) | [`docs/ja/deployment.md`](../../ja/deployment.md) | Operators, Installers | Parity Verified | Documentation Hub + FAQ | Linked via `index` | 2026-11-28 |
| [`docs/en/operations.md`](../../en/operations.md) | [`docs/ja/operations.md`](../../ja/operations.md) | Operators | Parity Verified | Documentation Hub + FAQ | Linked via `index` | 2026-11-28 |
| [`docs/en/updating-and-rollback.md`](../../en/updating-and-rollback.md) | [`docs/ja/updating-and-rollback.md`](../../ja/updating-and-rollback.md) | Operators, Release Mgrs | Parity Verified | Documentation Hub | Section 1 (`#13`) | 2026-11-28 |
| [`docs/en/release-guide.md`](../../en/release-guide.md) | [`docs/ja/release-guide.md`](../../ja/release-guide.md) | Release Mgrs, Maintainers | Parity Verified | Documentation Hub | Section 1 (`#13` + Map) | 2026-12-02 |
| [`docs/en/troubleshooting-and-faq.md`](../../en/troubleshooting-and-faq.md) | [`docs/ja/troubleshooting-and-faq.md`](../../ja/troubleshooting-and-faq.md) | Users, Operators | Parity Verified | Documentation Hub + FAQ | Linked via `index` | 2026-11-28 |
| [`docs/en/architecture.md`](../../en/architecture.md) | [`docs/ja/architecture.md`](../../ja/architecture.md) | Developers, AI Agents | Parity Verified | Documentation Hub | Section 1 (`#1`, `#3`) | 2026-11-28 |
| [`docs/en/development.md`](../../en/development.md) | [`docs/ja/development.md`](../../ja/development.md) | Developers, AI Agents | Parity Verified | Dev & Contributing + Hub | Section 1 (`#6`, `#9`) | 2026-11-28 |
| [`docs/en/api-and-websocket.md`](../../en/api-and-websocket.md) | [`docs/ja/api-and-websocket.md`](../../ja/api-and-websocket.md) | Developers | Parity Verified | Documentation Hub | Section 1 (`#5`) | 2026-11-28 |
| [`docs/en/database.md`](../../en/database.md) | [`docs/ja/database.md`](../../ja/database.md) | Developers | Parity Verified | Documentation Hub | Section 1 (`#5`) | 2026-11-28 |
| [`docs/en/configuration.md`](../../en/configuration.md) | [`docs/ja/configuration.md`](../../ja/configuration.md) | Installers, Operators, Devs | Parity Verified | Documentation Hub | Linked via `index` | 2026-11-28 |
| [`docs/en/security-model.md`](../../en/security-model.md) | [`docs/ja/security-model.md`](../../ja/security-model.md) | Operators, Auditors, Devs | Parity Verified | Security + Hub | Section 1 (`#8`) | 2026-11-28 |
| [`docs/en/testing-and-licensing.md`](../../en/testing-and-licensing.md) | [`docs/ja/testing-and-licensing.md`](../../ja/testing-and-licensing.md) | Developers, QA | Parity Verified | Dev & Contributing + Hub | Section 1 (`#7`, `#11`) | 2026-11-28 |
| [`docs/en/glossary.md`](../../en/glossary.md) | [`docs/ja/glossary.md`](../../ja/glossary.md) | Translators, AI, Devs | Parity Verified | Documentation Hub | First-Read + `index` | 2026-11-28 |

### 2.3 Release Engineering & Final Audit Reports (`docs/release/v0.0.1/`, `12` Pairs)

| English File | Japanese File | Role | Status | Reachable via Hub | Last Verified |
|---|---|---|---|---|---|
| [`IMPLEMENTATION_PLAN.md`](IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](IMPLEMENTATION_PLAN.ja.md) | Release Mgrs, AI | Phase 0 Snapshot (Links Fixed) | `index` + Suite Nav | 2026-11-28 |
| [`TEST_PLAN.md`](TEST_PLAN.md) | [`TEST_PLAN.ja.md`](TEST_PLAN.ja.md) | QA, Devs | Phase 0 Snapshot (Links Fixed) | `index` + Suite Nav | 2026-11-28 |
| [`DOCUMENTATION_PLAN.md`](DOCUMENTATION_PLAN.md) | [`DOCUMENTATION_PLAN.ja.md`](DOCUMENTATION_PLAN.ja.md) | Writers, AI | Phase 0 Snapshot (Links Fixed) | `index` + Suite Nav | 2026-11-28 |
| [`README_IMPROVEMENT_PLAN.md`](README_IMPROVEMENT_PLAN.md) | [`README_IMPROVEMENT_PLAN.ja.md`](README_IMPROVEMENT_PLAN.ja.md) | Maintainers | Phase 0 Snapshot (Links Fixed) | `index` + Suite Nav | 2026-11-28 |
| [`RELEASE_CHECKLIST.md`](RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](RELEASE_CHECKLIST.ja.md) | Release Mgrs | Active Release Gate | `index` + Suite Nav | 2026-11-28 |
| [`RISK_REGISTER.md`](RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](RISK_REGISTER.ja.md) | Maintainers, Security | Active Risk Ledger | `index` + Suite Nav | 2026-11-28 |
| [`AUDIT_EVIDENCE.md`](AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](AUDIT_EVIDENCE.ja.md) | Auditors | Phase 0 Baseline Snapshot (Fixed) | `index` + Suite Nav | 2026-11-28 |
| [`DOCUMENTATION_FINAL_AUDIT.md`](DOCUMENTATION_FINAL_AUDIT.md) | [`DOCUMENTATION_FINAL_AUDIT.ja.md`](DOCUMENTATION_FINAL_AUDIT.ja.md) | Maintainers, Auditors | Parity Verified (Doc Audit) | `index` + Suite Nav | 2026-11-28 |
| [`README_IMPROVEMENT_REPORT.md`](README_IMPROVEMENT_REPORT.md) | [`README_IMPROVEMENT_REPORT.ja.md`](README_IMPROVEMENT_REPORT.ja.md) | Maintainers | Parity Verified (README Report) | `index` + Suite Nav | 2026-11-28 |
| [`FINAL_DOCUMENTATION_INDEX.md`](FINAL_DOCUMENTATION_INDEX.md) | [`FINAL_DOCUMENTATION_INDEX.ja.md`](FINAL_DOCUMENTATION_INDEX.ja.md) | All Visitors, AI | Parity Verified (Master Index) | Direct in `README` & `AGENTS` | 2026-11-28 |
| [`FINAL_RELEASE_AUDIT.md`](FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](FINAL_RELEASE_AUDIT.ja.md) | Maintainers, Auditors | Parity Verified (Final Release Audit) | Direct in `README` & `AGENTS` | 2026-11-28 |
| [`FINAL_CLEANUP_REPORT.md`](FINAL_CLEANUP_REPORT.md) | [`FINAL_CLEANUP_REPORT.ja.md`](FINAL_CLEANUP_REPORT.ja.md) | Maintainers, Auditors | Parity Verified (Cleanup Report) | Direct in `README` + Suite Nav | 2026-11-28 |

---

## 3. Deprecated / Consolidated Legacy Files & Out-of-Scope Artifacts

- **Deprecated & Consolidated Legacy Files (Deleted)**:
  - `docs/CONFIGURATION.md` -> consolidated into [`docs/en/configuration.md`](../../en/configuration.md) / [`docs/ja/configuration.md`](../../ja/configuration.md)
  - `docs/logging.md` -> consolidated into [`docs/en/operations.md`](../../en/operations.md) / [`docs/ja/operations.md`](../../ja/operations.md)
  - `docs/commenting.md` & `docs/commenting.en.md` -> consolidated into [`docs/en/development.md`](../../en/development.md) / [`docs/ja/development.md`](../../ja/development.md)
  - `docs/licensing.md` & `docs/licensing.en.md` -> consolidated into [`docs/en/testing-and-licensing.md`](../../en/testing-and-licensing.md) / [`docs/ja/testing-and-licensing.md`](../../ja/testing-and-licensing.md)
  - `docs/releasing.md` & `docs/releasing.en.md` -> consolidated into [`docs/en/updating-and-rollback.md`](../../en/updating-and-rollback.md) / [`docs/ja/updating-and-rollback.md`](../../ja/updating-and-rollback.md) and [`docs/en/release-guide.md`](../../en/release-guide.md) / [`docs/ja/release-guide.md`](../../ja/release-guide.md)
  - `frontend/public/images/README.md` -> deleted from public assets; inventory integrated into [`DESIGN.md`](../../../DESIGN.md) / [`DESIGN.ja.md`](../../../DESIGN.ja.md)
- **Out-of-Scope / Single-File Bilingual & Structured Artifacts**:
  - Legal & SSOT Metadata: [`LICENSE`](../../../LICENSE), [`NOTICE`](../../../NOTICE), [`data/app-info.json`](../../../data/app-info.json), [`docs/design-tokens.json`](../../../docs/design-tokens.json), [`data/license/node-licenses.json`](../../../data/license/node-licenses.json), [`data/license/python-licenses.json`](../../../data/license/python-licenses.json), [`.env.example`](../../../.env.example).
  - Single-File Bilingual GitHub Templates: [`.github/pull_request_template.md`](../../../.github/pull_request_template.md), [`.github/ISSUE_TEMPLATE/bug_report.yml`](../../../.github/ISSUE_TEMPLATE/bug_report.yml), [`.github/ISSUE_TEMPLATE/feature_request.yml`](../../../.github/ISSUE_TEMPLATE/feature_request.yml), [`.github/ISSUE_TEMPLATE/config.yml`](../../../.github/ISSUE_TEMPLATE/config.yml).
  - Visual Assets (`46` image files): `5` screenshots under `docs/assets/screenshots/` and `41` SVGs/PNGs under `frontend/public/images/`.

---

## 4. Navigation Routing Verification Summary

- **`README.md` & `README.ja.md`**: Reach every root governance document (`CONTRIBUTING`, `CODE_OF_CONDUCT`, `SECURITY`, `DESIGN`, `CHANGELOG`, `AGENTS`, `LICENSE`, `NOTICE`), every `docs/{en,ja}/` topic guide (direct or via `docs/{en,ja}/index.md`), and `FINAL_DOCUMENTATION_INDEX.{md,ja.md}`.
- **`AGENTS.md` & `AGENTS.ja.md`**: Reach all 13 mandatory engineering domains, `backend/AGENTS.{md,ja.md}`, `frontend/AGENTS.{md,ja.md}`, `docs/{en,ja}/glossary.md`, and `FINAL_DOCUMENTATION_INDEX.{md,ja.md}` cleanly without circular gaps.
- **Language Switchers**: Every single one of the `39` paired documents includes a verified top switcher link within the first 25 body lines, checked mechanically by `python3 scripts/check_docs_sync.py --strict --require-full-tree`.
