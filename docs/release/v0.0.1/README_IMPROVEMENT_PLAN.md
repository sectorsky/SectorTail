# SectorTail v0.0.1 README Improvement & Information Portal Plan

**Language / 言語**: **English** | [日本語](README_IMPROVEMENT_PLAN.ja.md)

**v0.0.1 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Documentation Plan](DOCUMENTATION_PLAN.md) | [README Improvement Plan](README_IMPROVEMENT_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Doc Audit](DOCUMENTATION_FINAL_AUDIT.md) | [README Report](README_IMPROVEMENT_REPORT.md) | [Final Doc Index](FINAL_DOCUMENTATION_INDEX.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md) | [Final Cleanup Report](FINAL_CLEANUP_REPORT.md)

> [!NOTE]
> **Historical Phase 0 Snapshot (`2026-11-25`)**: This plan records the Phase 0 wireframe prior to Phases 7–8 and final README polish. Links to deleted legacy docs were converted to inline code spans (`...`). For final verified changes in `README.{md,ja.md}`, see [README_IMPROVEMENT_REPORT.md](README_IMPROVEMENT_REPORT.md).

---

## 1. Audited Deficiencies of Current `README.md` (`HEAD 636241d`)

Inspection of [`README.md`](../../../README.md) (207 lines) revealed the following issues fixed in Phase 7:

1. **Japanese-Only Root Entrypoint**: Non-Japanese GitHub visitors and English automation have no `README.md` in English or `README.ja.md` switcher.
2. **Broken Script Citation (`README.md:82`)**: Recommends running `scripts/reencrypt_oauth_secrets.py`, which does not exist anywhere in the repository.
3. **Outdated Feature Coverage (`README.md:13`)**: Lists only `6` server types (`Vanilla, Paper, Forge, Fabric, NeoForge, Bedrock`), omitting `10` implemented types (`Purpur`, `Folia`, `Velocity`, `BungeeCord`, `WaterdogPE`, `ViaProxy`, `Geyser Standalone`, `BedrockConnect`, `MCXboxBroadcast`, `Youer`), plus Mod/Plugin catalog (Modrinth/CurseForge), Server Import, System Update/Rollback, Alerts/Incidents, PDF Reports, and 3D Item Inventory Rendering.
4. **Outdated Startup & CI Descriptions**: Misstates default `start-ubuntu-prod.sh` / `start-termux-prod.sh` behavior (`README.md:56` vs [`scripts/startup_supervisor.py`](../../../scripts/startup_supervisor.py)), mislabels [`design-lint.yml`](../../../.github/workflows/design-lint.yml) as warning-only (`README.md:196`), uses `HOST` instead of `APP_HOST` (`README.md:46`), and cites Python `3.11+` / Node `20+` inconsistently with `setup-*` scripts.
5. **Broken Documentation Discovery (`README.md:111-115`)**: Fails to link legacy `docs/CONFIGURATION.md`, `docs/releasing.md`, or `docs/commenting.md`, and lacks a role-based navigation hub.
6. **Missing Visuals & Legal Disclaimers**: Lacks repository logo banner, architecture diagram, real UI screenshots, Mojang non-affiliation disclaimer, and third-party trademark notice.

---

## 2. Structural Blueprint for `README.md` (EN) & `README.ja.md` (JA)

Both `README.md` and `README.ja.md` MUST share identical sections, verified facts, and GitHub-compatible rendering (standard GFM, Mermaid diagrams, and safe GitHub-supported HTML tags such as `<p align="center">` and `<img>` attributes — zero JavaScript or custom CSS).

### Section-by-Section Layout

1. **Hero Header**:
   - Centered official logo [`frontend/public/images/logo.svg`](../../../frontend/public/images/logo.svg) (verified first-party asset; avoid pointing to removed `/images/README.md`).
   - Concise tagline describing multi-edition self-hosted Minecraft Java & Bedrock management (`Windows` / `Ubuntu` / `Docker` / `Termux Experimental`).
   - Language switcher: `English | 日本語` (`README.md` ↔ `README.ja.md`).
   - Static verified fact badges only (no fabricated downloads/coverage metrics; workflow badges link only after public workflows exist): License (`GPL-3.0-or-later`), Version (`v0.0.1`), Python (`3.11+`), Node.js (`20.9+`), Next.js (`16`), FastAPI, Docker Ready.
2. **Screenshots Showcase**:
   - Real application screenshots captured in Phase 8 from a local production build running an isolated demo database (`docs/assets/screenshots/*.png`): Dashboard (Light & Dark), Live Server Console, Scheduler / Backup Profile, and Analytics / Alerts overview.
   - Never use mockups, AI-generated fake UI screenshots, or non-existent paths; capture steps are gated in [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md).
3. **Architecture & Data Flow Diagram (GitHub Mermaid)**:
   - Use standard `flowchart LR` / `flowchart TD` with double-quoted labels for parentheses and zero HTML tags:

```mermaid
flowchart LR
    User["Browser / PWA"] -->|"HTTP & Same-Origin /api Proxy (HttpOnly Cookie + CSRF)"| Next["Next.js Frontend (Port 3000)"]
    User -->|"WS Single-Use Ticket (via Proxy or Port 11443)"| API["FastAPI Backend (Port 11443)"]
    Next -->|"Proxy /api/*"| API
    API --> DB["SQLite WAL (37 Models)"]
    API --> MC["Minecraft Java & Bedrock Processes (16 Types)"]
    API --> SFTP["Embedded SFTP (Optional / Default OFF)"]
    API --> Backup["10 Storage Targets (Local, S3, GDrive, OneDrive, Dropbox, FTP/FTPS, SFTP, SMB, WebDAV)"]
```

