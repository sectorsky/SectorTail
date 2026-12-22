# Getting Started with SectorTail (`docs/en/getting-started.md`)

> **Language / 言語**: **English** | [日本語](../ja/getting-started.md)

This guide walks you through prerequisites, installation across Docker or native OS environments, starting SectorTail, and completing the mandatory initial administrator security setup.

---

## 1. System Requirements & Platform Matrix

| Environment | Tier | Python | Node.js | Java / Archive Tools | Notes |
|---|---|---|---|---|---|
| **Ubuntu 22.04 / 24.04** | Full | `3.11+` | `20.9+` | Managed OpenJDK (or system JDK) + `p7zip-full` | Dedicated `sectortail` user + hardened `systemd` via `install-ubuntu-service.sh` |
| **Windows 10 / 11** | Full | `3.11+` | `20.9+` | Managed OpenJDK (or system JDK) | Native `.ps1` / `.bat` workflows; Win32 Job quotas |
| **Docker / Compose** | Full | Bundled (`3.12`) | Bundled (`22`) | Eclipse Temurin 21 + `p7zip-full` | Non-root container (default UID/GID `1000`; `PUID`/`PGID` adjustment requires starting as `user: "0:0"`) |
| **Android Termux** | Experimental | Termux `python` | `nodejs-lts` | `pkg` OpenJDK (`21`, `23`, `24`, `25`) + `7zip` | Bedrock Dedicated Server & Adoptium downloads unsupported |

- **Node.js Support Basis**: `20.9+` is the installer floor (Next.js 16 `engines`). CI verifies `20.18` and `22`, and Docker bundles `22`, so prefer Node.js `22`. The Ubuntu scripts install `22` when Node.js is missing or older than `20.9`; they do not replace an existing `20.9+`. Upstream support for Node.js 20 ended on `2026-04-30`, so upgrade hosts that still run it.
- **Client Browser**: Modern Chromium, Firefox, or Safari release (PWA installation supported over localhost or HTTPS).
- **Minecraft Runtimes**: Java Edition variants use Java versions matching each Minecraft release (Java 8, 17, or 21+ managed inside the Web UI or on host PATH). Bedrock Dedicated Server executes only on x86_64/supported Ubuntu & Windows hosts.

---

## 2. Option A: Docker Compose Quick Start

Using Docker is the fastest way to isolate SectorTail with persistent host volumes (`./data`, `./servers`, `./backups`, `./logs`, `./java_runtimes`):

```bash
git clone https://github.com/sectorsky/SectorTail.git
cd SectorTail
# Recommended: start directly so deploy/docker-entrypoint.sh auto-generates data/.env with a random SECRET_KEY,
# OR run `python3 scripts/init_env.py` / copy `.env.example` and replace SECRET_KEY (>= 32 chars) BEFORE starting:
docker compose up -d
```

Inspect container startup progress and health status:

```bash
docker compose logs -f sectortail
```

> [!IMPORTANT]
> If you copy `.env.example` to `.env`, you **must** replace the placeholder `SECRET_KEY` (`change-me-to-a-random-secret-key-at-least-32-chars`) before running `docker compose up -d`. Because `docker-compose.yml` passes root `.env` into process environment variables via `env_file`, leaving the placeholder in `.env` overrides container-generated `data/.env` and blocks startup in production mode (`APP_DEBUG=false`).

Look for the bootstrap notice printing where the initial administrator password was saved (`data/initial_admin_password.txt`). By default, SectorTail listens on `http://localhost:3000` (Web UI + same-origin `/api/*` rewrite & WebSocket proxy) and port `11443` (FastAPI backend HTTP + WebSocket).

---

## 3. Option B: Native OS Installation & Production Startup

Run setup scripts from the project root directory:

### Ubuntu / POSIX Linux

```bash
# Recommended production systemd installation (dedicated sectortail user in /opt/sectortail):
sudo bash install-ubuntu-service.sh

# Or lightweight local setup + foreground production launcher:
bash setup-ubuntu.sh
bash start-ubuntu-prod.sh
```

`install-ubuntu-service.sh` isolates SectorTail under `/opt/sectortail` with a dedicated `sectortail` system account and single hardened [deploy/sectortail.service](../../deploy/sectortail.service). For local development or foreground testing, `setup-ubuntu.sh` installs apt build dependencies (`p7zip-full`, `tmux`, Pillow image libs), verifies Python `>= 3.11` and Node.js `>= 20.9`, creates `.venv` and `frontend/node_modules`, and invokes `scripts/init_env.py` to create `.env` with a fresh random `SECRET_KEY`.

### Windows 10 / 11

```powershell
# Run once if PowerShell script execution is restricted:
# Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
PowerShell -ExecutionPolicy Bypass -File setup-windows.ps1
```

Launch production mode from Command Prompt or PowerShell:

```bat
start-windows-prod.bat
```

### Android Termux (Experimental)

```bash
bash setup-termux.sh
bash start-termux-prod.sh
```

Termux installs packages directly into Termux system Python via `backend/requirements-termux.txt`, installs an available `openjdk-*` + `7zip` package, and builds Next.js using memory webpack caching configured in [next.config.js](../../frontend/next.config.js).

