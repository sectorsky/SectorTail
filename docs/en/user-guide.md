# SectorTail User Guide (`docs/en/user-guide.md`)

> **Language / 言語**: **English** | [日本語](../ja/user-guide.md)

This guide covers day-to-day server administration features available inside the SectorTail Web UI across **16 supported Minecraft server types**, real-time consoles, files, players, mods/plugins, worlds, and PWA accessibility.

---

## 1. Dashboard & All 16 Supported Server Types

From **Dashboard** (`/dashboard`) and **Servers** (`/servers`), operators with appropriate RBAC permissions can create, start, stop, force-stop, restart, clone, tag, and remove server instances.

| Category | Type Identifier | Notes |
|---|---|---|
| **Official** | `vanilla`, `bedrock` | Mojang Java Edition & Bedrock Dedicated Server (Bedrock unsupported on Android Termux) |
| **Mod** | `forge`, `neoforge`, `fabric` | Installer automation + CurseForge/Modrinth mod discovery & updates |
| **Plugin** | `paper`, `purpur`, `folia` | High-performance Bukkit/Paper/Folia runtimes (`plugins/` destination routing) |
| **Proxy** | `velocity`, `bungeecord`, `waterdogpe`, `viaproxy` | Network routing proxies (world reset & world operations disabled since proxies host no worlds) |
| **Crossplay** | `geyser_standalone`, `bedrock_connect`, `mc_xbox_broadcast` | Standalone Geyser bridge & Bedrock/Xbox LAN/console broadcast helpers |
| **Hybrid** | `youer` | Hybrid Forge + Paper runtime supporting dual mod/plugin ecosystems |

- **Minecraft EULA**: Before starting Java Edition servers requiring Mojang EULA acceptance, SectorTail prompts and manages `eula.txt` explicitly upon user confirmation.
- **Java Runtimes (`/admin/java` & Server Settings)**: Inspect detected system JDKs, determine the required Java major version per Minecraft release, and install isolated Eclipse Adoptium runtimes into `JAVA_DIR` (`java_runtimes/`, unavailable on Termux where system `pkg` OpenJDK is used).

---

## 2. Live Console, Commands & Logs

Open `/servers/[id]/console` or `/servers/[id]/logs` to observe and control running instances:

- **Single-Use Ticket WebSocket Streaming**: The browser obtains a short-lived ticket via `POST /api/console/{server_id}/ws-ticket` and establishes `WS /api/console/{server_id}/ws?ticket=...` over the same origin by default (`NEXT_PUBLIC_WS_URL` or `NEXT_PUBLIC_API_URL` may target direct port `11443`).
- **Automatic HTTP Polling Fallback**: If WebSocket upgrading (`Upgrade` headers) or configured WS connectivity fails in your network path, SectorTail transparently falls back to HTTP log polling so control remains uninterrupted.
- **Stopped-Server Inspection**: Stopped Java servers display trailing lines from `latest.log`; Bedrock servers report live stream status explicitly when file logging is unavailable.
- **Dedicated Instance Logs**: Server stdout/stderr are stored cleanly under `logs/instances/<server_id>.log` without polluting system API logs.

---

## 3. Server Settings, Worlds & File Manager

Inside `/servers/[id]/settings` and `/servers/[id]/files`:

- **`server.properties` & Startup Parameters**: Edit server ports, difficulty, MOTD (with Minecraft color preview), memory limits (`-Xms`/`-Xmx`), validated custom JVM flags, and crash auto-restart rules.
- **File Manager**: Browse, preview, edit UTF-8 text files, upload files, move/rename/copy/delete entries, compress `.zip` / `.tar.gz` archives or extract `.zip` / `.tar.gz` / `.tgz` / `.7z` / `.rar` archives (with ZipSlip, symlink, and decompression-size guards), download single files via short-lived one-time tickets (`POST /api/files/{server_id}/download-ticket`), or run `POST /api/files/{server_id}/batch-download` direct streaming. All operations remain strictly confined within the instance directory (`resolve_within`).
- **Cross-Server File Transfer**: Transfer worlds, configs, or jars cleanly between SectorTail servers under `/files` (`/api/transfer/...`).
- **World / Dimension Management**: Perform safe dimension resets (Overworld / Nether / End depending on edition) or import/export world ZIP packages while the server is stopped.

---

## 4. Players, 3D Item Previews & Mods / Plugins

- **Player Management (`/servers/[id]/players`)**: Inspect active players, issue kicks, manage whitelist/allowlist, operators (`ops`), and bans/unbans. Offline changes serialize atomically into server JSON configuration files.
- **3D Item & Inventory Rendering**: Supported player/inventory views query localized assets (`/api/assets`, `/api/servers/{id}/players/...`) to render Minecraft blocks and items visually.
- **Mods, Plugins & Modpacks (`/servers/[id]/mods`)**: Search **Modrinth** and **CurseForge** (when `CURSEFORGE_API_KEY` is configured), install compatible builds into `mods/` or `plugins/` automatically by server category, install supported modpacks with SSRF allowlist, download size caps, ZipSlip/symlink, and launch-script guards, and track/apply available updates (using SHA-1 hash matching on Modrinth update queries).

---

## 5. Personal Security, UI Themes & PWA / i18n

- **Personal Security (`/security`)**: Change passwords, configure TOTP Authenticator MFA (`otpauth://`), regenerate or verify recovery codes, and inspect/revoke active browser sessions.
- **Themes & Accessibility**: Toggle Light ("Daydream") and Dark ("Twilight") modes cleanly from the header; respects `prefers-reduced-motion`.
- **PWA Installation**: Install SectorTail as a Progressive Web App (`@serwist/next` with `~offline` fallback route) from Chromium/Edge/Safari over `localhost` or HTTPS.
- **Multilingual Support (`en_US` & `ja_JP`)**: Switch UI language in user/global settings. Administrators or translators adding custom language JSONs under `data/lang/*.json` retain them cleanly across software updates.

---

<a id="known-limitations--roadmap"></a>
## 6. Known Limitations & Roadmap

The following capabilities are **not included in SectorTail v0.0.1** and remain under evaluation for future releases:

- **Passkeys / WebAuthn authentication** (v0.0.1 uses password + TOTP MFA + recovery codes).
- **User OAuth / OIDC SSO login** (OAuth 2.0 integrations in v0.0.1 are dedicated solely to cloud backup providers such as Google Drive, OneDrive, and Dropbox).
- **Automated UPnP / NAT-PMP port forwarding or tunneling** (configure router/firewall port forwarding or reverse proxies manually).
- **Hangar and SpigotMC direct catalog providers** (v0.0.1 integrates Modrinth and CurseForge).
- **Dedicated Datapacks management UI** (manage datapacks inside `world/datapacks/` via File Manager for now).
- **Real-time WebSocket channels outside server consoles** (dashboard/notifications/metrics update via reactive polling/fetching).
