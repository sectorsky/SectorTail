# SectorTail User Guide (`docs/en/user-guide.md`)

> **Language / 言語**: **English** | [日本語](../ja/user-guide.md)

This guide covers day-to-day server administration features available inside the SectorTail Web UI across **16 supported Minecraft server types**, real-time consoles, files, players, mods/plugins, worlds, and PWA accessibility.

---

## 1. Finding Your Way & All 16 Supported Server Types

### Finding Your Way

There are five destinations on every device. They are on the left on a computer and at the bottom on a phone.

| Destination | What it is for |
|---|---|
| **Home** (`/dashboard`) | See what needs attention, how your servers are, what happened while you were away, and what to do next |
| **Servers** (`/servers`) | Add, import, start, and stop servers |
| **Notifications** (`/notifications`) | Switch between the inbox, the trouble log, and notification rules with tabs |
| **Analytics** (`/analytics`) | See how player counts and load change over time |
| **Settings** (`/settings`) | One entry point, in color-coded groups, for your own settings, settings for all servers, users and permissions, the system, and records. Only items you may open are shown |

- Opening a server pins its name, state, and start or stop button to the top. The tabs below lead straight to the console, players, backups, and more. On a phone, the destinations are tiles with icons; press "Close menu" to hide them. Restart and force stop are in the "…" menu.
- In the server list, the "…" menu opens **Search and filter** (name, status, category, tag) and **Select several** (start, stop, or restart servers together).
- **Group servers together** in the same menu keeps servers that work together, such as a proxy and its worlds, in one frame in the list, the sidebar, and on the home page. The order in the group is the order in which they start. Everyone sees the same groups.
  - **Start all** starts the servers one at a time, each once the previous one accepts connections, and stops at the first failure. Servers that are already running are left alone, and **Start the rest** in the notice carries on from there. **Stop all** goes the other way round and continues after a failure. **Restart all** touches only servers that are running. The work goes on when you close the browser, and you can cancel it before the next server.
  - While a group is working, its servers cannot be started, stopped, or edited one by one; only a forced stop is accepted, and it ends the group operation. Servers you have no permission for are left out, and the confirmation says so.
  - Select the name of a group to open its page. On the **Automation** tab, SectorTail can take over routine work on the whole group, such as a restart every morning or a stop when nobody is playing. Work on a single server belongs in the automations of that server.
- Settings that most people never change are folded into "Advanced settings". The closed heading still names what is inside. Turn on **Always open advanced settings** on the settings page to see them from the start on every device.
- Press **Ctrl+K** (⌘K on a Mac) to jump to a page or server by name. Page names used up to `v0.0.11` work too.

| Name up to `v0.0.11` | Current name |
|---|---|
| Dashboard | Home |
| Server Management | Servers |
| Analytics & Metrics | Analytics |
| Alert rules | Notifications → Notification rules |
| Incident history | Notifications → Trouble log |
| Access Control (RBAC) | Settings → Users & permissions |
| File Manager | Servers → "…" → File Manager |

### Creating Your First Server

A new installation opens the getting started guide, which you can reopen from **Settings → System → Getting started guide**. Creating a server takes three decisions.

1. **How to play**: Pick one of four suggestions, or choose from all 16 types with "Choose from all 16 server types".
2. **Name and version**: Memory, port, and the rest already have suitable values. Open "Advanced settings" to change them.
3. **Leave it to SectorTail**: Restarting after an error and automatic backups are already selected. Turn off what you do not want.

Choose "Decide everything myself" to see every field on one page. It opens this way from the start when "Always open advanced settings" is on.

### When Automatic Backups Run

Backups first stay on the device running SectorTail (locally). To keep them on a USB disk, a NAS, or Google Drive as well, or not to keep them locally at all, open "Where to save" in the backup settings. See "Where Backups Are Saved" in [Import & Backup](import-and-backup.md).

Your answer to "Will it stay on overnight?" creates a backup profile that keeps the seven newest copies, and an automation that runs it. Both can be changed later on the backup and automation pages.

| Answer | When it saves |
|---|---|
| Yes | Every day at 4:00 |
| No | After five minutes with nobody online, or one minute after the server stops. It saves only if the server was played for at least 10 minutes in total since the last backup |

