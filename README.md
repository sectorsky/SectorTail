<p align="center">
  <img src="frontend/public/images/logo.svg" alt="SectorTail Logo" width="120" />
</p>

# SectorTail

<p align="center">
  <strong>Self-hosted, cross-platform control panel for Minecraft Java Edition &amp; Bedrock Edition servers</strong>
</p>

<p align="center">
  <a href="https://github.com/sectorsky/SectorTail/releases"><img src="https://img.shields.io/badge/Version-0.0.16-85C1FF?style=flat-square" alt="Version 0.0.16" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-GPL--3.0--or--later-FF85A1?style=flat-square" alt="License GPL-3.0-or-later" /></a>
  <a href="#supported-platforms--system-requirements"><img src="https://img.shields.io/badge/OS-Ubuntu%20%7C%20Windows%20%7C%20Docker%20%7C%20Termux-CDB4DB?style=flat-square" alt="Supported Platforms" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11%2B-BDE0FE?style=flat-square" alt="Python 3.11+" /></a>
  <a href="https://nodejs.org/"><img src="https://img.shields.io/badge/Node.js-20.9%2B-B9F0C0?style=flat-square" alt="Node.js 20.9+" /></a>
  <a href="https://nextjs.org/"><img src="https://img.shields.io/badge/Next.js-16-CDB4DB?style=flat-square" alt="Next.js 16" /></a>
  <a href="https://fastapi.tiangolo.com/"><img src="https://img.shields.io/badge/FastAPI-Backend-85FFCA?style=flat-square" alt="FastAPI Backend" /></a>
  <a href="https://github.com/sponsors/sectorsky"><img src="https://img.shields.io/badge/Sponsor-GitHub%20Sponsors-FF85A1?style=flat-square&logo=githubsponsors&logoColor=white" alt="Sponsor on GitHub Sponsors" /></a>
</p>

> **Language / 言語**: **English** | [日本語 (README.ja.md)](README.ja.md)

<p align="center">
  <a href="#overview"><strong>Overview</strong></a> ·
  <a href="#core-capabilities"><strong>Features</strong></a> ·
  <a href="#visual-preview--ui-design"><strong>Screenshots</strong></a> ·
  <a href="#system-architecture"><strong>Architecture</strong></a> ·
  <a href="#installation--initial-setup"><strong>Quick Start</strong></a> ·
  <a href="#stopping-restarting-updating--rollback"><strong>Stop &amp; Update</strong></a> ·
  <a href="#basic-usage"><strong>Basic Usage</strong></a> ·
  <a href="#documentation-hub"><strong>Docs</strong></a> ·
  <a href="#faq--support"><strong>FAQ</strong></a>
</p>

---

## Overview

**SectorTail** is a self-hosted web control panel for managing Minecraft **Java Edition** and **Bedrock Edition** servers from your browser.

- **All-in-One Server Operations**: Create, start, stop, and monitor **16 server types** (`Vanilla`, `Paper`, `Fabric`, `Forge`, `Bedrock`, proxies, and more) with a live WebSocket console, path-confined file & datapack manager, and Modrinth / CurseForge / Hangar / SpigotMC catalogs.
- **Built-In Sharing, Backups & Automation**: Expose servers via UPnP / NAT-PMP or managed tunnels (`playit.gg`, `cloudflared`, `frpc`), run encrypted backups to **10 storage destinations**, and automate work by time or event, telemetry reports, alerts, and Discord / SMTP notifications.
- **Modern Security & Team Access**: Protect your panel with Passkeys, OIDC SSO, TOTP MFA, server-scoped RBAC, audit logs, and optional loopback-bound SFTP.
- **Easy to Start With**: Three questions create a server. Automatic restarts and backups are already selected, and the address to send to friends only needs copying. Every fine adjustment is still there under "Advanced settings".
- **Friendly Pastel PWA UI**: Operate daily workflows in yumekawa-inspired Daydream Light & Twilight Dark themes with English / Japanese support and installable PWA ergonomics.