> [!NOTE]
> All `start-*-prod` launchers preserve caller-provided `HOST`/`PORT` overrides or otherwise read `.env` `APP_HOST`/`APP_PORT` (defaulting to `0.0.0.0`/`11443`) and invoke [scripts/startup_supervisor.py](../../scripts/startup_supervisor.py) with `--ensure-build`, which propagates the resolved backend port into `next build`/`next start`, monitors `/api/system/health` (`Dockerfile` `HEALTHCHECK` probes `/api/health`), and cleanly orchestrates restarts after updates (exit code `42`).

---

## 4. First-Boot Administrator Bootstrap & Security Flow

Never expect hardcoded weak credentials (`admin` / `admin`) on fresh installations:

1. **Random Bootstrap Password**: On first database creation (`create_default_admin` in `backend/database.py`), SectorTail creates username `admin` with a random high-entropy password, writes it strictly with `0600` file permissions to `data/initial_admin_password.txt` (resolved relative to `DATA_DIR`), and prints the file path on startup.
2. **Sign In at `http://localhost:3000`**: Enter `admin` and the generated password from `data/initial_admin_password.txt`.
3. **Forced Password Rotation on `/security`**: While `must_change_password` is active, SectorTail automatically redirects you to `/security` and blocks general API management and SFTP access until you set a strong new password.
4. **Automatic Cleanup**: As soon as you update the administrator password, `data/initial_admin_password.txt` is automatically deleted from disk.
5. **Recommended Next Security Step**: Enable **TOTP Multi-Factor Authentication (MFA)** under `/security` (or enforce MFA for administrators under `/admin/security`) and store your one-time recovery codes safely offline.

---

## 5. Ports & Reverse Proxy Summary

| Port | Purpose | Access Recommendation |
|---|---|---|
| `3000` (`FRONTEND_PORT`) | Next.js Web UI & default same-origin `/api/*` + WebSocket proxy | Open on LAN or reverse-proxy behind TLS (Nginx/Caddy) |
| `11443` (`APP_PORT` / `PORT`) | FastAPI backend HTTP + WebSocket (`/api/console/{id}/ws`) | Keep local if proxying through Next.js (`3000`) or Nginx/Caddy; expose only if `NEXT_PUBLIC_WS_URL` / `NEXT_PUBLIC_API_URL` targets direct port `11443` |
| `2222` (`SFTP_PORT`) | Optional embedded SFTP server (`SFTP_ENABLED=false` default) | Keep disabled or bound to `127.0.0.1` unless explicitly needed |
| `25565+` / `19132/udp` | Managed Minecraft Java / Bedrock server ports | Open only the game ports configured on your active servers |

Next step: Read [User Guide](user-guide.md) to create or import your first Minecraft server, or jump to [Configuration](configuration.md) and [Deployment](deployment.md) for production HTTPS setup.

---

## 6. Stopping, Restarting & Updating SectorTail

### Stopping & Restarting Safely

When the SectorTail backend receives a shutdown signal (`Ctrl+C` / `SIGTERM`), `stop_managed_servers_on_shutdown` sends graceful stop commands to active Minecraft instances so worlds save cleanly and DB state syncs to `stopped`. For planned maintenance, stopping active servers from the Web UI beforehand is still recommended.

```bash
# Docker Compose (stop while keeping containers, or stop and remove containers without touching host data)
docker compose stop
docker compose down          # Never add `-v` unless intentionally wiping volumes
docker compose restart

# Ubuntu / Linux (foreground supervisor started via start-ubuntu-prod.sh)
# Press Ctrl+C in the running terminal (or send SIGTERM to startup_supervisor.py).

# Ubuntu / Linux (hardened systemd unit installed via install-ubuntu-service.sh)
sudo systemctl stop sectortail.service
sudo systemctl restart sectortail.service
sudo systemctl status sectortail.service
sudo journalctl -u sectortail.service -f

# Ubuntu / Linux (development launcher start-ubuntu-dev.sh)
tmux kill-session -t sectortail-backend && tmux kill-session -t sectortail-frontend
# Or when tmux is absent (nohup fallback):
# kill "$(cat logs/server/backend.pid)" "$(cat logs/server/frontend.pid)"
```

```bat
REM Windows 10 / 11 (start-windows-prod.bat): press Ctrl+C in the supervisor console window
REM Windows Dev (start-windows-dev.bat): press Ctrl+C in both Backend & Frontend windows
```

On **Android Termux** (`start-termux-prod.sh`, `start-termux.sh`, `start-termux-dev.sh`), press `Ctrl+C` in the active Termux session to stop both backend and frontend cleanly.

### Updating & Rolling Back

- **Native Installations (Online / Offline ZIP)**: Sign in as an administrator and open **`/admin/update`**, which downloads or verifies `.sha256`-checked archives, snapshots code and DB to `data/update_backups/`, rebuilds, and auto-restarts under `start-*-prod` or `systemd` (exit code `42`).
- **Docker Compose**: Run `git pull && docker compose up -d --build` (or `docker compose pull && docker compose up -d` when pulling from your own registry). In-app ZIP updates are intentionally blocked inside containers (`HTTP 409`).
- **Emergency Offline Rollback**: Run `bash rollback.sh` (Ubuntu/Termux) or `rollback.bat` (Windows) from the repository root.

See [Updating & Rollback](updating-and-rollback.md), [Deployment](deployment.md), [Operations](operations.md), and [Uninstalling](uninstalling.md) for complete lifecycle and removal instructions across every OS and container environment.
