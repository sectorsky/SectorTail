# Changelog (`CHANGELOG.md`)

> **Language / 言語**: **English** | [日本語 (CHANGELOG.ja.md)](CHANGELOG.ja.md)

All notable changes to **SectorTail** are documented in this file.  
Format loosely follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and semantic versioning tracked in [data/app-info.json](data/app-info.json); see [Release Guide](docs/en/release-guide.md) for the release and release-notes publishing workflow.

---

## [Unreleased]

- Future post-`v0.0.1` enhancements tracked under Known Limitations & Roadmap (Passkeys / WebAuthn, user OAuth SSO, UPnP / NAT-PMP / tunnel integration, Hangar / SpigotMC providers, and Datapacks management UI).

---

## [0.0.1] - 2026-11-27

### Added
- **Multi-Edition Minecraft Server Management**: Full lifecycle support (create, configure, start, stop, restart, clone, delete) across **16 server types** in 6 categories (`vanilla`, `bedrock`, `forge`, `neoforge`, `fabric`, `paper`, `purpur`, `folia`, `velocity`, `bungeecord`, `waterdogpe`, `viaproxy`, `geyser_standalone`, `bedrock_connect`, `mc_xbox_broadcast`, `youer`).
- **Live Console, Files & Players**: Single-use WebSocket console streaming with automatic HTTP polling fallback, `server.properties` editing, confined file manager (`resolve_within`), archive compress (`zip`, `tar.gz`) & extract (`zip`, `tar.gz`, `tgz`, `7z`, `rar`), world/dimension reset & ZIP transfer, online/offline player administration, Modrinth & CurseForge Mod/Plugin browser, and isometric 3D item/inventory previews.
- **Backups & Import Pipelines**: 10 storage destinations (`local`, `google_drive`, `s3`, `onedrive`, `dropbox`, `ftp`, `ftps`, `sftp`, `smb`, `webdav`), archive encryption/restore, and 4 server import flows (`archive`, `folder`, `directory`, `orphan`).
- **Automation, Telemetry, Alerts & Notifications**: Multi-action cron scheduler with next-run evaluation & confirmation gates, CPU/RAM/disk/player metrics with daily rollups, alert rules (with dry-run simulator) & incident approvals, printable/PDF telemetry reports, Discord Bot/Webhooks, and SMTP email delivery.
- **Security, RBAC & Embedded SFTP**: Argon2id password hashing (`argon2-cffi`), JWT sessions (`joserfc`), `HttpOnly` auth cookies + CSRF double-submit tokens (`X-CSRF-Token`), forced random initial admin password rotation (`/security`), TOTP MFA + single-use recovery codes, step-up re-authentication (`X-Reauth-Token`), scoped RBAC/delegation, structured audit logs, and optional loopback-bound embedded SFTP (`SFTP_ENABLED=false` by default).
- **Cross-Platform, Containerization & Updating**: Ubuntu (`setup-ubuntu.sh`, `start-ubuntu-prod.sh --install-systemd`), Windows (`setup-windows.ps1`), Docker / Docker Compose (`Dockerfile`, `docker-compose.yml`, non-root `deploy/docker-entrypoint.sh`), Android Termux Experimental (`setup-termux.sh`), SHA-256 verified updates, CycloneDX 1.6 SBOMs, and offline CLI rollback (`rollback.sh` / `rollback.bat`).
- **Yumekawa-Styled Pastel UI, Bilingual i18n & Documentation**: Tailwind CSS v4 Daydream Light & Twilight Dark UI, Next.js 16 `@serwist/next` PWA, `en_US` / `ja_JP` i18n with custom user pack preservation, GPL-3.0-or-later compliance (`LICENSE`, `NOTICE`, third-party license inventories), and full bilingual EN/JA documentation suite (`docs/en/`, `docs/ja/`).