Built on a unified FastAPI + Next.js + SQLite WAL stack, SectorTail runs identically across **Ubuntu / Linux**, **Windows 10/11**, **Docker**, and **Android Termux (Experimental)**.

---

## Core Capabilities

| Domain | Verified `v0.0.16` Capabilities |
|---|---|
| **Server Lifecycle & Editions** | Manage **16 server types** across 6 categories (`Official`, `Mod`, `Plugin`, `Proxy`, `Crossplay`, `Hybrid`) with a three-question setup, Java EULA flows, cloning, tags, **server groups** that start and stop in order, Java runtime discovery/downloads, `server.properties` editing, and crash analysis that names the probable cause and stops repeated automatic restarts |
| **Live Console, Files & Networking** | Single-use ticket console & shared realtime event WebSockets (with automatic HTTP polling fallback), stopped-server `latest.log` tailing, resumable uploads of hundreds of thousands of files and hundreds of GB, path-confined editor (`resolve_within`), archive compress (`zip`, `tar.gz`) & extract (`zip`, `tar.gz`, `tgz`, `7z`, `rar`), download tickets, world/dimension reset & ZIP transfer, UPnP/NAT-PMP/PCP port mapping, and managed `playit.gg` / `cloudflared` / `frpc` tunnels |
| **Players, Catalogs, Datapacks & 3D Assets** | Online/offline player inspection, whitelist/allowlist/ops/bans (atomic JSON writes when stopped), **Modrinth / CurseForge / Hangar / SpigotMC** search/install/updates, dedicated **Datapacks** UI (`world/datapacks/` upload, Modrinth install, `.disabled` toggle, live `/reload`), and isometric 3D item/inventory visual previews |
| **Backups & Server Import** | **10 storage destinations** (`local`, `s3`, `google_drive`, `onedrive`, `dropbox`, `ftp`, `ftps`, `sftp`, `smb`, `webdav`), saving only elsewhere without a local copy, `STENC1` AES-256-GCM encryption, preview/restore, and **4 resumable import flows** (`archive`, `folder`, `directory`, `orphan`; folders with hundreds of thousands of files) |
| **Automation, Telemetry & Alerts** | Multi-action automation started by time or events for a server, a server group, or SectorTail as a whole (with conditions, testing & approval), scheduled world resets with automatic backup and undo on failure, CPU/RAM/disk/player metrics pushed via shared event bus (`5m`/`1h`/`1d` rollups), alert rules (with dry-run simulator) & incident approvals, printable/PDF reports, Discord Bot/Webhooks, and SMTP email delivery |
| **Security, Passkeys, SSO, RBAC & SFTP** | Argon2id (`argon2-cffi`), JWT (`joserfc`), `HttpOnly` cookie + CSRF (`X-CSRF-Token`), forced random first-boot admin password change, **Passkeys / WebAuthn**, **User Login OIDC/OAuth2 SSO** (isolated from backup OAuth), TOTP MFA + recovery codes, step-up re-auth (`X-Reauth-Token`), scoped RBAC/delegation, audit logs, and optional loopback-default embedded SFTP |
| **UI, PWA & Operations** | Next.js 16 App Router PWA (`@serwist/next`), Daydream Light & Twilight Dark themes, home and server overviews that each user can rearrange, a phone layout with a bottom tab bar, searchable shared settings that change most `.env` values without a restart, bilingual UI (`en_US` / `ja_JP`) + custom language pack preservation, health-gated startup supervisor, `.sha256`-verified updates, and offline CLI rollback |

### Supported Server Types (16 Total)

