# Uninstalling SectorTail Across Environments (`docs/en/uninstalling.md`)

> **Language / 言語**: **English** | [日本語](../ja/uninstalling.md)

This guide explains how to cleanly unregister, disable, or completely remove **SectorTail** across every supported operating system and installation medium—choosing either to **preserve** your Minecraft worlds, backups, and database, or to **purge everything** cleanly.

See also: [Documentation Index](index.md) · [Getting Started](getting-started.md) · [Deployment](deployment.md) · [Operations](operations.md) · [Updating & Rollback](updating-and-rollback.md)

---

## 1. Pre-Uninstall Checklist (All Environments)

Before stopping services or deleting any files, confirm the following:

1. **Gracefully Stop Running Minecraft Servers**: Stop active servers from the SectorTail Web UI (or console `stop` command) so worlds flush chunks safely to disk before shutting down SectorTail itself.
2. **Release Active Tunnels & Router Port Mappings**: Stop or disable active `playit.gg`, `cloudflared`, or `frpc` tunnel endpoints and toggle off UPnP/NAT-PMP mappings in the Web UI if you no longer want forwarded ports open.
3. **Decide What Data to Preserve or Back Up**:
   - `servers/`: All Minecraft worlds, `server.properties`, mods, plugins, and datapacks.
   - `backups/`: Local backup archives created by SectorTail.
   - `data/sector_tail.db` (plus `-wal` / `-shm` only while SectorTail is **stopped**): Users, roles, server metadata, automations, and alert rules.
   - `.env` (or `data/.env` in Docker): `SECRET_KEY`, ports, and proxy settings. (Encrypted credentials stored in the database are protected by a key derived from `SECRET_KEY` and cannot be decrypted without preserving it.)
   - `data/tunnels/`, `data/sftp_host_key`, `java_runtimes/` (or `data/java/`), and custom `data/lang/*.json`: Optional downloaded binaries, host keys, Java runtimes, and custom translations.

> [!CAUTION]
> **Preventing SQLite Database Corruption During Backups**: Always stop SectorTail completely before copying `data/sector_tail.db`. Never copy only `.db` without its matching `-wal` / `-shm` sidecar files while the service is running.

---

## 2. Installation Mediums & Data Locations Summary

| Environment / Medium | Background Service / Process | System Cache / Auxiliary Files | Application Directory | Retained User Data Directories |
|---|---|---|---|---|
| **Ubuntu / Linux (`systemd`)** | `sectortail.service` in `/etc/systemd/system/` | `/var/cache/sectortail`, optional `/etc/systemd/system/sectortail.service.d/`, user `sectortail` | `/opt/sectortail` | `/opt/sectortail/{servers,backups,data,logs,java_runtimes,.env}` (or custom paths set in `.env`) |
| **Ubuntu / Linux (Manual Git / ZIP)** | `start-ubuntu-prod.sh` / `start-ubuntu-dev.sh` (`tmux` or `nohup` PIDs) | None outside install directory | `<install_dir>` (including `.venv`, `frontend/.next`, `frontend/node_modules`) | `<install_dir>/{servers,backups,data,logs,java_runtimes,.env}` |
| **Windows 10 / 11 (ZIP / Git Batch)** | `start-windows-prod.bat` / `start-windows-dev.bat` console windows (or manual Task Scheduler task) | Windows Firewall rule (`SectorTail Web`, if added) | `<install_dir>` (including `.venv`, `frontend\.next`, `frontend\node_modules`) | `<install_dir>\{servers,backups,data,logs,java_runtimes,.env}` |
| **Docker / Docker Compose** | Container defined in [docker-compose.yml](../../docker-compose.yml) | Docker volumes (if any) & local built Docker image | Clone directory containing `Dockerfile` & `docker-compose.yml` | Host bind mounts `./servers`, `./backups`, `./data`, `./logs`, `./java_runtimes`, `.env` |
| **Android Termux (Experimental)** | `start-termux-prod.sh` / `start-termux-dev.sh` / `start-termux.sh` | Termux Python/Node global state or `pkg` packages (optional to keep) | `~/SectorTail` (or custom clone path) | `~/SectorTail/{servers,backups,data,logs,.env}` |