With "No", powering off right after playing is fine: the backup runs about a minute after SectorTail starts the next time. Proxies offer only the daily schedule.

### Inviting Friends

**Invite friends** on a server's overview gives you the address that suits each friend.

- **Same Wi-Fi**: Send the address as shown.
- **Somewhere else**: Prepare one of these once. The way that suits your connection is listed first.
  - **Port forwarding**: "Open automatically" configures the router through UPnP / NAT-PMP. "Set it up myself" lists what to enter on the router's settings page (this computer's address, the port, TCP or UDP) and the address to share. If you have already forwarded the port, friends can join right away.
  - **Home IP address**: When you open "Set it up myself" and your router cannot tell the address, an outside service (`api.ipify.org` or `checkip.amazonaws.com`) is asked automatically. The address stays covered until you press "Show". Turn the lookup off under **Settings → Network & Tunnels → Advanced settings**.
  - **Use a tunnel**: Works even where port forwarding does not. Only administrators can add a tunnel.

### Arranging the Overview

The cards of a server's overview are split between "Always shown" and "Show more" (folded), in any order you like. Open the "…" menu beside the start/stop button and choose **Arrange** to edit them on the page itself.

- **Moving**: The buttons on each card change its order and place. On a computer you can drag the cards as well.
- **Width**: On computers and tablets, each card can take the full or half width.
- **Suggested layouts**: Start from "Basic", "Monitoring", "Playing with friends", "Minimal", or "Show everything" and adjust it. "Basic" is the original layout.
- **My layouts**: **Keep this layout** gives the current arrangement a name. You can keep up to 5 and bring one back by selecting its name.

Your normal page does not change until you press **Save**.

The layout is saved with your account and applies to the overview of every server. Other people's pages do not change. Notices about crashes and unfinished setup always come first.

**Report** in the same "…" menu sums up the last day or week on one page, to view or to save as a PDF.

### Server Types & Setup

From **Home** (`/dashboard`) and **Servers** (`/servers`), operators with appropriate RBAC permissions can create, start, stop, force-stop, restart, clone, tag, and remove server instances.

When you delete a server together with its files, the server disappears at once and the files are deleted in the background. A server with many files can take several minutes; a notification tells you when it is done, or where files are left.

| Category | Type Identifier | Notes |
|---|---|---|
| **Official** | `vanilla`, `bedrock` | Mojang Java Edition & Bedrock Dedicated Server (Bedrock unsupported on Android Termux) |
| **Mod** | `forge`, `neoforge`, `fabric` | Installer automation + Modrinth/CurseForge mod & datapack workflows |
| **Plugin** | `paper`, `purpur`, `folia` | High-performance Bukkit/Paper/Folia runtimes (`plugins/` routing + Hangar/SpigotMC catalogs) |
| **Proxy** | `velocity`, `bungeecord`, `waterdogpe`, `viaproxy` | Network routing proxies (world reset & world operations disabled since proxies host no worlds) |
| **Crossplay** | `geyser_standalone`, `bedrock_connect`, `mc_xbox_broadcast` | Standalone Geyser bridge & Bedrock/Xbox LAN/console broadcast helpers |
| **Hybrid** | `youer` | Hybrid Forge + Paper runtime supporting dual mod/plugin ecosystems |

- **Minecraft EULA**: Before starting Java Edition servers requiring Mojang EULA acceptance, SectorTail prompts and manages `eula.txt` explicitly upon user confirmation.
- **Resilient Download Setup, Cancellation & Retry**: All 16 server types download with HTTP/2 + IPv4/HTTP/1.1 fallback transport profiles and configurable connect/stall/total timeouts (`SERVER_DOWNLOAD_*`). Active downloads can be cancelled immediately without leaving the server card or Notification Center; incomplete `.part` / temporary ZIP files are cleaned up while keeping the server record intact so you can trigger a one-click **Retry Download** directly from an incomplete stopped server card (`ServerCard`), click **Retry** on the failed notification card, or re-download from server settings. Retrying clears stale `.part` files and supersedes earlier failed setup notices, and any `server`, `backup`, or `restore` jobs left running across an unexpected application restart are reconciled to `failed` on startup. Home **Needs attention** hides failed notifications once acknowledged (via **Acknowledge** or marking read) or superseded, and administrators (or owners of personal notifications) can delete individual finished notifications or bulk **Clear finished** entries from the Notification Center and `/notifications`.
- **Java Runtimes (`/admin/java` & Server Settings)**: Inspect detected system JDKs, determine the required Java major version per Minecraft release, and install isolated Eclipse Adoptium runtimes into `JAVA_DIR` (`java_runtimes/`, unavailable on Termux where system `pkg` OpenJDK is used).