| Category | Supported Server Software | Primary Notes |
|---|---|---|
| **Official** | `vanilla`, `bedrock` | Vanilla Java JARs and Bedrock Dedicated Server (`bedrock` unsupported on Android Termux) |
| **Mod** | `forge`, `neoforge`, `fabric` | Automated installer execution, Modrinth/CurseForge mod & datapack workflows |
| **Plugin** | `paper`, `purpur`, `folia` | High-performance & regionized paper-fork plugin servers (Modrinth/Hangar/SpigotMC) |
| **Proxy** | `velocity`, `bungeecord`, `waterdogpe`, `viaproxy` | Java & Bedrock network proxies (non-gameplay world servers) |
| **Crossplay** | `geyser_standalone`, `bedrock_connect`, `mc_xbox_broadcast` | Standalone Geyser bridge & Bedrock console/Xbox broadcast utilities |
| **Hybrid** | `youer` | Combined Forge + Paper plugin/mod hybrid runtime |

> [!NOTE]
> **Platform & Environment Notes (`v0.0.16`)**: Passkeys/WebAuthn require HTTPS or `localhost`; UPnP/NAT-PMP/PCP requires a compatible LAN router without CGNAT (use built-in `playit.gg` / `cloudflared` / `frpc` tunneling otherwise); CurseForge requires an API key (saved in the app or as `CURSEFORGE_API_KEY`). See the [User Guide](docs/en/user-guide.md#known-limitations--roadmap) for full platform constraints.

---

## Visual Preview & UI Design

SectorTail adopts a yumekawa-inspired pastel design across paired Light ("Daydream") and Dark ("Twilight") themes built with Tailwind CSS v4 tokens and Framer Motion micro-interactions.

- Review [DESIGN.md](DESIGN.md) ([日本語](DESIGN.ja.md)) and [docs/design-tokens.json](docs/design-tokens.json) for the complete token catalog and all 26 first-party SVGs + 15 PNG icons under `frontend/public/images/`.
- All screenshots below are actual captures from an isolated synthetic demo environment (`docs/assets/screenshots/`, automatically excluded from compact production update ZIPs).

| Home (Daydream Light) | Home (Twilight Dark) |
|---|---|
| ![SectorTail Home (Light Theme)](docs/assets/screenshots/dashboard-light.png) | ![SectorTail Home (Dark Theme)](docs/assets/screenshots/dashboard-dark.png) |

| Console (Dark) | Automation (Light) | Analytics (Dark) |
|---|---|---|
| ![SectorTail Console](docs/assets/screenshots/console-dark.png) | ![SectorTail Automation](docs/assets/screenshots/automation-light.png) | ![SectorTail Analytics](docs/assets/screenshots/analytics-dark.png) |

---

## System Architecture

```mermaid
flowchart LR
    User["Browser / PWA"] -->|"HTTP & Default Same-Origin WS (/api/* Proxy + Cookie/CSRF)"| Next["Next.js Frontend (Port 3000)"]
    User -.->|"Optional Direct WS/API (NEXT_PUBLIC_WS_URL / NEXT_PUBLIC_API_URL)"| API["FastAPI Backend (Port 11443)"]
    Next -->|"Proxy /api/*"| API
    API --> DB["SQLite WAL (48 ORM Models)"]
    API --> MC["Minecraft Java & Bedrock Processes (16 Types)"]
    API --> SFTP["Embedded SFTP (Optional / Port 2222 / Default OFF)"]
    API --> Net["UPnP / NAT-PMP / Tunnels (playit, cloudflared, frpc)"]
    API --> Backup["10 Storage Targets (Local, S3, GDrive, OneDrive, Dropbox, FTP/FTPS, SFTP, SMB, WebDAV)"]
```

- **Unified Same-Origin Proxy (Default)**: Next.js (`FRONTEND_PORT=3000`) serves the UI and rewrites `/api/*` requests—including console WebSocket upgrades (`WS /api/console/{server_id}/ws?ticket=...`) and shared realtime event upgrades (`WS /api/events/ws?ticket=...`) when `NEXT_PUBLIC_WS_URL` / `NEXT_PUBLIC_API_URL` are unset—to FastAPI (`APP_PORT=11443`).
- **Automatic Polling Fallback & Optional Direct WS**: If a reverse proxy does not forward WebSocket upgrades, both the console and the shared realtime event bus seamlessly degrade to HTTP polling; setting `NEXT_PUBLIC_WS_URL` (or `NEXT_PUBLIC_API_URL`) routes WebSocket clients directly to port `11443` or an explicit WS endpoint.

---

## Supported Platforms & System Requirements

| Platform | Support Tier | Setup Tool | Production Entrypoint | Platform Notes & Constraints |
|---|---|---|---|---|
| **Ubuntu 22.04 / 24.04** | **`Full`** | `install-ubuntu-service.sh` (recommended `systemd`) or `setup-ubuntu.sh` | `sectortail.service` (`sectortail` user) or `start-ubuntu-prod.sh` | Dedicated `sectortail` user isolation, single hardened `systemd` unit (`deploy/sectortail.service`), `p7zip-full`, full `psutil` metrics |
| **Windows 10 / 11** | **`Full`** | `setup-windows.ps1` | `start-windows-prod.bat` | Native PowerShell/Batch supervisor, Win32 Job CPU/process tree management |
| **Docker / Compose** | **`Full`** | `docker compose up -d --build` | Non-root container (`tini` + `deploy/docker-entrypoint.sh`) | Persistent mounts for `data/`, `servers/`, `backups/`, `logs/`, `java_runtimes/`; upgrades via `--build` (or custom registry pull) |
| **Android Termux** | **`Experimental`** | `setup-termux.sh` | `start-termux-prod.sh` | Uses `backend/requirements-termux.txt`, system `pkg` OpenJDK (`21`, `23`, `24`, `25`) & `7zip`; Bedrock & Adoptium downloads unsupported; per-PID CPU metrics limited by SELinux |

### System Requirements

| Component | Requirement | Notes |
|---|---|---|
| **Python** | `3.11+` | Unified root `.venv` (`backend/requirements.txt`, or `backend/requirements-termux.txt` on Termux) |
| **Node.js** | `20.9+` | Installer floor required by Next.js 16 inside `frontend/`; CI verifies `20.18` and `22`, and Docker bundles `22` |
| **Java / OpenJDK** | `8` / `11` / `17` / `21` / `25` | Auto-discovered or Adoptium-managed on Linux/Windows; installed via Termux `pkg` on Android |
| **Archives & Database** | `p7zip-full` / `7zip`, bundled SQLite | WAL mode + foreign keys enabled automatically (`DATABASE_URL` configurable) |
| **Network Ports** | `3000/tcp` (UI + proxied API/WS) | Optional `11443/tcp` (direct backend/WS override) and `2222/tcp` (when `SFTP_ENABLED=true`) |

---

## Installation & Initial Setup

### Option A: Docker Compose (Recommended for Self-Hosting)

```bash
git clone https://github.com/sectorsky/SectorTail.git
cd SectorTail
# Recommended: generate a strong SECRET_KEY first, OR omit copying placeholder SECRET_KEY from .env.example
# (docker-compose env_file overrides container data/.env auto-generation if placeholder remains)
python3 scripts/init_env.py
docker compose up -d --build
```

> [!TIP]
> **Container Secret Auto-Generation**: If you copy `.env.example` to `.env`, replace `SECRET_KEY=change-me-to-a-random-secret-key-at-least-32-chars` with a random 32+ character key (or delete the placeholder `SECRET_KEY=` line) before running `docker compose up -d --build`. When `./data` is writable with no overriding `SECRET_KEY`, `deploy/docker-entrypoint.sh` automatically generates and persists a random `SECRET_KEY` in `data/.env`. Inspect `docker compose logs sectortail` or `data/initial_admin_password.txt` for the bootstrap `admin` password, then open `http://localhost:3000`.

### Option B: Native OS Setup & Production Launch

| OS | 1. Initialize Runtime & `.env` | 2. Start Production Supervisor |
|---|---|---|
| **Ubuntu / Linux (`systemd` Recommended)** | `sudo bash install-ubuntu-service.sh` | Managed automatically via `sectortail.service` (`sectortail` user in `/opt/sectortail`) |
| **Ubuntu / Linux (Foreground)** | `bash setup-ubuntu.sh` | `bash start-ubuntu-prod.sh` |
| **Windows 10 / 11** | `PowerShell -ExecutionPolicy Bypass -File setup-windows.ps1` | `start-windows-prod.bat` |
| **Android Termux** | `bash setup-termux.sh` | `bash start-termux-prod.sh` |

> [!CAUTION]
> **First-Boot Administrator Password & Production Security**
> On initial database creation, SectorTail generates a high-entropy random password for username `admin`, writes it with `0600` permissions to `data/initial_admin_password.txt` (path determined by `DATA_DIR`), and logs a startup notice. On first sign-in, you are redirected to `/security` and **must** set a new password before API management or SFTP access is permitted (which automatically deletes `data/initial_admin_password.txt`). Production mode (`APP_DEBUG=false`) refuses to start with placeholder or weak `SECRET_KEY` values or wildcard `CORS_ORIGINS`.

> [!NOTE]
> **LAN Firewall & Port Model**: Opening `3000/tcp` exposes the Web UI, proxied REST API, and default same-origin console WebSocket endpoint. Port `11443/tcp` only needs firewall exposure if you configure `NEXT_PUBLIC_WS_URL` or `NEXT_PUBLIC_API_URL` directly; otherwise reverse proxies forwarding WebSocket headers on port `3000` (or automatic HTTP polling fallback) require no extra backend port. Port `2222/tcp` is needed only if you enable the embedded SFTP server (`SFTP_ENABLED=true`).

---

## Stopping, Restarting, Updating & Rollback

### Stopping & Restarting SectorTail

| Deployment Mode | Stop Safely | Restart | Notes |
|---|---|---|---|
| **Docker Compose** | `docker compose stop` (or `docker compose down` without `-v`) | `docker compose restart` | `stop_grace_period: 90s` allows world saves; never pass `-v` unless intentionally removing volumes |
| **Ubuntu (Supervisor)** | `Ctrl+C` (or `SIGTERM`) in supervisor terminal | Re-run `bash start-ubuntu-prod.sh` | Cleanly terminates backend/frontend process trees and removes PID files |
| **Ubuntu (`systemd`)** | `sudo systemctl stop sectortail.service` | `sudo systemctl restart sectortail.service` | Uninstall via `sudo bash /opt/sectortail/install-ubuntu-service.sh --uninstall` |
| **Ubuntu (Dev `tmux`)** | `tmux kill-session -t sectortail-backend && tmux kill-session -t sectortail-frontend` | Re-run `bash start-ubuntu-dev.sh` | `nohup` fallback writes PIDs to `logs/server/{backend,frontend}.pid` |
| **Windows 10 / 11** | `Ctrl+C` in the `start-windows-prod.bat` console window | Re-run `start-windows-prod.bat` | Supervisor terminates backend/frontend trees cleanly via `taskkill /T` |
| **Android Termux** | `Ctrl+C` in the running Termux terminal | Re-run `bash start-termux-prod.sh` | Traps `INT`/`TERM` to clean up both backend and frontend processes |

> [!NOTE]
> **Graceful Shutdown of Running Minecraft Servers**: Stopping the SectorTail backend invokes `stop_managed_servers_on_shutdown()`, automatically stopping active managed Minecraft instances, flushing world data, and setting DB statuses to `stopped`. For planned maintenance, stopping servers from the Web UI beforehand is recommended.

### Updating & Emergency Rollback

| Environment / Method | How to Update | Rollback / Recovery | Detailed Guide |
|---|---|---|---|
| **Native OS Online Update** | Admin UI -> `/admin/update` (verifies `.sha256` / `SHA256SUMS.txt` & auto-restarts with exit code `42` under `start-*-prod` / `systemd`) | Select previous snapshot in `/admin/update` or run offline CLI | [Updating & Rollback](docs/en/updating-and-rollback.md)<br>`updating-and-rollback.md` |
| **Native OS Offline ZIP** | Download `SectorTail-v<version>.zip` + `.sha256`, verify checksum, upload at `/admin/update` | Run `bash rollback.sh` (Linux/Termux) or `rollback.bat` (Windows) | [Updating & Rollback](docs/en/updating-and-rollback.md)<br>`updating-and-rollback.md` |
| **Docker Compose** | Local build: `git pull && docker compose up -d --build` (custom registry: `docker compose pull && docker compose up -d`) | Check out previous Git tag/image and re-run `up -d --build` (or `up -d`) | [Deployment Guide](docs/en/deployment.md)<br>`deployment.md` |

Full commands for scheduled maintenance, service unregistering, OS-specific uninstallation, Git CLI updates, snapshot rollback options (`--list`, `--no-db`, `--backup-id`), and host-authenticated administrator emergency recovery (`recover-admin.sh` / `recover-admin.bat`) are covered in [Getting Started](docs/en/getting-started.md#6-stopping-restarting--updating-sectortail), [Operations & Logging](docs/en/operations.md), [Updating & Rollback](docs/en/updating-and-rollback.md), [Uninstalling SectorTail](docs/en/uninstalling.md), and [Administrator Emergency Recovery](docs/en/admin-recovery.md).

---

## Basic Usage

1. **First Login & Security Hardening**: Sign in as `admin` using `data/initial_admin_password.txt`, complete the mandatory password rotation at `/security`, and optionally enroll TOTP MFA + download recovery codes.
2. **Create or Import a Server**: Use the **Create Server** wizard (16 Java/Bedrock/Proxy/Crossplay/Hybrid types, Java runtime picker, EULA acceptance) or import existing instances via `archive`, `folder`, `directory`, or `orphan` adoption.
3. **Operate Console, Files, Players & Mods**: Stream live console output, edit `server.properties`, browse/edit/compress/extract files safely, reset or transfer worlds, inspect player inventories, and install mods/plugins from Modrinth or CurseForge.
4. **Automate Backups, Monitoring & Alerts**: Configure `BackupProfile` targets across up to 10 storage backends, automate tasks with `AutomationProfile`, define metric/threshold alert rules, and route notifications to Discord or SMTP email.
5. **Update & Rollback Safely**: Apply `.sha256`-verified updates via Admin Update (`/admin/update`, native installs) or rebuild containers cleanly in Docker, and recover natives offline anytime via `rollback.sh` / `rollback.bat`.

---

## Documentation Hub

Browse the complete, up-to-date catalog with status tracking in [`docs/en/index.md`](docs/en/index.md) ([日本語](docs/ja/index.md)):

| Role / Persona | Recommended Reading Sequence |
|---|---|
| **End Users** | [Documentation Index](docs/en/index.md) -> [Getting Started](docs/en/getting-started.md) -> [User Guide](docs/en/user-guide.md) -> [Import & Backup](docs/en/import-and-backup.md) -> [Automation & Monitoring](docs/en/automation-and-monitoring.md) -> [Updating & Rollback](docs/en/updating-and-rollback.md) |
| **Installers & Setup** | [Getting Started](docs/en/getting-started.md) -> [Configuration Reference](docs/en/configuration.md) -> [Deployment Guide](docs/en/deployment.md) -> [Updating & Rollback](docs/en/updating-and-rollback.md) -> [Uninstalling](docs/en/uninstalling.md) -> [`.env.example`](.env.example) |
| **Operators & Maintainers** | [Deployment Guide](docs/en/deployment.md) -> [Operations & Logging](docs/en/operations.md) -> [Updating & Rollback](docs/en/updating-and-rollback.md) -> [Uninstalling](docs/en/uninstalling.md) -> [Admin Recovery](docs/en/admin-recovery.md) -> [Security Model](docs/en/security-model.md) -> [Troubleshooting & FAQ](docs/en/troubleshooting-and-faq.md) |
| **Developers** | [Architecture](docs/en/architecture.md) -> [Development Guide](docs/en/development.md) -> [API & WebSocket](docs/en/api-and-websocket.md) -> [Database Schema](docs/en/database.md) -> [UI Design Guidelines](DESIGN.md) -> [Testing & Licensing](docs/en/testing-and-licensing.md) |
| **AI Coding Agents** | [AGENTS.md](AGENTS.md) ([日本語](AGENTS.ja.md)) -> [backend/AGENTS.md](backend/AGENTS.md) / [frontend/AGENTS.md](frontend/AGENTS.md) -> [Glossary](docs/en/glossary.md) |
| **Contributors & Release Managers** | [CONTRIBUTING.md](CONTRIBUTING.md) -> [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) -> [SECURITY.md](SECURITY.md) -> [Release Guide](docs/en/release-guide.md) -> [Release Checklist (v0.0.16)](docs/release/v0.0.16/RELEASE_CHECKLIST.md) / [Final Release Audit (v0.0.16)](docs/release/v0.0.16/FINAL_RELEASE_AUDIT.md) -> [Documentation Index](docs/en/index.md) -> [CHANGELOG.md](CHANGELOG.md) |

---

## Development & Contributing

SectorTail includes localized dev entrypoints (`start-ubuntu-dev.sh`, `start-windows-dev.bat`, `start-termux-dev.sh`) alongside backend pytest, frontend Vitest/Playwright suites, and 7 repository static checks:

```bash
ruff check backend scripts && .venv/bin/python -m pytest -W default backend/tests
python3 scripts/check_docs_sync.py --strict --require-full-tree && python3 scripts/check_i18n.py
(cd frontend && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js)
```

We warmly welcome bug reports, UX proposals, and design discussions via [GitHub Issues](https://github.com/sectorsky/SectorTail/issues). Under our clean-room stewardship policy, external code pull requests are not merged directly; please read [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), [Development Guide](docs/en/development.md), and [Testing & Licensing](docs/en/testing-and-licensing.md).

---

## Community & Issues

The maintainer (**SectorSky**) is Japanese, primarily communicates in Japanese, and is **still new to GitHub and open-source repository management**.

- **Bug Reports & Feature Requests Are Always Very Welcome!** Feel free to open a [GitHub Issue](https://github.com/sectorsky/SectorTail/issues) in **any language**—whether you want to report a bug, share unexpected behavior, or suggest new features and UX improvements.
- **Language & Replies**: For Issues written in languages other than Japanese, I read them with translation tools and do my best to reply in your language or in English. Because replies outside Japanese rely on translation tools, please understand that the phrasing may occasionally sound a bit unnatural.
- **GitHub Beginner Note**: Because I am still getting used to GitHub workflows, labels, and repository operations, there may occasionally be rough edges in how Issues or releases are handled—thank you for your patience and understanding!
- **Contributing & Security Guidelines**: External code Pull Requests are handled under the clean-room policy described in [CONTRIBUTING.md](CONTRIBUTING.md). Never post security vulnerabilities in public Issues—follow [SECURITY.md](SECURITY.md) instead.

---

## Contributors & Sponsors

To express our gratitude to everyone who helps improve and sustain SectorTail, we feature contributors and supporters on the in-app **Contributors & Sponsors** page (`/contributors`, backed by [`data/contributors.json`](data/contributors.json)) and in project documentation:

- **GitHub Sponsors**: You can support ongoing development directly via [GitHub Sponsors (`https://github.com/sponsors/sectorsky`)](https://github.com/sponsors/sectorsky) or from the in-app **Support & Donate** page (`/support`, backed by [`data/support.json`](data/support.json)).
- **Adopted Issues & Proposals**: Contributors whose bug reports, feature requests, or UX proposals submitted via [GitHub Issues](https://github.com/sectorsky/SectorTail/issues) are adopted are credited by name.
- **Donations & Sponsorships**: Supporters who donate to or sponsor the project are also credited by name.
- **Display Name & Privacy (Opt-Out)**: Credits are listed using your GitHub username or preferred display name. If you prefer to remain anonymous, opt out of being listed, or request removal later, please let us know at any time and we will promptly respect your preference.

---

## Security Reporting

Please **do NOT disclose potential security vulnerabilities in public Issues, Discussions, or Pull Requests**.  
Report security findings privately via GitHub **Security -> Advisories -> Report a vulnerability** as documented in [SECURITY.md](SECURITY.md) ([日本語](SECURITY.ja.md)) and review defense boundaries in [Security Model](docs/en/security-model.md).

---

## License & Copyright

- **License**: SectorTail is free software licensed under the **GNU General Public License v3.0 or later (`GPL-3.0-or-later`)** — see [LICENSE](LICENSE), [NOTICE](NOTICE), [`data/license/node-licenses.json`](data/license/node-licenses.json), and [`data/license/python-licenses.json`](data/license/python-licenses.json).
- **Mascot Artwork**: The images in [`frontend/public/images/cast/`](frontend/public/images/cast/) are not covered by the GPL. They may be used only as part of an unmodified copy of SectorTail; see [the terms](frontend/public/images/cast/LICENSE.md).
- **Copyright**: Copyright © 2026 SectorSky.

> [!IMPORTANT]
> **Unofficial Minecraft Tool Disclaimer**
> **NOT AN OFFICIAL MINECRAFT PRODUCT. NOT APPROVED BY OR ASSOCIATED WITH MOJANG OR MICROSOFT.**
>
> **Third-Party Trademarks**: Minecraft is a trademark of Mojang Synergies AB / Microsoft Corporation. Java and OpenJDK are trademarks of Oracle and/or its affiliates. Forge, NeoForge, Fabric, Paper, Purpur, Folia, Velocity, BungeeCord, WaterdogPE, ViaProxy, Geyser, Youer, Modrinth, CurseForge, Discord, Docker, Linux, Ubuntu, Windows, and Android remain the trademarks and property of their respective owners.

---

## FAQ & Support

- **Where is the initial admin password stored?** Check `data/initial_admin_password.txt` (or initial startup logs). Once you change the password on `/security`, the file is removed automatically.
- **Why does the console or live panel say it switched to polling mode?** When a reverse proxy terminates HTTP(S) on port `3000` (or `80`/`443`) without forwarding `Upgrade` / `Connection` WebSocket headers to `/api/console/{server_id}/ws` and `/api/events/ws`, SectorTail automatically falls back to HTTP polling. Configure Nginx or Caddy using [Deployment Guide](docs/en/deployment.md).
- **Why is my custom local backup path rejected?** For path traversal protection, local backups permit `BACKUP_DIR` plus explicit directories listed in `BACKUP_ALLOWED_LOCAL_ROOTS` in `.env`.
- **What happens if I rotate `SECRET_KEY`?** Changing `SECRET_KEY` invalidates active JWT sessions and renders existing encrypted database values (OAuth backup secrets, Discord Bot/webhook credentials, RCON passwords, SMTP passwords, backup encryption passwords, TOTP secrets) unreadable until reconfigured; follow [Operations & Logging](docs/en/operations.md).

Need more help? Read [Troubleshooting & FAQ](docs/en/troubleshooting-and-faq.md) or search [GitHub Issues](https://github.com/sectorsky/SectorTail/issues).