---

## 3. Ubuntu / Linux (`systemd` Service at `/opt/sectortail`)

Installations deployed with [install-ubuntu-service.sh](../../install-ubuntu-service.sh) run under the unprivileged `sectortail` system account with hardened `systemd` directives.

### Pattern A: Unregister `systemd` Service While Keeping All Data (`/opt/sectortail`)

Use `--uninstall` when you want to stop and disable auto-start, remove unit files and `/var/cache/sectortail`, and leave all server data untouched (or before re-installing/moving):

```bash
# 1. Gracefully stop Minecraft servers in Web UI first, then unregister the service:
sudo bash /opt/sectortail/install-ubuntu-service.sh --uninstall

# Verify the unit is disabled/removed:
systemctl status sectortail.service || true
```

`--uninstall` stops and disables `sectortail.service` (as well as legacy `sectortail-backend.service` / `sectortail-frontend.service` if present), deletes unit files and `/etc/systemd/system/*.service.d` drop-ins, clears `/var/cache/sectortail`, and runs `systemctl daemon-reload` without touching `/opt/sectortail`.

### Pattern B: Complete Removal (Including System User, Reverse Proxy Config & `/opt/sectortail`)

```bash
# 1. Back up any worlds/backups/DB you still need (optional):
sudo mkdir -p /root/sectortail-backup
sudo cp -a /opt/sectortail/servers /opt/sectortail/backups /opt/sectortail/data /opt/sectortail/.env /root/sectortail-backup/

# 2. Verify no processes owned by sectortail remain, then unregister unit + remove user/group:
sudo systemctl stop sectortail.service || true
sudo bash /opt/sectortail/install-ubuntu-service.sh --uninstall --remove-user

# 3. Remove the application directory (adjust custom paths if configured in .env):
sudo rm -rf /opt/sectortail
```

If you configured an external reverse proxy or firewall rule, remove those manually as needed:

```bash
# Optional: remove Nginx / Caddy site config and reload, and close UFW firewall rule if previously opened:
# sudo rm -f /etc/nginx/sites-enabled/sectortail.conf /etc/nginx/sites-available/sectortail.conf && sudo systemctl reload nginx
# sudo ufw delete allow 3000/tcp
```

> [!TIP]
> Check `sudo grep -E '^(SERVERS_DIR|BACKUP_DIR|DATA_DIR|LOG_DIR|JAVA_DIR)=' /root/sectortail-backup/.env` (or before removing `.env`) if you ever pointed SectorTail at directories outside `/opt/sectortail`, and clean those up intentionally only if no longer needed.

---

## 4. Ubuntu / Linux (Manual Installation: Git Clone / ZIP)

For installations started via [start-ubuntu-prod.sh](../../start-ubuntu-prod.sh) or [start-ubuntu-dev.sh](../../start-ubuntu-dev.sh):

```bash
# 1. Stop any running SectorTail foreground supervisor, dev tmux sessions, or nohup PIDs:
tmux kill-session -t sectortail-backend 2>/dev/null || true
tmux kill-session -t sectortail-frontend 2>/dev/null || true
if [ -f logs/server/backend.pid ]; then kill "$(cat logs/server/backend.pid)" 2>/dev/null || true; fi
if [ -f logs/server/frontend.pid ]; then kill "$(cat logs/server/frontend.pid)" 2>/dev/null || true; fi
pkill -f "scripts/startup_supervisor.py" 2>/dev/null || true

# 2. Verify no SectorTail or child Java/Bedrock processes remain inside the directory:
ps aux | grep -E "sectortail|startup_supervisor|uvicorn" | grep -v grep || true

# 3. (Optional) Copy worlds, backups, data/, and .env to a safe archive location first:
# cp -a servers backups data .env ~/sectortail-archive/

# 4. Delete the installation directory (includes .venv, frontend/node_modules, and frontend/.next):
cd ..
rm -rf SectorTail
```

