# Troubleshooting & Frequently Asked Questions (`docs/en/troubleshooting-and-faq.md`)

> **Language / 言語**: **English** | [日本語](../ja/troubleshooting-and-faq.md)

Use this reference to diagnose common startup, reverse-proxy, Java, storage, Windows, and Android Termux operational issues.

---

## 1. Startup & Health Gate Issues

### Production Startup Rejects `SECRET_KEY`
- **Symptom**: Backend refuses to start with `CRITICAL SECURITY ERROR: Weak or default SECRET_KEY detected in production mode!`.
- **Resolution**: Set `SECRET_KEY` in `.env` to a cryptographically random string with at least 32 characters and 8+ distinct characters (or run `python3 scripts/init_env.py` on a fresh installation without `.env`), and ensure `CORS_ORIGINS` contains explicit origins without `*`.

### Initial Admin Password Cannot Be Found
- **Symptom**: First login asks for password for `admin`.
- **Resolution**: Read `data/initial_admin_password.txt` (relative to `DATA_DIR`) created with `0600` permissions on initial DB bootstrap, or check container startup logs (`docker compose logs sectortail`). After signing in and updating the password at `/security`, the bootstrap file is automatically deleted.

### "Cannot reach SectorTail" Covers the Screen

SectorTail is stopped, restarting, or cannot be reached over the network. The screen underneath stays as it is, including open windows and what you had typed, and comes back as soon as the connection does. Uploads continue by themselves.

### A Server Is No Longer Started or Restarted Automatically

Automatic starts and restarts stop when a server keeps crashing. Fix the probable cause shown on the server page, then start the server manually. See "Crash Analysis and Blocking of Automatic Starts" in [Automation & Monitoring](automation-and-monitoring.md) for the conditions and how to remove the block.

---

## 2. Reverse Proxy, WebSocket & Cookie Issues

### Console or Live Panel Switches to "HTTP Polling Mode"
- **Cause**: The browser cannot upgrade `WS /api/console/{server_id}/ws?ticket=...` or `WS /api/events/ws?ticket=...`—commonly because an external reverse proxy forwards only plain HTTP without WebSocket `Upgrade`/`Connection` headers, or because explicit `NEXT_PUBLIC_WS_URL`/`NEXT_PUBLIC_API_URL` points to port `11443` while firewall rules block it. (Without overrides, browsers connect same-origin via Next.js `/api/*` rewrites.)
- **Resolution**: Configure WebSocket `Upgrade` / `Connection` forwarding for `/api/(console/[^/]+|events)/ws` using the Nginx or Caddy templates in [Deployment](deployment.md), or open TCP port `11443` if you explicitly opt into direct backend WebSocket routing.

### Login Loop Behind HTTPS Reverse Proxy (CSRF or Cookie Rejection)
- **Cause**: `COOKIE_SECURE_MODE=true` is enabled on plain HTTP `localhost`, or the reverse proxy strips `X-Forwarded-Proto` while `PROXY_TRUSTED_HOSTS` does not list the proxy IP.
- **Resolution**: Set `PROXY_TRUSTED_HOSTS` in `.env` to your proxy IP (e.g., `127.0.0.1,::1`), forward `X-Forwarded-Proto` and `X-Forwarded-For`, keep `COOKIE_SECURE_MODE=auto` (or `false` strictly for local non-TLS LAN testing), and verify `CORS_ORIGINS` matches your browser origin scheme, host, and port cleanly.

---

## 3. Java Runtimes, Backups & Platform Quirks

### Local Backup Directory Rejected
- **Symptom**: Configuring a `local` backup target path fails validation.
- **Resolution**: For path traversal protection, local targets only allow paths under `BACKUP_DIR` or explicit roots listed in `BACKUP_ALLOWED_LOCAL_ROOTS` in `.env`. Add the external drive/mount path to `BACKUP_ALLOWED_LOCAL_ROOTS` and restart SectorTail.

### A Backup Shows "Failed, held locally"
- **Symptom**: With "Elsewhere only", the backup could not be sent to any destination. The latest one is kept locally.
- **Resolution**: Find and remove the cause with "Test connection" in the backup settings, then press "Send again" in the history. If you do not need it, press "Discard".

### "A restore was cut short" and the Server Cannot Start
- **Symptom**: The connection or SectorTail stopped during a restore, so old and new files may be mixed.
- **Resolution**: Restore again on the backup screen. Use "Allow starting anyway" only if that is impossible, for example because the destination can no longer be reached.

### Remote Backup Target Blocked (`private network` Error)
- **Resolution**: Loopback (`127.0.0.0/8`, `::1`, `localhost`), link-local/cloud metadata (`169.254.0.0/16`), and CGNAT ranges are **always blocked** against SSRF. By default `BACKUP_ALLOW_PRIVATE_NETWORK=false` also blocks RFC1918/ULA private LAN targets; allow it under Shared settings > Basics, or set `BACKUP_ALLOW_PRIVATE_NETWORK=true`, only when connecting intentionally to a trusted local NAS or self-hosted S3/MinIO server.

### "Its port is used by another app" and the Server Does Not Start
- **Symptom**: Another app, or a server that has not fully ended, uses a port of the server. Connections that a stopped server left behind do not cause this error; the start waits until they are gone.
- **Resolution**: Search the system log for `is still taken`. It names the port, its state, and the process that uses it, as far as permissions allow. Close that app or change the port of the server.