---

## 2. Live Console, Commands & Realtime Event Updates

Use **Live** (`/servers/[id]/console`) to watch the server output and send commands, and **Past logs** (`/servers/[id]/logs`) to look through older logs and crash reports. Common commands are available as buttons:

- **Single-Use Ticket WebSocket Streaming**: The browser obtains a short-lived ticket via `POST /api/console/{server_id}/ws-ticket` and establishes `WS /api/console/{server_id}/ws?ticket=...` over the same origin by default (`NEXT_PUBLIC_WS_URL` or `NEXT_PUBLIC_API_URL` may target direct port `11443`).
- **Shared Realtime Event Bus (`/api/events/ws`)**: Authenticated Home, notification bell, background task progress, alert incident, and server/host metrics views subscribe over one shared WebSocket connection (`POST /api/events/ws-ticket` -> `WS /api/events/ws?ticket=...`) for instant state updates without opening extra per-panel sockets.
- **Automatic HTTP Polling Fallback**: If WebSocket upgrading (`Upgrade` headers) or configured WS connectivity fails in your network path, both the live console and the shared event bus transparently degrade to HTTP polling so operation remains uninterrupted.
- **Stopped-Server Inspection**: Stopped Java servers display trailing lines from `latest.log`; Bedrock servers report live stream status explicitly when file logging is unavailable.
- **Crash Details**: After a crash, the server page shows the probable cause, suspected mods or plugins, and what to do next. The log viewer also analyzes the selected crash report. Servers that keep crashing are no longer started automatically (see [Automation & Monitoring](automation-and-monitoring.md)).
- **Dedicated Instance Logs**: Server stdout/stderr are stored cleanly under `logs/instances/<server_id>.log` without polluting system API logs.

---

## 3. Server Settings, Network Exposure, Worlds & File Manager

Server settings are divided into six tabs: Basics, Startup and memory, Game, World, Discord and access, and Manage. If you don't know where something is, type its name or its `server.properties` key into the search box at the top. Finer options are under **Advanced settings**. Changes apply when you press **Save settings**. Items under "Takes effect right away", such as the icon, tags, and world actions, take effect as soon as you use them.

Inside `/servers/[id]/settings`, `/admin/network`, and `/servers/[id]/files`:

