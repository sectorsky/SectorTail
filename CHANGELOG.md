# Changelog (`CHANGELOG.md`)

> **Language / 言語**: **English** | [日本語 (CHANGELOG.ja.md)](CHANGELOG.ja.md)

All notable changes to **SectorTail** are documented in this file.  
Format loosely follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and semantic versioning tracked in [data/app-info.json](data/app-info.json); see [Release Guide](docs/en/release-guide.md) for the release and release-notes publishing workflow.

---

## [Unreleased]

- Future post-`v0.0.2` enhancements and community requests will be tracked on [GitHub Issues](https://github.com/sectorsky/SectorTail/issues).

---

## [0.0.2] - 2026-12-10

### Added
- **Ubuntu Least-Privilege `systemd` Installer (`install-ubuntu-service.sh`)**: Idempotent installer setting up `/opt/sectortail` under dedicated non-login system user `sectortail`, pre-creating `/var/cache/sectortail` (`0750`), validating system Python/Node runtimes against user-home toolchains and `ProtectHome=yes` path boundaries, preserving executable bits on extensionless binaries during `--fix-permissions`, supporting safe WAL-consistent copy migration (`--migrate-from`), and providing clean `--uninstall` / `--remove-user` teardown.
- **Single Hardened `systemd` Unit (`deploy/sectortail.service`)**: Consolidated supervisor unit with `User=sectortail`, `Group=sectortail`, `UMask=0027`, `KillMode=mixed`, `TimeoutStopSec=120`, `LimitNOFILE=65536`, `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`, `NoNewPrivileges=yes`, empty `CapabilityBoundingSet=`, `CacheDirectory=sectortail`, and `Environment=` defaults ordered before `EnvironmentFile=`.

### Changed
- **Ubuntu Launchers, Rollback & SQLite File Permissions**: Consolidated legacy `sectortail-backend.service` and `sectortail-frontend.service` into `deploy/sectortail.service`; updated `start-ubuntu-prod.sh --install-systemd` to delegate safely to `/opt/sectortail` when invoked under user home paths; added active-service protection and guarded root-to-owner privilege dropping to `rollback.sh`; clamped POSIX SQLite database/WAL/SHM files (`sector_tail.db*`) to `0600` in `backend/database.py`; increased supervisor non-container backend stop timeout to `45s`; added `deploy/*.service` cleanup to `update_archive.py` / `rollback_update.py`.

---

## [0.0.1] - 2026-11-27

### Added
- **Multi-Edition Minecraft Server Management**: Full lifecycle support (create, configure, start, stop, restart, clone, delete) across **16 server types** in 6 categories (`vanilla`, `bedrock`, `forge`, `neoforge`, `fabric`, `paper`, `purpur`, `folia`, `velocity`, `bungeecord`, `waterdogpe`, `viaproxy`, `geyser_standalone`, `bedrock_connect`, `mc_xbox_broadcast`, `youer`).
- **Live Console, Shared Event Bus, Files, Datapacks & Players**: Single-use WebSocket console streaming plus shared application-wide realtime event bus (`WS /api/events/ws` across notifications, tasks/lifecycle, dashboard/alerts, and metrics) with automatic HTTP polling fallback, `server.properties` editing, confined file manager (`resolve_within`), archive compress (`zip`, `tar.gz`) & extract (`zip`, `tar.gz`, `tgz`, `7z`, `rar`), world/dimension reset & ZIP transfer, dedicated **Datapacks** management UI (`world/datapacks/` upload, Modrinth install, `.disabled` toggle, live `/reload`), online/offline player administration, **Modrinth / CurseForge / Hangar / SpigotMC** Mod/Plugin browsers, and isometric 3D item/inventory previews.
- **Automated Port Forwarding & Tunneling**: Gateway diagnostics and automatic router port mapping via UPnP IGD / NAT-PMP / PCP with periodic lease renewal, plus 3-way external tunnel orchestration (`playit.gg`, Cloudflare Quick/Token `cloudflared`, and FRP `frpc`) with SHA-256 verified binary downloads stored under protected `data/tunnels/`.
- **Backups & Import Pipelines**: 10 storage destinations (`local`, `google_drive`, `s3`, `onedrive`, `dropbox`, `ftp`, `ftps`, `sftp`, `smb`, `webdav`), archive encryption/restore, and 4 server import flows (`archive`, `folder`, `directory`, `orphan`).
- **Automation, Telemetry, Alerts & Notifications**: Multi-action cron scheduler with next-run evaluation & confirmation gates, CPU/RAM/disk/player metrics with live WS push and daily rollups, alert rules (with dry-run simulator) & incident approvals, printable/PDF telemetry reports, Discord Bot/Webhooks, and SMTP email delivery.
- **Security, Passkeys, OIDC SSO, RBAC & Embedded SFTP**: Argon2id password hashing (`argon2-cffi`), JWT sessions (`joserfc`), `HttpOnly` auth cookies + CSRF double-submit tokens (`X-CSRF-Token`), forced random initial admin password rotation (`/security`), **Passkeys / WebAuthn** (passwordless login, MFA step-up, and reauthentication via `cbor_minimal` + `cryptography`), **User Login OIDC/OAuth2 SSO** (PKCE S256, HKDF state binding, strict isolation from backup OAuth, JIT provisioning OFF by default), TOTP MFA + single-use recovery codes, step-up re-authentication (`X-Reauth-Token`), scoped RBAC/delegation, structured audit logs, and optional loopback-bound embedded SFTP (`SFTP_ENABLED=false` by default).
- **Cross-Platform, Containerization & Updating**: Ubuntu (`setup-ubuntu.sh`, `start-ubuntu-prod.sh --install-systemd`), Windows (`setup-windows.ps1`), Docker / Docker Compose (`Dockerfile`, `docker-compose.yml`, non-root `deploy/docker-entrypoint.sh`), Android Termux Experimental (`setup-termux.sh`), SHA-256 verified updates, CycloneDX 1.6 SBOMs, and offline CLI rollback (`rollback.sh` / `rollback.bat`).
- **Yumekawa-Styled Pastel UI, Bilingual i18n & Documentation**: Tailwind CSS v4 Daydream Light & Twilight Dark UI, Next.js 16 `@serwist/next` PWA, `en_US` / `ja_JP` i18n with custom user pack preservation, GPL-3.0-or-later compliance (`LICENSE`, `NOTICE`, third-party license inventories), and full bilingual EN/JA documentation suite (`docs/en/`, `docs/ja/`).