### Windows Port or File-Lock Symptoms
- Check Windows Firewall TCP rules (`3000`, and `11443` if exposing direct backend API/WS) and avoid editing open daily `.log` files directly with programs that lock writes exclusively. Use `/api/admin/logs/tail` (Admin Log Viewer UI) or `PowerShell Get-Content -Wait`.

### A Reserved World Reset Fails and the Server Does Not Start
- **Resolution**: Check Notifications for the cause. Fix it, for example by freeing disk space, and start the server again, or cancel the reservation in the World tab of the server settings.
- **If the message says the world could not be put back**: The files are kept in `.sectortail-world-reset` in the server folder. Do not delete it. Check the disk and any process using the files, then start the server again. SectorTail retries putting the world back at every start.

### A Large Import or Upload Stops Partway
- **The connection was lost or the tab was closed**: Open the import screen, or the files of the server, and choose the same folder or files again. Only the rest is sent.
- **"... could not be replaced" appears**: Close the program or stop the server that uses the file, then press "Try again". The destination is still as it was before the upload.
- **"A proxy on the way allows only very small uploads" appears**: Raise the limit of your reverse proxy (`client_max_body_size` in Nginx; the example in the [Deployment Guide](deployment.md) uses `1024M`).
- **"There is not enough free space for servers" appears**: Free some space on the drive that holds the `servers` folder, then press "Continue".
- **It takes very long**: You can also copy the folder to the SectorTail machine yourself and register it. See "Importing a Large Folder" in [Import & Backup](import-and-backup.md).

### Android Termux Constraints (`Experimental`)
- Mojang Bedrock Dedicated Server and Eclipse Adoptium automatic downloads are unsupported on Termux (`pkg install openjdk-21` provides Java). Per-PID CPU telemetry may show restricted values depending on Android kernel/SELinux restrictions, and webpack uses memory caching automatically via `IS_TERMUX`.

---

## 4. Frequently Asked Questions (FAQ)

- **Why is Swagger UI (`/api/docs`) returning `404`?** Production mode (`APP_DEBUG=false`) intentionally disables `/api/docs`, `/api/redoc`, and `/openapi.json`. Set `APP_DEBUG=true` only in isolated development environments.
- **Why do update actions fail with HTTP `409` in Docker?** `SECTOR_TAIL_CONTAINER=1` blocks in-place ZIP patching inside immutable containers; update local-build Compose deployments with `git pull && docker compose up -d --build` (or `docker compose pull && docker compose up -d` when using a custom registry image).
- **How do I recover if a manual update breaks startup?** Run `bash rollback.sh` (Ubuntu/Termux) or `rollback.bat` (Windows) from the repository root (`--list` shows saved backup snapshots under `data/update_backups/`).
- **Why does frontend build fail during update/restart with `getPostCssPlugins` (`Cannot find module '@tailwindcss/postcss'`)?** Running `npm install` or `npm ci` while `NODE_ENV=production` is set in the environment strips `devDependencies` required for Next.js CSS/Tailwind compilation. On Ubuntu `systemd` (`/opt/sectortail`), re-run `sudo bash install-ubuntu-service.sh` (or repair `node_modules` under the `sectortail` user with `sudo runuser -u sectortail -- env -u NODE_ENV -u NPM_CONFIG_PRODUCTION -u NPM_CONFIG_OMIT NPM_CONFIG_CACHE=/var/cache/sectortail/npm bash -c 'cd /opt/sectortail/frontend && npm ci --include=dev && NODE_ENV=production npm run build'`); on Git checkouts, re-run `setup-ubuntu.sh`, `setup-windows.ps1`, or `setup-termux.sh`.
- **Why do Servers (`/servers`) and System Logs (`/admin/logs`) return `404 This page could not be found.` after updating `v0.0.7` via Web UI `/admin/update`?** Earlier updaters (`v0.0.1`–`v0.0.7`) excluded directory names `servers` and `logs` at every depth inside `EXCLUDED_DIR_NAMES`, stripping 18 files under `frontend/src/app/servers/**`, `frontend/src/app/admin/logs/page.tsx`, and `frontend/src/components/logs/*.tsx`. Restore them non-destructively without touching `servers/`, `backups/`, `data/`, or `.env`: on Ubuntu `systemd` (`/opt/sectortail`), pull the latest Git checkout and run `sudo bash install-ubuntu-service.sh`; on native Git checkouts, run `git pull --ff-only`, re-run `bash setup-ubuntu.sh` (`setup-windows.ps1` on Windows / `bash setup-termux.sh` on Termux), and restart SectorTail.
- **Will updating overwrite my custom language JSON?** No. Only `en_US.json` and `ja_JP.json` are managed built-ins (`BUILTIN_LANG_FILES`); all other custom `data/lang/*.json` packs are preserved automatically.
- **How do I recover or remove an incomplete downloading server or persistent failed-task notice?** Click **Retry Download** directly on the incomplete `ServerCard` (or **Retry** on the failed notification), or delete the incomplete server cleanly from the card's "…" menu. Failed notifications can be dismissed from the Home **Needs attention** widget via **Acknowledge** (or removed via the Notification Center delete / **Clear finished** controls).
- **Where are the uninstallation steps for each OS and installation method?** Follow [Uninstalling SectorTail](uninstalling.md) for step-by-step removal instructions (both preserving data and full deletion) covering Ubuntu `systemd` (`/opt/sectortail`), manual Ubuntu Git/ZIP, Windows, Docker Compose, and Android Termux.
