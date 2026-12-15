# Production Deployment & Reverse Proxy Guide (`docs/en/deployment.md`)

> **Language / 言語**: **English** | [日本語](../ja/deployment.md)

This guide covers production deployment options across **Ubuntu (`systemd`)**, **Windows**, **Docker / Docker Compose**, and **Android Termux (Experimental)**, plus **Nginx** and **Caddy** HTTPS + WebSocket reverse proxy configurations.

---

## 1. Ubuntu / Linux (`systemd` & Health-Gated Supervisor)

Two production models are provided out of the box:

### Option 1A: Hardened `systemd` Service with Dedicated User `sectortail` (Recommended)

For permanent Ubuntu / Linux server hosting, install SectorTail under `/opt/sectortail` owned by an unprivileged system user (`sectortail`, no interactive login shell) managed by a single hardened unit ([deploy/sectortail.service](../../deploy/sectortail.service)):

```bash
# Run from a cloned repository (even inside /home/...); syncs clean code to /opt/sectortail:
sudo bash install-ubuntu-service.sh
# Equivalent shortcut (automatically targets /opt/sectortail when invoked under /home):
bash start-ubuntu-prod.sh --install-systemd
```

What `install-ubuntu-service.sh` performs idempotently:
- **Pre-flight & Isolation Guards**: Verifies system-wide Python `>=3.11` and Node.js `>=20.9.0` (rejecting user-home toolchains such as `nvm`/`pyenv` under `ProtectHome=yes`), blocks unprivileged service ports `<1024` (terminate TLS/80/443 at Nginx/Caddy instead), rejects install or `.env` data paths inside `/home`, `/root`, or `/run/user`, and checks parent directory traversal permissions.
- **Dedicated Account & Cache Setup**: Creates system user/group `sectortail:sectortail` and pre-creates `/var/cache/sectortail` (`0750`), builds `.venv` and `frontend/.next` as `sectortail`, generates `.env` (`0600`), enforces non-destructive permissions (`u+rwX,g+rX,g-w,o-rwx`, keeping `+x` on binaries, `0600` on `.env`, `data/initial_admin_password.txt`, `data/sftp_host_key`, and `data/sector_tail.db*`), and stops/removes any legacy two-unit files before enabling `sectortail.service`.

Common installer operations and migration options:

```bash
# Repair ownership/permissions after manually placing worlds, plugins, or server files:
sudo bash /opt/sectortail/install-ubuntu-service.sh --fix-permissions

# Migrate safely from an existing directory (copies runtime data + WAL-safe DB after stopping old processes):
sudo bash install-ubuntu-service.sh --migrate-from /opt/legacy-sectortail

# Install to a custom non-home system path (e.g. /srv/sectortail) with custom ports:
sudo bash install-ubuntu-service.sh --dir /srv/sectortail --port 11443 --frontend-port 3000

# Uninstall systemd configuration & cache (preserves servers/, backups/, data/, .env):
sudo bash /opt/sectortail/install-ubuntu-service.sh --uninstall
```

### Option 1B: Foreground Supervisor Launcher (`start-ubuntu-prod.sh`)

```bash
bash setup-ubuntu.sh
bash start-ubuntu-prod.sh
```

`start-ubuntu-prod.sh` guarantees a valid `.env` via `scripts/init_env.py`, honors caller `HOST`/`PORT` overrides or otherwise lets `scripts/startup_supervisor.py --ensure-build` resolve `.env` `APP_HOST`/`APP_PORT` (defaulting to `0.0.0.0`/`11443`), propagates the resolved backend port to Next.js rewrites (`APP_PORT`), starts Uvicorn + Next.js (`FRONTEND_PORT=3000`), monitors `/api/system/health`, and restarts both services cleanly when an in-app update exits with status `42`.

### Stopping, Restarting & Unregistering on Ubuntu