4. **Implemented Features Overview**:
   - Concise multi-domain feature table covering all **16 server types** (Official / Mod / Plugin / Proxy / Crossplay / Hybrid), live console + HTTP polling fallback, file manager + cross-server transfer, player/inventory management, **10 backup destinations** + encrypted archives + preview/restore, **4 import modes**, scheduler + dry-run simulator, metrics/anomaly alerts/PDF reports/Discord/SMTP/Webhooks, RBAC + MFA + reauth + audit logs, Java manager, online `.sha256`-verified + ZIP update/rollback, and explicit **Known Limitations** (`Passkeys/WebAuthn`, `User OAuth SSO`, `UPnP/Tunneling`, `Hangar/SpigotMC`, `Datapacks` marked honestly as not included in `v0.0.1`).
5. **Supported Platforms Comparison Table**:

| Platform | Support Tier | Runtime Setup | Production Runner | Key Notes / Constraints |
|---|---|---|---|---|
| **Ubuntu 22.04 / 24.04** | **Full** | `setup-ubuntu.sh` | `start-ubuntu-prod.sh` (`--install-systemd`) | Native `systemd`, `p7zip-full`, full CPU/RAM watchdog |
| **Windows 10 / 11** | **Full** | `setup-windows.ps1` | `start-windows-prod.bat` | Native PowerShell/Batch, Win32 Job CPU quota |
| **Docker / Compose** | **Full (New in v0.0.1)** | `docker compose up -d` | Non-root container + `tini` supervisor | Persistent volume mounts; upgrades via image pull (ZIP updater disabled in container) |
| **Android Termux** | **Experimental** | `setup-termux.sh` | `start-termux-prod.sh` | Best-effort: Bedrock/Adoptium auto-DL unsupported; uses system OpenJDK & `7z`; per-PID CPU stats restricted by Android SELinux |

6. **Quick Start (Docker + Native OS + Initial Password Security Note)**:
   - Highlight Docker quick start (`cp .env.example .env`, edit `SECRET_KEY`, `docker compose up -d`).
   - Summarize native OS `setup-*` -> `start-*-prod` and LAN port architecture (`3000` UI + API proxy, optional `11443` direct WS without Nginx/Caddy, optional `2222` SFTP disabled by default).
   - Document Phase 2 random bootstrap `admin` password (`data/initial_admin_password.txt` `0600` + stdout notice) and mandatory password change on first login.
7. **6-Persona Documentation Hub**:

| Audience | Recommended Entry Sequence (`docs/en/...` / `docs/ja/...`) |
|---|---|
| **End Users** | `getting-started.md` -> `user-guide.md` -> `import-and-backup.md` -> `automation-and-monitoring.md` -> `troubleshooting-and-faq.md` |
| **Installers & Setup** | `getting-started.md` -> `configuration.md` -> `deployment.md` |
| **Operators & Maintainers** | `deployment.md` -> `operations.md` -> `updating-and-rollback.md` -> `security-model.md` -> `troubleshooting-and-faq.md` |
| **Developers** | `architecture.md` -> `development.md` -> `api-and-websocket.md` -> `database.md` -> `DESIGN.md` -> `testing-and-licensing.md` |
| **AI Coding Agents** | `AGENTS.md` / `AGENTS.ja.md` -> `backend/AGENTS.md` / `frontend/AGENTS.md` -> `docs/en/index.md` |
| **Contributors & Release Mgrs** | `CONTRIBUTING.md` -> `CODE_OF_CONDUCT.md` -> `updating-and-rollback.md` -> `docs/release/v0.0.1/RELEASE_CHECKLIST.md` -> `CHANGELOG.md` |

8. **FAQ / Quick Troubleshooting Highlights**:
   - Console falling back to 3s HTTP polling over port `3000` -> point to reverse proxy WebSocket config in `docs/{en,ja}/deployment.md`.
   - Initial password location -> check `data/initial_admin_password.txt` or startup console.
   - Local backup outside `BACKUP_DIR` -> configure `BACKUP_ALLOWED_LOCAL_ROOTS` in `.env`.
   - Links to full `troubleshooting-and-faq.md`.
9. **License, Contributing, Security & Legal Disclaimers**:
   - **GPL-3.0-or-later** ([`LICENSE`](../../../LICENSE)), third-party attributions (`NOTICE`, [`data/license/`](../../../data/license)), clean-room contribution rule (`CONTRIBUTING.{md,ja.md}`), private vulnerability disclosure (`SECURITY.{md,ja.md}`).
   - **Mandatory Unofficial Disclaimer**:
     `NOT AN OFFICIAL MINECRAFT PRODUCT. NOT APPROVED BY OR ASSOCIATED WITH MOJANG OR MICROSOFT.`
   - Third-party trademark acknowledgement (Paper, Purpur, Folia, Fabric, Forge, NeoForge, Velocity, BungeeCord, WaterdogPE, ViaProxy, Geyser, Discord, etc. remain property of their respective owners).

---

## 3. Screenshot Asset & GitHub Anonymous View Verification Rules

1. **Zero Fictional Screens**: Screenshots MUST NOT be created or referenced until Phase 8 captures real renders from the hardened UI (`npm run build && npm run start`).
2. **Release ZIP Exclusion**: Keep `docs/assets/screenshots/` tracked in Git for GitHub README rendering, while excluding it in `update_archive.py` / `release.yml` to keep runtime ZIPs compact (`README` relative paths degrade cleanly or point to GitHub raw URLs only if explicitly desired — prefer relative repo paths in `README` plus exclusion from self-update payload).
3. **Anonymous Verification**: After pushing `main`, verify both `README.md` and `README.ja.md` in an unauthenticated private/incognito browser session so logo SVG, screenshots, Mermaid diagrams, and every relative link render properly on GitHub.