- **`server.properties` & Startup Parameters**: Edit server ports, difficulty, MOTD (with Minecraft color preview and examples that ask before replacing your text), custom `server.properties` key chips, memory limits (`-Xms`/`-Xmx`), runtime GC presets (including `proxy_lightweight`), validated custom JVM flags, retention day quick pills, and crash auto-restart rules.
- **Discord Customization, Templates, Connections & Operator Tips (`/servers/[id]/settings` -> Discord and access, Create Server modal, `/admin/automation`, `/alerts`, `/admin/java`, `/admin/security`, `/admin/network`, Backups)**: Link per-server Discord Bots either to a saved **Discord connection** (with `default_channel_id` fallback, "In use" badges, delete protection, and empty-state shortcuts to connection management; only bots shared by all servers during server creation) or legacy direct token input. Configure bidirectional Discord chat relay (`plain` / `embed` / `webhook_persona` modes with 2D/3D avatars and Discord→MC formatting/colors/Bedrock `tellraw|say`) and per-event notification templates using per-field **`+ Var`** pickers (floating popover on desktop, bottom sheet on mobile, with keyword search, bilingual descriptions/samples, automatic URL-field filtering, and `embed_fields` / Discord→MC coverage), built-in/custom template library (with overwrite confirmation), and responsive live single-pass preview (2-column sticky preview on desktop, `Edit / Preview` tabs on mobile, and a fullscreen preview modal in Automation). Automation task editing also provides full-width collapsible task cards with 1-line summaries, **Expand all / Collapse all**, 2-column compact forms, and task pipeline chips on profile cards. Across Automation, Alerts, Security (WebAuthn / SSO), Network (Tunnels / UPnP), Backups (WebDAV / S3 / FTP-SFTP / paths / hooks), Admin Logs, and Java LTS reference (`/admin/java`), inline tooltips and one-click starter presets assist daily configuration.
- **Network Exposure & Tunneling (`/servers/[id]/settings` & `/admin/network`)**: Enable per-server automated **UPnP / NAT-PMP / PCP** port mapping with periodic lease renewal and gateway/CGNAT diagnostics, or configure managed **external tunnels** (`playit.gg`, Cloudflare `cloudflared` Quick/Token, and FRP `frpc`) using official GitHub release binaries downloaded with mandatory SHA-256 verification into `data/tunnels/bin/` (protected by `X-Reauth-Token`).
- **File Manager**: Use "…" on a row, or right-click it. Browse, preview, edit UTF-8 text files, move/rename/copy/delete entries, compress `.zip` / `.tar.gz` archives or extract `.zip` / `.tar.gz` / `.tgz` / `.7z` / `.rar` archives (with ZipSlip, symlink, and decompression-size guards), download single files via short-lived one-time tickets (`POST /api/files/{server_id}/download-ticket`), or run `POST /api/files/{server_id}/batch-download` direct streaming. All operations remain strictly confined within the instance directory (`resolve_within`).
- **Sending Files and Folders**: Press "Upload" or "Upload a folder", or drag them onto the list. Hundreds of thousands of files or hundreds of GB are fine.
  - **Files with the same name**: Before sending, SectorTail asks once whether to replace them, keep the present files, or keep both.
  - **Placing**: Files appear at the destination together, once all have arrived. If you stop or something fails, the destination stays as it was.
  - **Running servers**: You can send files while a server runs. Only when world files would be replaced does SectorTail ask whether to stop the server first.
  - **Interruptions**: Sending continues by itself once the connection is back. After closing the tab, choose the same files again to send only the rest. Partly sent data is kept for `IMPORT_COMPLETED_RETENTION_DAYS=7` days.
  - Sending continues while you use other screens, with a small progress display, and alongside a server import.
