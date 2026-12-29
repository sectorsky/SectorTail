# SectorTail Documentation Index (`docs/en/index.md`)

> **Language / 言語**: **English** | [日本語](../ja/index.md)

Welcome to the official **SectorTail v0.0.16** documentation library. Every technical guide is maintained with 1:1 structural parity across English ([`docs/en/`](../en/index.md)) and Japanese ([`docs/ja/`](../ja/index.md)).

---

## 1. Browse by Role

| Role | Entry & Core Guides |
|---|---|
| **End Users** | [Getting Started](getting-started.md) · [User Guide](user-guide.md) · [Import & Backup](import-and-backup.md) · [Automation & Monitoring](automation-and-monitoring.md) · [Updating & Rollback](updating-and-rollback.md) · [Uninstalling](uninstalling.md) · [Troubleshooting & FAQ](troubleshooting-and-faq.md) |
| **Installers & Setup** | [Getting Started](getting-started.md) · [Configuration](configuration.md) · [Deployment](deployment.md) · [Updating & Rollback](updating-and-rollback.md) · [Uninstalling](uninstalling.md) |
| **Operators & Maintainers** | [Deployment](deployment.md) · [Operations](operations.md) · [Updating & Rollback](updating-and-rollback.md) · [Uninstalling](uninstalling.md) · [Admin Recovery](admin-recovery.md) · [Security Model](security-model.md) · [Troubleshooting & FAQ](troubleshooting-and-faq.md) |
| **Developers** | [Architecture](architecture.md) · [Development](development.md) · [API & WebSocket](api-and-websocket.md) · [Database](database.md) · [Configuration](configuration.md) · [Testing & Licensing](testing-and-licensing.md) |
| **Contributors & AI Agents** | [AGENTS.md](../../AGENTS.md) · [backend/AGENTS.md](../../backend/AGENTS.md) · [frontend/AGENTS.md](../../frontend/AGENTS.md) · [DESIGN.md](../../DESIGN.md) · [CONTRIBUTING.md](../../CONTRIBUTING.md) · [Glossary](glossary.md) |
| **Release Managers & Auditors** | [Release Guide](release-guide.md) · [Updating & Rollback](updating-and-rollback.md) · [Testing & Licensing](testing-and-licensing.md) · [CHANGELOG.md](../../CHANGELOG.md) · [Release Checklist (v0.0.16)](../release/v0.0.16/RELEASE_CHECKLIST.md) · [Final Release Audit (v0.0.16)](../release/v0.0.16/FINAL_RELEASE_AUDIT.md) |

---

## 2. All 20 Permanent Guides (`docs/en/` & `docs/ja/`)

| # | Topic | Purpose | Target Readers |
|---|---|---|---|
| 1 | [index.md](index.md) | Master documentation index & EN/JA sync matrix | Everyone |
| 2 | [getting-started.md](getting-started.md) | Requirements, install/start/stop quick steps, admin password bootstrap | Users, Installers |
| 3 | [user-guide.md](user-guide.md) | 16 server types, live console/events, files, players, mods/datapacks, UPnP/tunnels, Passkeys/SSO | End Users |
| 4 | [import-and-backup.md](import-and-backup.md) | 4 server import pipelines, backup profiles, 10 storage destinations, restore | Users, Operators |
| 5 | [automation-and-monitoring.md](automation-and-monitoring.md) | Automation, dry-run, metrics, alerts, incidents, Discord/SMTP | Users, Operators |
| 6 | [deployment.md](deployment.md) | Ubuntu systemd, Windows, Docker, Termux stop/restart/unregister, Nginx/Caddy | Operators, Installers |
| 7 | [operations.md](operations.md) | Service start/stop control, 8 log API endpoints, 7 log dirs, SFTP, SQLite care | Operators |
| 8 | [updating-and-rollback.md](updating-and-rollback.md) | Step-by-step online/ZIP/Git/Docker updates, rollback, SSOT, SBOMs | Operators, Release Mgrs |
| 9 | [troubleshooting-and-faq.md](troubleshooting-and-faq.md) | Health gate, ports, WS polling fallback, Java, Windows/Termux FAQs | Users, Operators |
| 10 | [architecture.md](architecture.md) | Full-stack topology, lifespan services, supervisor, 52 routers / 43 pages | Developers, AI Agents |
| 11 | [development.md](development.md) | Dev setup, debugging, EN/JA code comments, i18n keys, design workflow, adding `.env` settings | Developers, Contributors |
| 12 | [api-and-websocket.md](api-and-websocket.md) | 52 routers (60 mounts), cookies/CSRF/reauth/SSO/Passkeys, console & event WS | Developers |
| 13 | [database.md](database.md) | SQLite WAL/`foreign_keys=ON`, all 48 ORM models, startup migrations | Developers |
| 14 | [configuration.md](configuration.md) | Complete `.env` / `Settings` reference, precedence, `check_config.py` | Installers, Operators, Devs |
| 15 | [security-model.md](security-model.md) | Threat model, RBAC/scope/delegation, MFA, SSRF/ZipSlip/JVM/SFTP guards | Operators, Security, Devs |
| 16 | [testing-and-licensing.md](testing-and-licensing.md) | pytest, Vitest, Playwright, 7 static checks, SPDX, `NOTICE`, SBOMs | Developers, QA |
| 17 | [glossary.md](glossary.md) | Controlled EN/JA terminology & invariant technical identifiers | Translators, AI, Devs |
| 18 | [release-guide.md](release-guide.md) | End-to-end GitHub Releases runbook, assets, release notes & post-release checks | Release Mgrs, Maintainers |
| 19 | [admin-recovery.md](admin-recovery.md) | Host-authenticated administrator recovery CLI, multi-instance guards & startup trigger | Operators, Maintainers |
| 20 | [uninstalling.md](uninstalling.md) | Clean service removal, data backup, and full uninstall steps for every OS & Docker | Users, Operators |

