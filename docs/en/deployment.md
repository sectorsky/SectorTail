# Production Deployment & Reverse Proxy Guide (`docs/en/deployment.md`)

> **Language / 言語**: **English** | [日本語](../ja/deployment.md)

This guide covers production deployment options across **Ubuntu (`systemd`)**, **Windows**, **Docker / Docker Compose**, and **Android Termux (Experimental)**, plus **Nginx** and **Caddy** HTTPS + WebSocket reverse proxy configurations.

---

## 1. Ubuntu / Linux (`systemd` & Health-Gated Supervisor)

Two production models are provided out of the box:

### Option 1A: Supervisor Launcher (Recommended for All-in-One Self-Updates)

```bash
bash setup-ubuntu.sh
bash start-ubuntu-prod.sh
```

`start-ubuntu-prod.sh` guarantees a valid `.env` via `scripts/init_env.py`, sets default `HOST=0.0.0.0` / `PORT=11443` (taking precedence over `.env` `APP_HOST`/`APP_PORT`), launches `scripts/startup_supervisor.py --ensure-build` (rebuilding `frontend/.next` on launch), starts Uvicorn (`11443`) + Next.js (`FRONTEND_PORT=3000`), monitors `/api/system/health`, and restarts both services cleanly when an in-app update exits with status `42`.

### Option 1B: Native `systemd` Units (`deploy/`)

```bash
bash setup-ubuntu.sh
bash start-ubuntu-prod.sh --install-systemd
```

Passing `--install-systemd` builds the frontend, templates [sectortail-backend.service](../../deploy/sectortail-backend.service) (`RestartForceExitStatus=42`) and [sectortail-frontend.service](../../deploy/sectortail-frontend.service) (`PartOf=sectortail-backend.service`) into `/etc/systemd/system/`, and enables both units via `systemctl enable --now`.

### Stopping, Restarting & Unregistering on Ubuntu

- **Foreground supervisor (`start-ubuntu-prod.sh`)**: Press `Ctrl+C` (or send `SIGTERM` to `startup_supervisor.py`); the supervisor waits up to `25s` for clean backend and Minecraft server shutdown, stops Next.js, and removes `sectortail.pid` / `sectortail-frontend.pid`.
- **`systemd` service lifecycle and removal**:

```bash
# Status, logs, stop, and restart
sudo systemctl status sectortail-backend.service sectortail-frontend.service
sudo journalctl -u sectortail-backend.service -f
sudo systemctl stop sectortail-backend.service sectortail-frontend.service
sudo systemctl restart sectortail-backend.service

# Disable auto-start and remove unit files
sudo systemctl disable --now sectortail-backend.service sectortail-frontend.service
sudo rm -f /etc/systemd/system/sectortail-backend.service /etc/systemd/system/sectortail-frontend.service
sudo systemctl daemon-reload
```

---

## 2. Windows 10 / 11

```powershell
PowerShell -ExecutionPolicy Bypass -File setup-windows.ps1
```

Launch production mode from Command Prompt or PowerShell:

```bat
start-windows-prod.bat
```

- Uses root `.venv\Scripts\python.exe`, sets default `HOST=0.0.0.0` / `PORT=11443` and `APP_DEBUG=false`, and invokes `scripts\startup_supervisor.py --ensure-build` (rebuilding `frontend/.next` on launch and polling `/api/system/health`).
- Open firewall TCP port `3000` (browser clients connect same-origin on port `3000` by default; open `11443` only if `NEXT_PUBLIC_WS_URL` / `NEXT_PUBLIC_API_URL` targets direct port `11443`, and `2222` if `SFTP_ENABLED=true`):

```powershell
New-NetFirewallRule -DisplayName "SectorTail Web" -Direction Inbound -Protocol TCP -LocalPort 3000 -Action Allow
```

- **Stopping & Restarting on Windows**: Press `Ctrl+C` in the running `start-windows-prod.bat` window (`startup_supervisor.py` terminates process trees cleanly via `taskkill /T`, stops managed Minecraft servers, and cleans up PID files). For `start-windows-dev.bat`, press `Ctrl+C` in both opened console windows.

---

## 3. Docker & Docker Compose (`Dockerfile` / `docker-compose.yml`)

[Dockerfile](../../Dockerfile) uses a four-stage build (`node:20-bookworm-slim`, `python:3.12-slim-bookworm`, `eclipse-temurin:21-jre-jammy`, minimal non-root runtime user `sectortail` PID 1 with `tini`).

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

---

## 4. Android Termux (Experimental)

```bash
bash setup-termux.sh
bash start-termux-prod.sh
```

- Installs dependencies directly into Termux system Python from `backend/requirements-termux.txt`, installs an available OpenJDK (`openjdk-21`, `23`, `24`, or `25`) + `7zip` via `pkg`, and builds Next.js using memory webpack caching (`IS_TERMUX` in [next.config.js](../../frontend/next.config.js)).
- **Stopping on Termux**: Press `Ctrl+C` inside the Termux session running `start-termux-prod.sh`, `start-termux.sh`, or `start-termux-dev.sh` so both backend and frontend processes terminate cleanly.
- **Documented Termux Limitations**: Mojang Bedrock Dedicated Server binaries and Eclipse Adoptium automatic downloads are not supported on Android Termux; system `pkg` OpenJDK manages Java versions, and per-PID CPU stats can be restricted by Android SELinux policies.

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