- **Cross-Server File Transfer**: Transfer worlds, configs, or jars cleanly between SectorTail servers under `/files` (`/api/transfer/...`).
- **World / Dimension Management**: Perform safe dimension resets (Overworld / Nether / End depending on edition) or import/export world ZIP packages while the server is stopped. A reset regenerates only the terrain with the same seed, and can be undone from the backup made beforehand.
- **Automated World Resets**: Reset a world monthly, weekly, or on any other schedule, either at the scheduled time or right before the next start. Set it up on the world management screen, where you can also check and cancel reservations. See the [Automation Guide](automation-and-monitoring.md#automated-world-resets-world_reset).

---

## 4. Players, 3D Item Previews, Mods / Plugins & Datapacks

- **In-Place Server Version & Core Upgrades (`/servers/[id]/settings`)**: Upgrade server cores safely while stopped. For Bedrock Dedicated Server, choose **Stable** or **Preview** (fetched from Mojang's official links API) or specify a verified **Manual URL**; existing `server.properties`, `allowlist.json`, and `permissions.json` files are preserved and the previous executable is backed up to `.bak` for rollback on failure. The button stays disabled until the download source is confirmed. When the server is already on the selected/latest version, an up-to-date banner is shown and the button changes to **Reinstall**, which replaces only the server file and keeps your settings.
- **Player Management (`/servers/[id]/players`)**: People who are playing come first, and the actions for each person are under "…". Inspect active players, issue kicks, manage whitelist/allowlist, operators (`ops`), and bans/unbans. Auto-refresh reads the shared zero-spam protocol Ping/log snapshot; clicking the manual **Refresh** button forces a live `list` synchronization on supported game servers. Offline changes serialize atomically into server JSON configuration files.
- **3D Item & Inventory Rendering**: Supported player/inventory views query localized assets (`/api/assets`, `/api/servers/{id}/players/...`) to render Minecraft blocks and items visually.
- **Mods, Plugins & Modpacks (`/servers/[id]/mods`)**: Choose an item under **Find and add** and press **Install the recommended version** to get the release that fits the server. Turning items on or off, their settings files, and deletion are under "…" on each row. Search **Modrinth**, **CurseForge** (when an API key is saved), **Hangar** (PaperMC / Velocity / Waterfall plugins), and **SpigotMC** (Spiget resources), install compatible builds into `mods/` or `plugins/` automatically by server category, install supported modpacks with SSRF allowlist, download size caps, ZipSlip/symlink, and launch-script guards, and track/apply available updates (using SHA-1 hash matching on Modrinth update queries).
- **Dedicated Datapacks Management (`/servers/[id]/mods` -> Datapacks Tab)**: Manage world datapacks cleanly in `<world_dir>/datapacks/`: inspect `pack.mcmeta` pack format/descriptions, upload `.zip` datapacks, search and install datapacks directly from Modrinth, toggle `.disabled` state safely, delete datapacks, and optionally trigger live `/reload` on running servers via confirmation modal.

---

## 5. Personal Security, Passkeys, SSO, UI Themes & PWA / i18n

- **Shared Settings (`/admin/settings`)**: Most settings that start from `.env` can be changed here without a restart, such as the number of backups, how long records are kept, SFTP, the CurseForge key, and import limits. Type a word or a name from `.env` into the search box to jump to a setting, including those on the sign-in security and log pages. A changed setting is marked "Changed" and can return to its initial value. The "Advanced" tab lists what only `.env` can change, and why. See [Configuration](configuration.md).
- **Your Sign-in Security (`/security`) & Sign-in Security for Everyone (`/admin/security`)**: Change passwords, configure **Passkeys / WebAuthn** credentials for passwordless sign-in, MFA step-up, and high-risk re-authentication, link/unlink external **OIDC / OAuth2 SSO** accounts (`Admin` configures providers with OIDC Discovery + PKCE S256 on `/admin/security`, cleanly isolated from backup OAuth secrets), configure TOTP Authenticator MFA (`otpauth://`), regenerate or verify recovery codes, and inspect/revoke active browser sessions.
- **Themes & Accessibility**: Toggle Light ("Daydream") and Dark ("Twilight") modes cleanly from the header; respects `prefers-reduced-motion`.
- **PWA Installation**: Install SectorTail as a Progressive Web App (`@serwist/next` with `~offline` fallback route) from Chromium/Edge/Safari over `localhost` or HTTPS.
- **Multilingual Support (`en_US` & `ja_JP`)**: Switch UI language in user/global settings. Administrators or translators adding custom language JSONs under `data/lang/*.json` retain them cleanly across software updates.

---

<a id="known-limitations--roadmap"></a>
## 6. Known Limitations & Roadmap

The following platform and operational boundaries apply in **SectorTail v0.0.16**:

- **Passkeys / WebAuthn Context**: WebAuthn browser APIs require HTTPS (or `localhost` / `127.0.0.1`); configure `WEBAUTHN_RP_ID` and `WEBAUTHN_ORIGINS` (or `/admin/security`) to match your public HTTPS domain when terminating TLS behind a reverse proxy.
- **UPnP / NAT-PMP / PCP Availability**: Router auto-port-mapping requires a UPnP IGD or NAT-PMP/PCP-enabled LAN gateway without CGNAT or double-NAT (and inside Docker requires `--network host` for SSDP multicast discovery). When unavailable, use built-in **Tunneling** (`playit.gg`, `cloudflared`, `frpc`) on `/admin/network`.
- **CurseForge Catalog Key**: Browsing and installing from CurseForge requires an API key, saved under Shared settings > Outside services or as `CURSEFORGE_API_KEY` in `.env`; Modrinth, Hangar, and SpigotMC work out of the box without API keys.
- **Android Termux (`Experimental`) Constraints**: Mojang Bedrock Dedicated Server and Eclipse Adoptium automatic downloads are unsupported on Termux (`pkg` OpenJDK manages Java), and per-PID CPU stats may be restricted by Android SELinux.
- **Importing Large Folders**: From the browser, the time depends on your connection, and the tab has to stay open until everything has been sent. On a page opened over HTTP, "Choose folder" shows nothing until the browser has counted every file. Drag the folder instead, or use [another way](import-and-backup.md).