---

## 3. Master Bilingual Correspondence Matrix

| English Document | Japanese Counterpart | Target Audience | Update Ownership & Trigger | Status | Last Sync Verified |
|---|---|---|---|---|---|
| [`README.md`](../../README.md) | [`README.ja.md`](../../README.ja.md) | All Visitors | Maintainer / Release & feature changes | Synced | 2026-12-29 |
| [`AGENTS.md`](../../AGENTS.md) | [`AGENTS.ja.md`](../../AGENTS.ja.md) | AI Agents, Devs | Maintainer / Rule & stack changes | Synced | 2026-12-29 |
| [`backend/AGENTS.md`](../../backend/AGENTS.md) | [`backend/AGENTS.ja.md`](../../backend/AGENTS.ja.md) | Backend Devs/AI | Maintainer / Backend rule changes | Synced | 2026-12-29 |
| [`frontend/AGENTS.md`](../../frontend/AGENTS.md) | [`frontend/AGENTS.ja.md`](../../frontend/AGENTS.ja.md) | Frontend Devs/AI | Maintainer / Frontend rule changes | Synced | 2026-12-24 |
| [`DESIGN.md`](../../DESIGN.md) | [`DESIGN.ja.md`](../../DESIGN.ja.md) | UI Authors, Devs | UI Owner / Any `globals.css` token edit | Synced | 2026-12-28 |
| [`frontend/public/images/cast/LICENSE.md`](../../frontend/public/images/cast/LICENSE.md) | [`frontend/public/images/cast/LICENSE.ja.md`](../../frontend/public/images/cast/LICENSE.ja.md) | Anyone redistributing SectorTail | Maintainers / when artwork or its terms change | Synced | 2026-12-25 |
| [`CONTRIBUTING.md`](../../CONTRIBUTING.md) | [`CONTRIBUTING.ja.md`](../../CONTRIBUTING.ja.md) | Contributors | Maintainer / Policy updates | Synced | 2026-12-28 |
| [`SECURITY.md`](../../SECURITY.md) | [`SECURITY.ja.md`](../../SECURITY.ja.md) | Security Researchers | Maintainer / Disclosure policy updates | Synced | 2026-11-28 |
| [`CODE_OF_CONDUCT.md`](../../CODE_OF_CONDUCT.md) | [`CODE_OF_CONDUCT.ja.md`](../../CODE_OF_CONDUCT.ja.md) | Community | Maintainer / Governance updates | Synced | 2026-11-28 |
| [`CHANGELOG.md`](../../CHANGELOG.md) | [`CHANGELOG.ja.md`](../../CHANGELOG.ja.md) | Users, Operators | Release Manager / Every release | Synced | 2026-12-29 |
| [`docs/en/index.md`](index.md) | [`docs/ja/index.md`](../ja/index.md) | All Readers | Doc Owner / Any doc add/rename/delete | Synced | 2026-12-29 |
| [`docs/en/getting-started.md`](getting-started.md) | [`docs/ja/getting-started.md`](../ja/getting-started.md) | Users, Installers | Setup Owner / Installer changes | Synced | 2026-12-23 |
| [`docs/en/user-guide.md`](user-guide.md) | [`docs/ja/user-guide.md`](../ja/user-guide.md) | End Users | Feature Owner / Server/UI changes | Synced | 2026-12-29 |
| [`docs/en/import-and-backup.md`](import-and-backup.md) | [`docs/ja/import-and-backup.md`](../ja/import-and-backup.md) | Users, Operators | Storage Owner / Backup or import changes | Synced | 2026-12-29 |
| [`docs/en/automation-and-monitoring.md`](automation-and-monitoring.md) | [`docs/ja/automation-and-monitoring.md`](../ja/automation-and-monitoring.md) | Users, Operators | Automation Owner / Metrics/alert changes | Synced | 2026-12-29 |
| [`docs/en/deployment.md`](deployment.md) | [`docs/ja/deployment.md`](../ja/deployment.md) | Operators, Installers | Ops Owner / Service/proxy changes | Synced | 2026-12-15 |
| [`docs/en/operations.md`](operations.md) | [`docs/ja/operations.md`](../ja/operations.md) | Operators | Ops Owner / Logging/SFTP/DB changes | Synced | 2026-12-28 |
| [`docs/en/updating-and-rollback.md`](updating-and-rollback.md) | [`docs/ja/updating-and-rollback.md`](../ja/updating-and-rollback.md) | Operators, Release Mgrs | Release Owner / Updater/SSOT changes | Synced | 2026-12-29 |
| [`docs/en/uninstalling.md`](uninstalling.md) | [`docs/ja/uninstalling.md`](../ja/uninstalling.md) | Users, Operators | Ops Owner / Removal & cleanup steps | Synced | 2026-12-23 |
| [`docs/en/release-guide.md`](release-guide.md) | [`docs/ja/release-guide.md`](../ja/release-guide.md) | Release Mgrs, Maintainers | Release Owner / GitHub Releases runbook | Synced | 2026-12-29 |
| [`docs/en/troubleshooting-and-faq.md`](troubleshooting-and-faq.md) | [`docs/ja/troubleshooting-and-faq.md`](../ja/troubleshooting-and-faq.md) | Users, Operators | Support Owner / Common failure modes | Synced | 2026-12-29 |
| [`docs/en/architecture.md`](architecture.md) | [`docs/ja/architecture.md`](../ja/architecture.md) | Developers, AI | Architect / Module/service changes | Synced | 2026-12-29 |
| [`docs/en/development.md`](development.md) | [`docs/ja/development.md`](../ja/development.md) | Developers, AI | Dev Owner / Toolchain or i18n changes | Synced | 2026-12-28 |
| [`docs/en/api-and-websocket.md`](api-and-websocket.md) | [`docs/ja/api-and-websocket.md`](../ja/api-and-websocket.md) | Developers | API Owner / Router or WS changes | Synced | 2026-12-29 |
| [`docs/en/database.md`](database.md) | [`docs/ja/database.md`](../ja/database.md) | Developers | DB Owner / Model or migration changes | Synced | 2026-12-29 |
| [`docs/en/configuration.md`](configuration.md) | [`docs/ja/configuration.md`](../ja/configuration.md) | Installers, Devs | Config Owner / Any `Settings` key edit | Synced | 2026-12-29 |
| [`docs/en/security-model.md`](security-model.md) | [`docs/ja/security-model.md`](../ja/security-model.md) | Operators, Security | Security Owner / Auth/guard changes | Synced | 2026-12-29 |
| [`docs/en/admin-recovery.md`](admin-recovery.md) | [`docs/ja/admin-recovery.md`](../ja/admin-recovery.md) | Operators, Maintainers | Auth Maintainer / CLI/trigger changes | Synced | 2026-12-25 |
| [`docs/en/testing-and-licensing.md`](testing-and-licensing.md) | [`docs/ja/testing-and-licensing.md`](../ja/testing-and-licensing.md) | Developers, QA | QA/Legal Owner / Test or license updates | Synced | 2026-12-28 |
| [`docs/en/glossary.md`](glossary.md) | [`docs/ja/glossary.md`](../ja/glossary.md) | Translators, Devs | Doc Owner / New domain terms | Synced | 2026-12-29 |
| [`docs/release/v0.0.1/IMPLEMENTATION_PLAN.md`](../release/v0.0.1/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.1/IMPLEMENTATION_PLAN.ja.md) | Release Mgrs | Release Snapshot (`v0.0.1`) | Synced | 2026-11-28 |
| [`docs/release/v0.0.1/TEST_PLAN.md`](../release/v0.0.1/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.1/TEST_PLAN.ja.md) | QA | Release Snapshot (`v0.0.1`) | Synced | 2026-11-28 |
| [`docs/release/v0.0.1/DOCUMENTATION_PLAN.md`](../release/v0.0.1/DOCUMENTATION_PLAN.md) | [`DOCUMENTATION_PLAN.ja.md`](../release/v0.0.1/DOCUMENTATION_PLAN.ja.md) | Technical Writers | Release Snapshot (`v0.0.1`) | Synced | 2026-12-23 |
| [`docs/release/v0.0.1/README_IMPROVEMENT_PLAN.md`](../release/v0.0.1/README_IMPROVEMENT_PLAN.md) | [`README_IMPROVEMENT_PLAN.ja.md`](../release/v0.0.1/README_IMPROVEMENT_PLAN.ja.md) | Maintainers | Release Snapshot (`v0.0.1`) | Synced | 2026-11-28 |
| [`docs/release/v0.0.1/RELEASE_CHECKLIST.md`](../release/v0.0.1/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.1/RELEASE_CHECKLIST.ja.md) | Release Mgrs | Release Sign-Off | Synced | 2026-11-28 |
| [`docs/release/v0.0.1/RISK_REGISTER.md`](../release/v0.0.1/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.1/RISK_REGISTER.ja.md) | Maintainers | Risk Tracking | Synced | 2026-11-28 |
| [`docs/release/v0.0.1/AUDIT_EVIDENCE.md`](../release/v0.0.1/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.1/AUDIT_EVIDENCE.ja.md) | Auditors | Baseline Audit Reference | Synced | 2026-11-28 |
| [`docs/release/v0.0.1/DOCUMENTATION_FINAL_AUDIT.md`](../release/v0.0.1/DOCUMENTATION_FINAL_AUDIT.md) | [`DOCUMENTATION_FINAL_AUDIT.ja.md`](../release/v0.0.1/DOCUMENTATION_FINAL_AUDIT.ja.md) | Maintainers, Auditors | Final Code-vs-Docs Audit | Synced | 2026-11-28 |
| [`docs/release/v0.0.1/README_IMPROVEMENT_REPORT.md`](../release/v0.0.1/README_IMPROVEMENT_REPORT.md) | [`README_IMPROVEMENT_REPORT.ja.md`](../release/v0.0.1/README_IMPROVEMENT_REPORT.ja.md) | Maintainers | README Enhancement Report | Synced | 2026-11-28 |
| [`docs/release/v0.0.1/FINAL_DOCUMENTATION_INDEX.md`](../release/v0.0.1/FINAL_DOCUMENTATION_INDEX.md) | [`FINAL_DOCUMENTATION_INDEX.ja.md`](../release/v0.0.1/FINAL_DOCUMENTATION_INDEX.ja.md) | All Readers, AI | Documentation Index Snapshot (`v0.0.1`) | Synced | 2026-12-23 |
| [`docs/release/v0.0.1/FINAL_RELEASE_AUDIT.md`](../release/v0.0.1/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.1/FINAL_RELEASE_AUDIT.ja.md) | Maintainers, Auditors | Final Release Readiness Audit (`v0.0.1`) | Synced | 2026-12-23 |
| [`docs/release/v0.0.1/FINAL_CLEANUP_REPORT.md`](../release/v0.0.1/FINAL_CLEANUP_REPORT.md) | [`FINAL_CLEANUP_REPORT.ja.md`](../release/v0.0.1/FINAL_CLEANUP_REPORT.ja.md) | Maintainers, Auditors | Final Workspace Cleanup Report (`v0.0.1`) | Synced | 2026-11-28 |
| [`docs/release/v0.0.2/IMPLEMENTATION_PLAN.md`](../release/v0.0.2/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.2/IMPLEMENTATION_PLAN.ja.md) | Release Mgrs | Release Snapshot (`v0.0.2`) | Synced | 2026-12-10 |
| [`docs/release/v0.0.2/TEST_PLAN.md`](../release/v0.0.2/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.2/TEST_PLAN.ja.md) | QA | Release Snapshot (`v0.0.2`) | Synced | 2026-12-23 |
| [`docs/release/v0.0.2/RELEASE_CHECKLIST.md`](../release/v0.0.2/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.2/RELEASE_CHECKLIST.ja.md) | Release Mgrs | Release Sign-Off (`v0.0.2`) | Synced | 2026-12-10 |
| [`docs/release/v0.0.2/RISK_REGISTER.md`](../release/v0.0.2/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.2/RISK_REGISTER.ja.md) | Maintainers | Risk Tracking (`v0.0.2`) | Synced | 2026-12-23 |
| [`docs/release/v0.0.2/AUDIT_EVIDENCE.md`](../release/v0.0.2/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.2/AUDIT_EVIDENCE.ja.md) | Auditors | Audit Evidence (`v0.0.2`) | Synced | 2026-12-10 |
| [`docs/release/v0.0.2/FINAL_RELEASE_AUDIT.md`](../release/v0.0.2/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.2/FINAL_RELEASE_AUDIT.ja.md) | Maintainers, Auditors | Final Release Audit (`v0.0.2`) | Synced | 2026-12-10 |
| [`docs/release/v0.0.3/IMPLEMENTATION_PLAN.md`](../release/v0.0.3/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.3/IMPLEMENTATION_PLAN.ja.md) | Release Mgrs | Release Snapshot (`v0.0.3`) | Synced | 2026-12-15 |
| [`docs/release/v0.0.3/TEST_PLAN.md`](../release/v0.0.3/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.3/TEST_PLAN.ja.md) | QA | Release Snapshot (`v0.0.3`) | Synced | 2026-12-15 |
| [`docs/release/v0.0.3/RELEASE_CHECKLIST.md`](../release/v0.0.3/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.3/RELEASE_CHECKLIST.ja.md) | Release Mgrs | Release Sign-Off (`v0.0.3`) | Synced | 2026-12-15 |
| [`docs/release/v0.0.3/RISK_REGISTER.md`](../release/v0.0.3/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.3/RISK_REGISTER.ja.md) | Maintainers | Risk Tracking (`v0.0.3`) | Synced | 2026-12-15 |
| [`docs/release/v0.0.3/AUDIT_EVIDENCE.md`](../release/v0.0.3/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.3/AUDIT_EVIDENCE.ja.md) | Auditors | Audit Evidence (`v0.0.3`) | Synced | 2026-12-15 |
| [`docs/release/v0.0.3/FINAL_RELEASE_AUDIT.md`](../release/v0.0.3/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.3/FINAL_RELEASE_AUDIT.ja.md) | Maintainers, Auditors | Final Release Audit (`v0.0.3`) | Synced | 2026-12-15 |
| [`docs/release/v0.0.4/IMPLEMENTATION_PLAN.md`](../release/v0.0.4/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.4/IMPLEMENTATION_PLAN.ja.md) | Release Mgrs | Release Snapshot (`v0.0.4`) | Synced | 2026-12-23 |
| [`docs/release/v0.0.4/TEST_PLAN.md`](../release/v0.0.4/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.4/TEST_PLAN.ja.md) | QA | Release Snapshot (`v0.0.4`) | Synced | 2026-12-15 |
| [`docs/release/v0.0.4/RELEASE_CHECKLIST.md`](../release/v0.0.4/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.4/RELEASE_CHECKLIST.ja.md) | Release Mgrs | Release Sign-Off (`v0.0.4`) | Synced | 2026-12-15 |
| [`docs/release/v0.0.4/RISK_REGISTER.md`](../release/v0.0.4/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.4/RISK_REGISTER.ja.md) | Maintainers | Risk Tracking (`v0.0.4`) | Synced | 2026-12-15 |
| [`docs/release/v0.0.4/AUDIT_EVIDENCE.md`](../release/v0.0.4/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.4/AUDIT_EVIDENCE.ja.md) | Auditors | Audit Evidence (`v0.0.4`) | Synced | 2026-12-15 |
| [`docs/release/v0.0.4/FINAL_RELEASE_AUDIT.md`](../release/v0.0.4/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.4/FINAL_RELEASE_AUDIT.ja.md) | Maintainers, Auditors | Final Release Audit (`v0.0.4`) | Synced | 2026-12-15 |
| [`docs/release/v0.0.5/IMPLEMENTATION_PLAN.md`](../release/v0.0.5/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.5/IMPLEMENTATION_PLAN.ja.md) | Release Mgrs | Release Snapshot (`v0.0.5`) | Synced | 2026-12-15 |
| [`docs/release/v0.0.5/TEST_PLAN.md`](../release/v0.0.5/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.5/TEST_PLAN.ja.md) | QA | Release Snapshot (`v0.0.5`) | Synced | 2026-12-15 |
| [`docs/release/v0.0.5/RELEASE_CHECKLIST.md`](../release/v0.0.5/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.5/RELEASE_CHECKLIST.ja.md) | Release Mgrs | Release Sign-Off (`v0.0.5`) | Synced | 2026-12-23 |
| [`docs/release/v0.0.5/RISK_REGISTER.md`](../release/v0.0.5/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.5/RISK_REGISTER.ja.md) | Maintainers | Risk Tracking (`v0.0.5`) | Synced | 2026-12-15 |
| [`docs/release/v0.0.5/AUDIT_EVIDENCE.md`](../release/v0.0.5/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.5/AUDIT_EVIDENCE.ja.md) | Auditors | Audit Evidence (`v0.0.5`) | Synced | 2026-12-15 |
| [`docs/release/v0.0.5/FINAL_RELEASE_AUDIT.md`](../release/v0.0.5/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.5/FINAL_RELEASE_AUDIT.ja.md) | Maintainers, Auditors | Final Release Audit (`v0.0.5`) | Synced | 2026-12-15 |
| [`docs/release/v0.0.6/IMPLEMENTATION_PLAN.md`](../release/v0.0.6/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.6/IMPLEMENTATION_PLAN.ja.md) | Release Mgrs | Release Snapshot (`v0.0.6`) | Synced | 2026-12-16 |
| [`docs/release/v0.0.6/TEST_PLAN.md`](../release/v0.0.6/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.6/TEST_PLAN.ja.md) | QA | Release Snapshot (`v0.0.6`) | Synced | 2026-12-16 |
| [`docs/release/v0.0.6/RELEASE_CHECKLIST.md`](../release/v0.0.6/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.6/RELEASE_CHECKLIST.ja.md) | Release Mgrs | Release Sign-Off (`v0.0.6`) | Synced | 2026-12-16 |
| [`docs/release/v0.0.6/RISK_REGISTER.md`](../release/v0.0.6/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.6/RISK_REGISTER.ja.md) | Maintainers | Risk Tracking (`v0.0.6`) | Synced | 2026-12-16 |
| [`docs/release/v0.0.6/AUDIT_EVIDENCE.md`](../release/v0.0.6/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.6/AUDIT_EVIDENCE.ja.md) | Auditors | Audit Evidence (`v0.0.6`) | Synced | 2026-12-16 |
| [`docs/release/v0.0.6/FINAL_RELEASE_AUDIT.md`](../release/v0.0.6/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.6/FINAL_RELEASE_AUDIT.ja.md) | Maintainers, Auditors | Final Release Audit (`v0.0.6`) | Synced | 2026-12-16 |
| [`docs/release/v0.0.7/IMPLEMENTATION_PLAN.md`](../release/v0.0.7/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.7/IMPLEMENTATION_PLAN.ja.md) | Release Mgrs | Release Snapshot (`v0.0.7`) | Synced | 2026-12-21 |
| [`docs/release/v0.0.7/TEST_PLAN.md`](../release/v0.0.7/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.7/TEST_PLAN.ja.md) | QA | Release Snapshot (`v0.0.7`) | Synced | 2026-12-21 |
| [`docs/release/v0.0.7/RELEASE_CHECKLIST.md`](../release/v0.0.7/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.7/RELEASE_CHECKLIST.ja.md) | Release Mgrs | Release Sign-Off (`v0.0.7`) | Synced | 2026-12-21 |
| [`docs/release/v0.0.7/RISK_REGISTER.md`](../release/v0.0.7/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.7/RISK_REGISTER.ja.md) | Maintainers | Risk Tracking (`v0.0.7`) | Synced | 2026-12-21 |
| [`docs/release/v0.0.7/AUDIT_EVIDENCE.md`](../release/v0.0.7/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.7/AUDIT_EVIDENCE.ja.md) | Auditors | Audit Evidence (`v0.0.7`) | Synced | 2026-12-21 |
| [`docs/release/v0.0.7/FINAL_RELEASE_AUDIT.md`](../release/v0.0.7/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.7/FINAL_RELEASE_AUDIT.ja.md) | Maintainers, Auditors | Final Release Audit (`v0.0.7`) | Synced | 2026-12-21 |
| [`docs/release/v0.0.8/IMPLEMENTATION_PLAN.md`](../release/v0.0.8/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.8/IMPLEMENTATION_PLAN.ja.md) | Release Mgrs | Release Snapshot (`v0.0.8`) | Synced | 2026-12-22 |
| [`docs/release/v0.0.8/TEST_PLAN.md`](../release/v0.0.8/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.8/TEST_PLAN.ja.md) | QA | Release Snapshot (`v0.0.8`) | Synced | 2026-12-22 |
| [`docs/release/v0.0.8/RELEASE_CHECKLIST.md`](../release/v0.0.8/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.8/RELEASE_CHECKLIST.ja.md) | Release Mgrs | Release Sign-Off (`v0.0.8`) | Synced | 2026-12-22 |
| [`docs/release/v0.0.8/RISK_REGISTER.md`](../release/v0.0.8/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.8/RISK_REGISTER.ja.md) | Maintainers | Risk Tracking (`v0.0.8`) | Synced | 2026-12-22 |
| [`docs/release/v0.0.8/AUDIT_EVIDENCE.md`](../release/v0.0.8/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.8/AUDIT_EVIDENCE.ja.md) | Auditors | Audit Evidence (`v0.0.8`) | Synced | 2026-12-23 |
| [`docs/release/v0.0.8/FINAL_RELEASE_AUDIT.md`](../release/v0.0.8/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.8/FINAL_RELEASE_AUDIT.ja.md) | Maintainers, Auditors | Final Release Audit (`v0.0.8`) | Synced | 2026-12-22 |
| [`docs/release/v0.0.9/IMPLEMENTATION_PLAN.md`](../release/v0.0.9/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.9/IMPLEMENTATION_PLAN.ja.md) | Release Mgrs | Release Snapshot (`v0.0.9`) | Synced | 2026-12-22 |
| [`docs/release/v0.0.9/TEST_PLAN.md`](../release/v0.0.9/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.9/TEST_PLAN.ja.md) | QA | Release Snapshot (`v0.0.9`) | Synced | 2026-12-22 |
| [`docs/release/v0.0.9/RELEASE_CHECKLIST.md`](../release/v0.0.9/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.9/RELEASE_CHECKLIST.ja.md) | Release Mgrs | Release Sign-Off (`v0.0.9`) | Synced | 2026-12-22 |
| [`docs/release/v0.0.9/RISK_REGISTER.md`](../release/v0.0.9/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.9/RISK_REGISTER.ja.md) | Maintainers | Risk Tracking (`v0.0.9`) | Synced | 2026-12-22 |
| [`docs/release/v0.0.9/AUDIT_EVIDENCE.md`](../release/v0.0.9/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.9/AUDIT_EVIDENCE.ja.md) | Auditors | Audit Evidence (`v0.0.9`) | Synced | 2026-12-22 |
| [`docs/release/v0.0.9/FINAL_RELEASE_AUDIT.md`](../release/v0.0.9/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.9/FINAL_RELEASE_AUDIT.ja.md) | Maintainers, Auditors | Final Release Audit (`v0.0.9`) | Synced | 2026-12-22 |
| [`docs/release/v0.0.10/IMPLEMENTATION_PLAN.md`](../release/v0.0.10/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.10/IMPLEMENTATION_PLAN.ja.md) | Release Mgrs | Release Snapshot (`v0.0.10`) | Synced | 2026-12-23 |
| [`docs/release/v0.0.10/TEST_PLAN.md`](../release/v0.0.10/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.10/TEST_PLAN.ja.md) | QA | Release Snapshot (`v0.0.10`) | Synced | 2026-12-23 |
| [`docs/release/v0.0.10/RELEASE_CHECKLIST.md`](../release/v0.0.10/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.10/RELEASE_CHECKLIST.ja.md) | Release Mgrs | Release Sign-Off (`v0.0.10`) | Synced | 2026-12-23 |
| [`docs/release/v0.0.10/RISK_REGISTER.md`](../release/v0.0.10/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.10/RISK_REGISTER.ja.md) | Maintainers | Risk Tracking (`v0.0.10`) | Synced | 2026-12-23 |
| [`docs/release/v0.0.10/AUDIT_EVIDENCE.md`](../release/v0.0.10/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.10/AUDIT_EVIDENCE.ja.md) | Auditors | Audit Evidence (`v0.0.10`) | Synced | 2026-12-23 |
| [`docs/release/v0.0.10/FINAL_RELEASE_AUDIT.md`](../release/v0.0.10/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.10/FINAL_RELEASE_AUDIT.ja.md) | Maintainers, Auditors | Final Release Audit (`v0.0.10`) | Synced | 2026-12-23 |
| [`docs/release/v0.0.11/IMPLEMENTATION_PLAN.md`](../release/v0.0.11/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.11/IMPLEMENTATION_PLAN.ja.md) | Release Mgrs | Release Snapshot (`v0.0.11`) | Synced | 2026-12-24 |
| [`docs/release/v0.0.11/TEST_PLAN.md`](../release/v0.0.11/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.11/TEST_PLAN.ja.md) | QA | Release Snapshot (`v0.0.11`) | Synced | 2026-12-24 |
| [`docs/release/v0.0.11/RELEASE_CHECKLIST.md`](../release/v0.0.11/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.11/RELEASE_CHECKLIST.ja.md) | Release Mgrs | Release Sign-Off (`v0.0.11`) | Synced | 2026-12-24 |
| [`docs/release/v0.0.11/RISK_REGISTER.md`](../release/v0.0.11/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.11/RISK_REGISTER.ja.md) | Maintainers | Risk Tracking (`v0.0.11`) | Synced | 2026-12-24 |
| [`docs/release/v0.0.11/AUDIT_EVIDENCE.md`](../release/v0.0.11/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.11/AUDIT_EVIDENCE.ja.md) | Auditors | Audit Evidence (`v0.0.11`) | Synced | 2026-12-24 |
| [`docs/release/v0.0.11/FINAL_RELEASE_AUDIT.md`](../release/v0.0.11/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.11/FINAL_RELEASE_AUDIT.ja.md) | Maintainers, Auditors | Final Release Audit (`v0.0.11`) | Synced | 2026-12-24 |
| [`docs/release/v0.0.12/IMPLEMENTATION_PLAN.md`](../release/v0.0.12/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.12/IMPLEMENTATION_PLAN.ja.md) | Release Mgrs | Release Snapshot (`v0.0.12`) | Synced | 2026-12-25 |
| [`docs/release/v0.0.12/TEST_PLAN.md`](../release/v0.0.12/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.12/TEST_PLAN.ja.md) | QA | Release Snapshot (`v0.0.12`) | Synced | 2026-12-25 |
| [`docs/release/v0.0.12/RELEASE_CHECKLIST.md`](../release/v0.0.12/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.12/RELEASE_CHECKLIST.ja.md) | Release Mgrs | Release Sign-Off (`v0.0.12`) | Synced | 2026-12-25 |
| [`docs/release/v0.0.12/RISK_REGISTER.md`](../release/v0.0.12/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.12/RISK_REGISTER.ja.md) | Maintainers | Risk Tracking (`v0.0.12`) | Synced | 2026-12-25 |
| [`docs/release/v0.0.12/AUDIT_EVIDENCE.md`](../release/v0.0.12/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.12/AUDIT_EVIDENCE.ja.md) | Auditors | Audit Evidence (`v0.0.12`) | Synced | 2026-12-25 |
| [`docs/release/v0.0.12/FINAL_RELEASE_AUDIT.md`](../release/v0.0.12/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.12/FINAL_RELEASE_AUDIT.ja.md) | Maintainers, Auditors | Final Release Audit (`v0.0.12`) | Synced | 2026-12-25 |
| [`docs/release/v0.0.13/IMPLEMENTATION_PLAN.md`](../release/v0.0.13/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.13/IMPLEMENTATION_PLAN.ja.md) | Release Mgrs | Release Snapshot (`v0.0.13`) | Synced | 2026-12-26 |
| [`docs/release/v0.0.13/TEST_PLAN.md`](../release/v0.0.13/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.13/TEST_PLAN.ja.md) | QA | Release Snapshot (`v0.0.13`) | Synced | 2026-12-26 |
| [`docs/release/v0.0.13/RELEASE_CHECKLIST.md`](../release/v0.0.13/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.13/RELEASE_CHECKLIST.ja.md) | Release Mgrs | Release Sign-Off (`v0.0.13`) | Synced | 2026-12-26 |
| [`docs/release/v0.0.13/RISK_REGISTER.md`](../release/v0.0.13/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.13/RISK_REGISTER.ja.md) | Maintainers | Risk Tracking (`v0.0.13`) | Synced | 2026-12-26 |
| [`docs/release/v0.0.13/AUDIT_EVIDENCE.md`](../release/v0.0.13/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.13/AUDIT_EVIDENCE.ja.md) | Auditors | Audit Evidence (`v0.0.13`) | Synced | 2026-12-26 |
| [`docs/release/v0.0.13/FINAL_RELEASE_AUDIT.md`](../release/v0.0.13/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.13/FINAL_RELEASE_AUDIT.ja.md) | Maintainers, Auditors | Final Release Audit (`v0.0.13`) | Synced | 2026-12-26 |
| [`docs/release/v0.0.14/IMPLEMENTATION_PLAN.md`](../release/v0.0.14/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.14/IMPLEMENTATION_PLAN.ja.md) | Release Mgrs | Release Snapshot (`v0.0.14`) | Synced | 2026-12-28 |
| [`docs/release/v0.0.14/TEST_PLAN.md`](../release/v0.0.14/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.14/TEST_PLAN.ja.md) | QA | Release Snapshot (`v0.0.14`) | Synced | 2026-12-28 |
| [`docs/release/v0.0.14/RELEASE_CHECKLIST.md`](../release/v0.0.14/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.14/RELEASE_CHECKLIST.ja.md) | Release Mgrs | Release Sign-Off (`v0.0.14`) | Synced | 2026-12-28 |
| [`docs/release/v0.0.14/RISK_REGISTER.md`](../release/v0.0.14/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.14/RISK_REGISTER.ja.md) | Maintainers | Risk Tracking (`v0.0.14`) | Synced | 2026-12-28 |
| [`docs/release/v0.0.14/AUDIT_EVIDENCE.md`](../release/v0.0.14/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.14/AUDIT_EVIDENCE.ja.md) | Auditors | Audit Evidence (`v0.0.14`) | Synced | 2026-12-28 |
| [`docs/release/v0.0.14/FINAL_RELEASE_AUDIT.md`](../release/v0.0.14/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.14/FINAL_RELEASE_AUDIT.ja.md) | Maintainers, Auditors | Final Release Audit (`v0.0.14`) | Synced | 2026-12-28 |
| [`docs/release/v0.0.15/IMPLEMENTATION_PLAN.md`](../release/v0.0.15/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.15/IMPLEMENTATION_PLAN.ja.md) | Release Mgrs | Release Snapshot (`v0.0.15`) | Synced | 2026-12-28 |
| [`docs/release/v0.0.15/TEST_PLAN.md`](../release/v0.0.15/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.15/TEST_PLAN.ja.md) | QA | Release Snapshot (`v0.0.15`) | Synced | 2026-12-28 |
| [`docs/release/v0.0.15/RELEASE_CHECKLIST.md`](../release/v0.0.15/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.15/RELEASE_CHECKLIST.ja.md) | Release Mgrs | Release Sign-Off (`v0.0.15`) | Synced | 2026-12-28 |
| [`docs/release/v0.0.15/RISK_REGISTER.md`](../release/v0.0.15/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.15/RISK_REGISTER.ja.md) | Maintainers | Risk Tracking (`v0.0.15`) | Synced | 2026-12-28 |
| [`docs/release/v0.0.15/AUDIT_EVIDENCE.md`](../release/v0.0.15/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.15/AUDIT_EVIDENCE.ja.md) | Auditors | Audit Evidence (`v0.0.15`) | Synced | 2026-12-28 |
| [`docs/release/v0.0.15/FINAL_RELEASE_AUDIT.md`](../release/v0.0.15/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.15/FINAL_RELEASE_AUDIT.ja.md) | Maintainers, Auditors | Final Release Audit (`v0.0.15`) | Synced | 2026-12-28 |
| [`docs/release/v0.0.16/IMPLEMENTATION_PLAN.md`](../release/v0.0.16/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.16/IMPLEMENTATION_PLAN.ja.md) | Release Mgrs | Release Snapshot (`v0.0.16`) | Synced | 2026-12-29 |
| [`docs/release/v0.0.16/TEST_PLAN.md`](../release/v0.0.16/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.16/TEST_PLAN.ja.md) | QA | Release Snapshot (`v0.0.16`) | Synced | 2026-12-29 |
| [`docs/release/v0.0.16/RELEASE_CHECKLIST.md`](../release/v0.0.16/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.16/RELEASE_CHECKLIST.ja.md) | Release Mgrs | Release Sign-Off (`v0.0.16`) | Synced | 2026-12-29 |
| [`docs/release/v0.0.16/RISK_REGISTER.md`](../release/v0.0.16/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.16/RISK_REGISTER.ja.md) | Maintainers | Risk Tracking (`v0.0.16`) | Synced | 2026-12-29 |
| [`docs/release/v0.0.16/AUDIT_EVIDENCE.md`](../release/v0.0.16/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.16/AUDIT_EVIDENCE.ja.md) | Auditors | Audit Evidence (`v0.0.16`) | Synced | 2026-12-29 |
| [`docs/release/v0.0.16/FINAL_RELEASE_AUDIT.md`](../release/v0.0.16/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.16/FINAL_RELEASE_AUDIT.ja.md) | Maintainers, Auditors | Final Release Audit (`v0.0.16`) | Synced | 2026-12-29 |

---

## 4. Bilingual Synchronization Rules & Automated Verification

Every modification to paired documentation must keep English and Japanese files synchronized in the same change set (`scripts/check_docs_sync.py`):
- Top switcher links to the opposite language file within the first 25 body lines.
- Exactly one `H1` (`# `) per file, identical `H2` (`## `) counts, and identical fenced code-block counts across pairs.
- Zero broken relative file links outside inline code spans or fenced blocks across all formal documentation.
- On CI pull requests, `--check-git-diff` fails if only one side of an active pair was modified without explicit exemption.

```bash
python3 scripts/check_docs_sync.py --strict --require-full-tree
```