Note: Shared OS packages installed by [setup-ubuntu.sh](../../setup-ubuntu.sh) (such as `python3`, `nodejs`, `git`, `p7zip-full`, `tmux`) are standard system packages and may be used by other applications; only remove them with `apt` if you are certain nothing else on the host depends on them.

---

## 5. Windows 10 / 11 (ZIP / Git Batch Installation)

For Windows deployments set up with [setup-windows.ps1](../../setup-windows.ps1) and launched via `start-windows-prod.bat` / `start-windows-dev.bat`:

### Step 1: Stop Running Processes & Scheduled Auto-Start

1. Press `Ctrl+C` in the running `start-windows-prod.bat` console window (or both Backend and Frontend windows for `start-windows-dev.bat`) and wait for SectorTail to stop managed Minecraft instances.
2. If you manually registered a **Task Scheduler** task or Startup shortcut, disable and delete it.
3. Confirm no orphaned Python, Node.js, or Java processes are still locking files inside your SectorTail folder before deleting:

```powershell
# PowerShell: inspect processes running inside the SectorTail path (adjust path if customized)
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*SectorTail*" } | Select-Object ProcessId, Name, CommandLine
```

### Step 2: Back Up Data, Remove Firewall Rules & Delete Folder

```powershell
# 1. Optional: copy servers\, backups\, data\, and .env to another drive/folder before deletion.
# 2. Remove the inbound firewall rule if you created one during setup:
Remove-NetFirewallRule -DisplayName "SectorTail Web" -ErrorAction SilentlyContinue

# 3. Delete the SectorTail folder (includes .venv, frontend\node_modules, and frontend\.next):
Remove-Item -Recurse -Force "C:\path\to\SectorTail"
```

---

## 6. Docker / Docker Compose

Deployments managed through [Dockerfile](../../Dockerfile) and [docker-compose.yml](../../docker-compose.yml) isolate runtime packages inside the container image while persisting user data via host bind mounts (`./data`, `./servers`, `./backups`, `./logs`, `./java_runtimes`).

### Pattern A: Stop & Remove Containers While Preserving Host Data

```bash
# Run from the directory containing docker-compose.yml:
docker compose down
```

This stops the container safely (`stop_grace_period: 90s` allows world saves) and removes the container and default network while keeping `./servers`, `./backups`, `./data`, `./logs`, `./java_runtimes`, and `.env` intact.

### Pattern B: Complete Removal (Containers, Images, Named Volumes & Host Data)

```bash
# 1. (Optional) Back up ./servers, ./backups, ./data, and .env before proceeding.

# 2. Stop and remove containers, networks, any volumes, and locally built SectorTail images:
docker compose down -v --rmi local --remove-orphans

# 3. Prune unused build cache if reclaiming disk space (optional):
# docker builder prune

# 4. Delete the compose directory including bind-mounted data (use sudo if container UID altered permissions):
cd ..
rm -rf SectorTail
```

---

## 7. Android Termux (`Experimental`)

For Android Termux environments set up via [setup-termux.sh](../../setup-termux.sh) and launched with `start-termux-prod.sh` / `start-termux-dev.sh` / `start-termux.sh`:

```bash
# 1. Press Ctrl+C in the active Termux session to stop backend & frontend processes.
#    If needed, confirm no leftover python/node/java processes remain:
pgrep -af "startup_supervisor|uvicorn|next" || true

# 2. (Optional) Back up worlds/backups/data to Termux shared storage first:
# termux-setup-storage
# cp -r ~/SectorTail/servers ~/SectorTail/backups ~/SectorTail/data ~/storage/downloads/sectortail-backup/

# 3. Remove the SectorTail directory:
cd ~
rm -rf ~/SectorTail
```

Note: Termux dependencies installed globally into Termux system Python via [backend/requirements-termux.txt](../../backend/requirements-termux.txt) and `pkg` tools (`openjdk-*`, `nodejs-lts`, `7zip`) remain available for other Termux projects unless you uninstall unused packages manually (`pkg uninstall ...`). See [Troubleshooting & FAQ](troubleshooting-and-faq.md) if you are reinstalling cleanly.