- **Foreground supervisor (`start-ubuntu-prod.sh`)**: Press `Ctrl+C` (or send `SIGTERM` to `startup_supervisor.py`); the supervisor waits up to `45s` for clean backend and Minecraft server shutdown, stops Next.js, and removes `sectortail.pid` / `sectortail-frontend.pid`.
- **`systemd` service lifecycle (`sectortail.service`)**: The unit uses `KillMode=mixed` and `TimeoutStopSec=120` so `systemctl stop` signals `startup_supervisor.py` first rather than racing child Minecraft JVMs, and enforces `LimitNOFILE=65536`, `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`, and `NoNewPrivileges=yes`. Because `/opt/sectortail` is writable to `sectortail` under `ReadWritePaths`, in-app updates via `/admin/update` work seamlessly without privilege escalation.

```bash
# Status, logs, stop, and restart
sudo systemctl status sectortail.service
sudo journalctl -u sectortail.service -f
sudo systemctl stop sectortail.service
sudo systemctl restart sectortail.service

# Disable auto-start and unregister unit & drop-ins (keeps /opt/sectortail server data intact)
sudo bash /opt/sectortail/install-ubuntu-service.sh --uninstall
```

For full removal of `/opt/sectortail`, user `sectortail`, or manual Ubuntu installs, see [Uninstalling SectorTail (Ubuntu)](uninstalling.md#3-ubuntu--linux-systemd-service-at-optsectortail).

---

## 2. Windows 10 / 11

```powershell
PowerShell -ExecutionPolicy Bypass -File setup-windows.ps1
```

Launch production mode from Command Prompt or PowerShell:

```bat
start-windows-prod.bat
```

- Uses root `.venv\Scripts\python.exe`, lets `scripts\startup_supervisor.py --ensure-build` resolve `HOST`/`PORT` > `.env` `APP_HOST`/`APP_PORT` > `0.0.0.0`/`11443` with `APP_DEBUG=false`, builds `frontend/.next`, and polls `/api/system/health`.
- Open firewall TCP port `3000` (browser clients connect same-origin on port `3000` by default; open `11443` only if `NEXT_PUBLIC_WS_URL` / `NEXT_PUBLIC_API_URL` targets direct port `11443`, and `2222` if `SFTP_ENABLED=true`):

```powershell
New-NetFirewallRule -DisplayName "SectorTail Web" -Direction Inbound -Protocol TCP -LocalPort 3000 -Action Allow
```

- **Stopping & Restarting on Windows**: Press `Ctrl+C` in the running `start-windows-prod.bat` window (`startup_supervisor.py` terminates process trees cleanly via `taskkill /T`, stops managed Minecraft servers, and cleans up PID files). For `start-windows-dev.bat`, press `Ctrl+C` in both opened console windows. To uninstall SectorTail cleanly on Windows, follow [Uninstalling SectorTail (Windows)](uninstalling.md#5-windows-10--11-zip--git-batch-installation).

---

## 3. Docker & Docker Compose (`Dockerfile` / `docker-compose.yml`)

[Dockerfile](../../Dockerfile) uses a four-stage build (`node:22-bookworm-slim`, `python:3.12-slim-bookworm`, `eclipse-temurin:21-jre-jammy`, minimal non-root runtime user `sectortail` PID 1 with `tini`).

```bash
# Omit root .env to let docker-entrypoint.sh auto-generate a random SECRET_KEY in data/.env,
# OR run `python3 scripts/init_env.py` / copy `.env.example` and MUST replace SECRET_KEY (>= 32 chars) first:
docker compose up -d
```

- **Persistent Host Bind Mounts**: `./data`, `./servers`, `./backups`, `./logs`, `./java_runtimes` preserve DBs, worlds, Java installations, managed tunnel binaries/configs (`data/tunnels/`), and auto-generated `data/.env`. (Container `HEALTHCHECK` probes `/api/health`; note that UPnP/NAT-PMP router discovery requires `--network host` when running in Docker, whereas `playit.gg`, `cloudflared`, and `frpc` tunnels work inside standard bridge networking.)
- **Container Update Guard**: `SECTOR_TAIL_CONTAINER=1` blocks in-place ZIP updater endpoints (`HTTP 409`). Upgrade local-build Compose deployments with `git pull && docker compose up -d --build` (or `docker compose pull && docker compose up -d` when pulling from your own container registry), preserving `stop_grace_period: 90s` so worlds flush safely.
- **Volume Ownership**: By default the image runs as `USER sectortail` (`1000:1000`). If you override `user: "0:0"` in Compose with custom `PUID` / `PGID` environment variables, `deploy/docker-entrypoint.sh` adjusts ownership cleanly and drops privileges to `sectortail` via `gosu`.
- **Docker Lifecycle Commands (Stop, Restart & Rebuild Update)**:

```bash
docker compose stop                       # Stop container gracefully (waits up to stop_grace_period: 90s)
docker compose restart                    # Restart running container
docker compose down                       # Stop & remove container while preserving ./data, ./servers, ./backups
git pull && docker compose up -d --build  # Rebuild and update local Compose deployment
```

To remove Docker containers, volumes, images, or bind-mount directories cleanly, see [Uninstalling SectorTail (Docker)](uninstalling.md#6-docker--docker-compose).

---

## 4. Android Termux (Experimental)

```bash
bash setup-termux.sh
bash start-termux-prod.sh
```

- Installs dependencies directly into Termux system Python from `backend/requirements-termux.txt`, installs an available OpenJDK (`openjdk-21`, `23`, `24`, or `25`) + `7zip` via `pkg`, and builds Next.js using memory webpack caching (`IS_TERMUX` in [next.config.js](../../frontend/next.config.js)).
- **Stopping on Termux**: Press `Ctrl+C` inside the Termux session running `start-termux-prod.sh`, `start-termux.sh`, or `start-termux-dev.sh` so both backend and frontend processes terminate cleanly.
- **Documented Termux Limitations**: Mojang Bedrock Dedicated Server binaries and Eclipse Adoptium automatic downloads are not supported on Android Termux; system `pkg` OpenJDK manages Java versions, and per-PID CPU stats can be restricted by Android SELinux policies. For clean Termux removal, see [Uninstalling SectorTail (Termux)](uninstalling.md#7-android-termux-experimental).

---

## 5. Production HTTPS + WebSocket Reverse Proxy Templates

Never expose plain HTTP or direct backend ports directly over the public internet. Configure TLS termination with WebSocket upgrades for `/api/console/.../ws` and `/api/events/ws`, set `PROXY_TRUSTED_HOSTS=127.0.0.1,::1` (or your proxy IP), `COOKIE_SECURE_MODE=auto` (or `true`), and exact `CORS_ORIGINS=https://panel.example.com` inside `.env` (align `WEBAUTHN_RP_ID` / `WEBAUTHN_ORIGINS` with your HTTPS origin if using Passkeys).

### Nginx Template

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl http2;
    server_name panel.example.com;

    ssl_certificate     /etc/letsencrypt/live/panel.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/panel.example.com/privkey.pem;

    client_max_body_size 1024M;

    # WebSocket console & shared event bus traffic directly to FastAPI backend
    location ~ ^/api/(console/[^/]+|events)/ws$ {
        proxy_pass http://127.0.0.1:11443;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 3600s;
    }

    # Web UI + REST API through Next.js same-origin server
    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_request_buffering off;
    }
}
```

### Caddy Template

```caddyfile
panel.example.com {
    @sectortail_ws {
        path_regexp ^/api/(console/[^/]+|events)/ws$
    }
    reverse_proxy @sectortail_ws 127.0.0.1:11443
    reverse_proxy 127.0.0.1:3000
}
```

Caddy automatically negotiates TLS certificates, forwards `X-Forwarded-Proto` / `X-Forwarded-For`, and supports WebSocket upgrades cleanly on `@sectortail_ws`.

---

## 6. Administrator Emergency Recovery Across Environments

If an administrator account loses its password, MFA device, or passkeys, use the host-authenticated recovery CLI or one-shot startup trigger (see [Admin Recovery Guide](admin-recovery.md)):

```bash
# Ubuntu systemd installation (auto-drops root privileges to DB owner)
sudo /opt/sectortail/recover-admin.sh

# Docker Compose interactive recovery
docker compose exec sectortail ./recover-admin.sh
```

- **Windows**: Run `recover-admin.bat` from the installation directory.
- **Docker GUI / NAS**: Create `<DATA_DIR>/RESET_ADMIN_REQUEST` and restart SectorTail; it is unlinked before mutating SQLite and writes a 30-minute `0600` temporary password to `<DATA_DIR>/admin_recovery_password.txt`.
