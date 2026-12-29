# Changelog (`CHANGELOG.md`)

> **Language / 言語**: **English** | [日本語 (CHANGELOG.ja.md)](CHANGELOG.ja.md)

All notable changes to **SectorTail** are documented in this file.  
Format loosely follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and semantic versioning tracked in [data/app-info.json](data/app-info.json); see [Release Guide](docs/en/release-guide.md) for the release and release-notes publishing workflow.

---

## [Unreleased]

Future enhancements and community requests are tracked on [GitHub Issues](https://github.com/sectorsky/SectorTail/issues).

---

## [0.0.16] - 2026-12-29

### Upgrade Notice
- **From `v0.0.8`–`v0.0.15`**: Update directly from `/admin/update`. Python and Node.js packages are the same as in `v0.0.14` and `v0.0.15`. When you update from `v0.0.13` or earlier, they change, so offline hosts must prepare the pip and npm caches first.
- **Existing settings**: Where your current backup settings save does not change.
- **Number of retries**: The number in the settings now also applies to sending. `0` means no retry; until now SectorTail retried even with `0`.
- **Database**: Columns and one table for backups are added automatically at the first start. Existing backups stay in the history.
- **Returning to an earlier version**: Settings with "Elsewhere only" will keep a local copy too. See [Updating & Rollback](docs/en/updating-and-rollback.md).

### Added
- **Backups kept only elsewhere**: Choose "Local only", "Local and elsewhere", or "Elsewhere only". The local file is deleted only after the copy has been checked. If nothing could be sent, the latest backup is held locally until you choose "Send again" or "Discard".
- **Writing directly (`backup_direct.py`)**: Saves straight to the destination without a temporary local file. The server can keep running or be stopped. With several destinations, the first one supplies the others.
- **Restoring with too little space**: After a confirmation, files can be restored straight from the other place.
- **Reading back after saving**: A new option reads the saved file once more to check its contents (off by default).
- **Kept connection details (`backup_connections.py`)**: After you delete settings or a destination, backups that exist only there can still be restored. The details are kept encrypted and deleted by themselves when no longer needed. You can also delete them at once.
- **Partly failed backups**: The history shows when some destinations could not be reached.
- **"Another folder" as a destination**: External disks and similar folders can be added on screen.

### Changed
- **Order of a restore (`backup_restore.py`)**: The server is stopped only after the file has been fetched and checked. If fetching fails, the server keeps running.
- **Backups stored elsewhere**: Listing a ZIP and restoring part of it read only what is needed.
- **Downloads**: The browser receives the file itself, so large ones no longer stop partway. A wrong decryption password is reported before the download starts.
- **Deleting old backups**: Happens only after the current backup has succeeded.

### Fixed
- **Restoring from Google Drive and OneDrive**: It always failed.
- **Long restores and downloads**: Requests from the screen failed after 30 seconds, and fetching over SFTP after 60.
- **Restoring after changing a destination's folder**: Backups in the previous folder were not found.
- **WebDAV, FTP, and Google Drive**: WebDAV recorded a success even when the size differed, FTP could fail to find or delete files, and Google Drive loaded whole files into memory.
- **After a crash or forced stop**: Unfinished and partly fetched files stayed behind and used up space.
- **Restoring backups beyond the limits**: A backup over the limit for compression ratio, size, or number of files stopped partway and left old and new files mixed. This is now checked first, and nothing is changed.
- **Errors after saving**: An error in the steps after a backup was saved could delete the finished backup.
- **The "…" menu**: It could close at once when opened right after typing a long text.
- **Modpacks (`modpack_worker.py`)**: When the temporary folder and the server folder were on different disks, the mods of a pack were not installed, although the installation was shown as complete. This can happen on Ubuntu, in Docker, and on Windows with servers on another drive.
- **Servers after the first not starting in a group restart (`server_lifecycle_service.py`)**: Connections of a stopped server, for example Bedrock, can stay on its port for about a minute, and this was wrongly reported as "Its port is used by another app". When only such connections are left, the start now waits until the port is free. The same applies to starting and restarting single servers, automations, and Discord. A port that another app uses is still an error, and the log now names the port and the process.
- **Bedrock servers that take connections over TCP (`server_group_runner.py`)**: Group operations failed with "Not ready in time" although the server was running.

---

## [0.0.15] - 2026-12-28

### Upgrade Notice
- **From `v0.0.8`–`v0.0.14`**: Update directly from `/admin/update`. Python and Node.js packages are the same as in `v0.0.14`. When you update from `v0.0.13` or earlier, they change, so offline hosts must prepare the pip and npm caches first. The database structure is the same as in `v0.0.12`–`v0.0.14`.
- **Days to keep records**: `METRICS_RETENTION_DAYS` in `.env` now takes effect; until now it was ignored and 30 days applied. If you wrote a smaller number there, older records of servers without a number of their own are deleted within a day of the update. To keep them, raise the number in `.env` before you update.
- **Log settings**: The log level, retention, and file size saved on the System logs page now stay in effect after a restart. Until now they silently returned to the values in `.env`. If you saved something there long ago, check it after the update.
- **Returning to `v0.0.14` or earlier**: Most settings changed in the app go back to the values in `.env`. See [Updating & Rollback](docs/en/updating-and-rollback.md).
- **Removed environment variables**: `DISCORD_BOT_TOKEN` and `DISCORD_GUILD_ID` had no effect and are gone. Discord bots are set up in the app. If they remain in `.env`, they are ignored and do not affect startup.

### Added
- **Settings from `.env` in the app (`setting_registry.py`, `runtime_settings.py`)**: 29 more settings can be changed on screen without a restart, including SFTP, the CurseForge key, how long a login lasts, backups to your own network, and the limits for imports and downloads. `.env` itself is never rewritten. A changed setting is marked, shows its original value, and can return to it.
- **Search in Shared settings**: Find a setting by its name, by everyday words, or by its name in `.env`, including settings on the sign-in security and log pages.
- **List of settings only `.env` can change**: Shows each of them with the reason it stays there.
- **Protection for sensitive settings**: Keys, SFTP, backups to your own network, login duration, and HTTPS enforcement need an administrator who confirms their identity. Keys are stored encrypted. The audit log keeps the old and new values, but never the content of a key.
- **Checks for settings (`check_config.py`)**: Every setting must be classified as changeable in the app or `.env` only, its texts and documentation must match in both languages, and code can no longer read a setting that does not exist.

### Changed
- **Shared settings**: The number of backups and the recording interval show the value from `.env` when nothing was saved in the app, instead of always 10. The third tab is now called "Advanced".
- **`PATCH /api/settings`**: A request with one invalid value no longer saves the values before it.

### Fixed
- **World import (`servers.py`)**: Importing a world ZIP from the server settings always failed, because the code read a setting that did not exist.
- **Port forwarding for the management screen (`port_mapping_manager.py`)**: It always opened port `11443`, even when `APP_PORT` was different.

---

## [0.0.14] - 2026-12-28

### Upgrade Notice
- **From `v0.0.8`–`v0.0.13`**: Update directly from `/admin/update`. Python and Node.js packages were updated, so offline hosts must prepare the pip and npm caches first. The database structure is the same as in `v0.0.12` and `v0.0.13`.
- **During an upload or import**: An update cannot start while files are being sent or processed. An import that stopped partway continues after the update when you choose the same files again.
- **Returning to `v0.0.13` or earlier**: Finish or cancel uploads and imports first. See [Updating & Rollback](docs/en/updating-and-rollback.md).
- **Former scheduler URLs**: The redirects from `/admin/scheduler` and `/servers/[id]/scheduler` (each with `/test`) are removed, earlier than the announced `v0.1.0`. Change bookmarks saved in `v0.0.9` or earlier to `/admin/automation` and `/servers/[id]/automation`.
- **Retired environment variables**: `IMPORT_MAX_SESSIONS` and `IMPORT_UPLOAD_RATE_LIMIT_BYTES` never had an effect and are gone. If they remain in `.env`, they are ignored and do not affect startup.

### Added
- **Large uploads in the file manager (`file_upload_service.py`, `file_placement.py`, `fileUploads.ts`)**: Send hundreds of thousands of files or hundreds of GB, as single files or whole folders. The screen shows the number of files, size, speed, and remaining time. Uploads can be paused, continue by themselves after an outage or a restart, continue after the tab was closed, keep running while you use other screens, and run alongside a server import.
- **One question about files with the same name**: Before sending, choose whether to replace them, keep the present files, or keep both. They used to be replaced without asking.
- **Files are placed together**: Uploaded files appear at the destination once all have arrived. If you stop or something fails, the destination stays as it was. Before worlds of a running server are replaced, SectorTail asks whether to stop it first.
- **Archive imports can be continued**: As with folders, they can be paused, continue after the tab was closed, and show their progress on other screens. Choosing a different file to continue is noticed and stopped.
- **Failed imports can be tried again (`import_execution_worker.py`)**: What was sent is kept for 7 days after a full disk or an unexpected error, so it need not be sent twice. The screen shows how much is kept and until when, and a notification tells you.

### Changed
- **Uploading a folder (`FileToolbar.tsx`)**: The button moved out of the "New" menu and is next to "Upload".
- **Notifications and audit log of uploads**: One entry for each upload.
- **Memory use of the browser (`sourceFiles.ts`)**: Files are opened right before they are sent, which saves memory with many files. Server imports benefit too.
- **Entry limit of archives (`IMPORT_MAX_ENTRIES`)**: The default rises from `200000` to `1000000`. A value in `.env` still takes precedence. The size and compression ratio limits are unchanged.
- **Dependency updates**: `axios` 1.22.0, `framer-motion` 15.0.3, `date-fns` 4.4.0, `tailwind-merge` 3.7.3, `@playwright/test` 1.65.2, `pyotp` 2.12.5, and `pytest-asyncio` 1.5 or later. The unused `cross-env` is removed.
- **Access log during uploads (`core/logging.py`)**: Parts of an upload that were received normally are no longer logged one by one. There were tens of thousands of lines, and writing them made other screens wait while the disk was busy. Failures are still logged.
- **Rate limiting on Python 3.16 (`rate_limiter.py`)**: `slowapi` is updated to `0.1.10`, and the function that Python 3.16 removes is no longer used.

### Fixed
- **Deleting a large server was reported as failed although it worked (`server_removal.py`, `serverDeletion.ts`)**: The answer came only after every file had been deleted, but the browser and the built-in proxy wait 30 seconds. The server now disappears at once, the files are deleted in the background, and a notification tells the result. Long file operations in the file manager get more time as well.
- **Restarting a server group failed for one of its servers now and then (`server_group_runner.py`, `minecraft_control.py`)**: The ports of a server that has just stopped can stay taken for a moment, and only the restart of a group did not wait for them. A busy database or a backup beginning at the same time no longer makes a server fail either. The notification now states the reason.
- **An outage closed open windows and discarded what had been typed (`StartupHealthGate.tsx`)**: The waiting screen now covers the page instead of replacing it.
- **File operations never appeared in the notifications (`files.py`)**: Creating a folder, deleting, compressing, extracting, and downloading are now reported to the person who did it.
- **Outdated wording was shown in the settings and for player actions (`data/lang/`)**: 20 texts were defined twice, and the older one was shown. `check_i18n.py` now detects this.
- **Several files or a folder could not be uploaded (`FileToolbar.tsx`, `FileList.tsx`)**: Everything after the first file failed, and so did dropping a folder onto the list.
- **Uploads longer than 30 seconds always failed (`api.ts`)**: They had the same time limit as other requests.
- **Uploads were lost when the network returned (`next.config.js`)**: After a short outage the whole page reloaded by itself, which ended running imports and discarded unsaved input.
- **Opening a folder with very many files froze the page (`FileList.tsx`, `file_service.py`)**: The list shows 500 rows at a time, and reading it no longer holds up other requests.
- **A failed upload removed the present file (`files.py`)**: It is now replaced only after everything has been received.
- **Archives could be damaged (`import_upload_service.py`)**: Sending a part again after a write had failed halfway left extra data in the archive.
- **Imports interrupted by a restart failed (`import_execution_worker.py`)**: They could not resume from a later step, and their data was deleted.
- **Imported servers registered as the newest version (`McVersionSelector.tsx`, `ImportServerFields.tsx`)**: The newest version and its Java were set even when the user had not picked a version. Only a value picked by the user is used now; otherwise the version is read from the files, and the screen says so.
- **Administrators could not use SFTP on Windows (`sftp_service.py`)**: Paths with a drive letter were converted incorrectly, so every operation was refused. Reading the target of a link is fixed too.

---

## [0.0.13] - 2026-12-26

### Upgrade Notice
- **From `v0.0.8`–`v0.0.12`**: Update directly from `/admin/update`. From `v0.0.9` or later, dependencies are unchanged, so offline hosts need no extra preparation.
- **Updating during an import**: An update cannot start while files are being sent or processed. An import that stopped partway can be continued after the update by choosing the same folder again.
- **Returning to `v0.0.12` or earlier**: Finish or cancel imports first. Earlier versions do not take over partly sent data, which stays in `servers/.import-staging`.

### Added
- **Large folder imports (`import_batch_service.py`, `import_state_store.py`, `folderUpload.ts`)**: Folders with around 100,000 files can be imported from "A folder on this device". Small files are sent together, and large files in parts.
- **Import progress (`FolderUploadStatus.tsx`, `ImportProgressPill.tsx`)**: Shows the current step, files, size, speed, and remaining time. Sending can be paused, and it continues with a small display while you use other screens.
- **Resuming**: Sending continues by itself after a lost connection or a server restart. If the tab was closed, choosing the same folder again sends only the rest.
- **Check and advice for large folders (`LargeFolderNotice.tsx`)**: Above 5 GB or 20,000 files, the size, free space, expected time, and ways that avoid the browser are shown before sending.
- **Files that could not be sent**: Unreadable files no longer stop the others. You can send them again or import without them.

### Changed
- **Place for incoming files (`import_session_service.py`)**: They are now kept inside the `servers` folder, so an import no longer ends with a second full copy in Docker. Imports started before the update can be continued.
- **Parallel requests while sending a folder (`IMPORT_FOLDER_PARALLEL`)**: The default changed from `6` to `3`, and the browser uses at most `4`, which keeps connections free for the screen.
- **Faster CI without fewer checks (`ci.yml`, `release.yml`, `find_verified_run.py`, `conftest.py`)**: Backend tests run in parallel and no longer wait for the disk on every commit of a throwaway database. Pull requests, `main`, and releases reuse a full run of exactly the same files from the last hour, while security audits always run. A release is now published only after the full CI, including Windows, has passed. `lint.yml` and `design-lint.yml` are part of `ci.yml`, and `CI gate` is the single required status check.

### Fixed
- **Folder imports that stalled or crashed the tab (`import_upload_service.py`, `import_sessions.py`)**: Every received file made SectorTail read and rewrite the list of all files, and the same list was sent to the screen again and again. The list is now kept outside the main database, and only the progress is returned.
- **False "Cannot reach SectorTail" screen (`StartupHealthGate.tsx`)**: One failed request replaced the whole screen and discarded what had been typed. The screen now appears only after the server fails to answer a health check.
- **Loss of a finished upload (`import_execution_worker.py`)**: Several JAR files or a name that was taken deleted everything that had been received. You can now choose again while the data is kept.
- **Free space check**: It now looks at the drive that stores the servers instead of the system drive.
- **Cancelling an import**: It finishes at once instead of waiting for a large number of files to be deleted.
- **Imports with names that Windows reserves (`safety.py`)**: A file such as `CON.txt` is now stored under a name that Windows accepts (`CON_.txt`). The former replacement could not be stored on Windows.
- **First button in a dialog (`Dialog.tsx`)**: The top edge of a button placed first, such as "Choose again" on the import screen, was cut off.

### Security
- **Server name validation for imports (`validate_server_name`)**: Names containing `../` could place an import outside the `servers` folder. Only accounts allowed to create servers could do this.

---

## [0.0.12] - 2026-12-25

### Added
- **Always-open advanced settings (`ui_preferences_service.py`, `useUiPreferences.ts`)**: Each account can choose to show collapsed settings from the start. The choice follows the account to every device.
- **Rounded Japanese typeface (`frontend/src/app/fonts/`)**: Japanese text uses Rounded M+ 1c, the same typeface as the official website. It is bundled, so it also works offline.
- **Settings hub (`/settings`)**: Every setting is reached from one page, grouped by purpose in its own color, explained in plain words, and searchable. Only items the user may open are shown.
- **Tabs inside a server (`ServerWorkspaceLayout.tsx`)**: The server's name, state, and start or stop button stay at the top, and tabs lead straight from one page to another. Going back to the server page first is no longer necessary. On phones, every destination is shown as a tile with an icon, and "Close menu" hides them.
- **Creating a server in three questions (`CreateServerModal.tsx`)**: Choose how to play, then the name and version, then what to leave to SectorTail. A single page with every field is available too.
- **Looked after for you (`autoBackup.ts`, `ServerCareCard.tsx`)**: Creating a server offers restarting after an error and automatic backups, both already selected. Existing servers can turn them on from the overview. API defaults are unchanged.
- **Back up after playing (`play_time.py`)**: An automation template for machines that are switched off when not in use. It uses the new condition "play time since the last success", and catches up at the next start if the power went off right after playing.
- **Invite friends (`InviteFriendsCard.tsx`)**: Copy the address that works for the friend, whether they are on the same Wi-Fi or somewhere else. For friends elsewhere, it explains port forwarding (automatic or by hand) and tunnels.
- **"While you were away" and "What to do next" on Home (`dashboard_guide_service.py`)**: Shows play time, backups, and stops caused by errors, and suggests the next step.
- **Arranging the overview (`OverviewEditor.tsx`)**: The order and width of the 13 cards of a server's overview can be changed on the page itself, just like the home screen. Start from the "…" menu beside the start/stop button. Choose from five ready-made layouts, or name and keep up to five of your own. The layout is saved with your account.
- **Getting started guide (`SetupGuide.tsx`)**: While there are no servers, it leads from the language and time zone to the first server.
- **Search in server settings (`SettingsSearch.tsx`)**: Search by name or by `server.properties` key to open the right tab and see where the setting is.
- **Install the recommended version (`ModDetailView.tsx`)**: The details of a mod or plugin offer the release that fits the server in one click. Every other version is still listed.
- **Choosing what to restore (`RestoreModal.tsx`)**: Restoring first asks whether to bring back only the world, everything, or selected files.
- **Bottom tab bar on phones (`BottomNav.tsx`)**: The main destinations are always within reach of the thumb, replacing the slide-out menu.
- **Notifications by day (`/notifications`)**: Notifications are grouped by date and can be filtered by kind and state.
- **Notification rules as sentences (`alertRules.ts`)**: While you create a rule, it reads as a sentence, such as "Notifies you when CPU usage is 90% or more for 5 min."
- **Summary in analytics (`useAnalytics.ts`)**: The chosen period starts with its conclusion in words, and the chart colors stay distinguishable with color vision deficiencies.
- **Java finder (`JavaFinderCard.tsx`)**: Choose a Minecraft version to see which Java it needs and whether it is installed.
- **Port forwarding check (`GatewayDiagnosticsCard.tsx`)**: Checks your connection and says whether a port can be opened automatically, has to be opened by hand, or needs a tunnel.
- **Finding your home IP address (`public_ip_service.py`)**: Opening the port forwarding guide finds the address to share. An outside service is asked only when the router cannot tell, and you can turn this off. Your home IP address stays covered until you press "Show".
- **Server groups (`server_group_service.py`)**: Servers that work together can be kept in one group, in the order in which they start. The server list, the sidebar, and the home page show them together.
- **Start, stop, and restart a whole group (`server_group_runner.py`)**: Servers start one at a time, each once the previous one is ready, and stop in the reverse order. When one fails, the list says why and lets you start the rest from there.
- **Automations of a server group (`automation_scope.py`)**: Starting, stopping, and restarting a whole group can follow a schedule or an event, and the number of players in the whole group can be a condition. They are kept on their own page, apart from those of single servers and of SectorTail as a whole.

### Changed
- **Readable text and buttons (`globals.css`)**: Text is larger throughout, with a minimum of 13px. Buttons use dark text; they previously showed white text on pastel blue, whichever color a screen asked for.
- **Keyboard focus (`globals.css`)**: Every control shows a clear outline when reached with the keyboard.
- **Five destinations (`navConfig.ts`)**: The menu is reduced from 20 entries to Home, Servers, Notifications, Analytics, and Settings. All URLs stay the same, and the former page names still work in the Ctrl+K search.
- **Clearer names**: Dashboard is now Home, alert rules are Notification rules, incident history is the Trouble log, and Access Control (RBAC) is Users & permissions.
- **One main button per server (`ServerPowerControls.tsx`)**: Start or stop is shown as the main action. Restart, force stop, the map, and analytics are in the "…" menu.
- **Search and bulk actions in the server list (`ServerFilterBar.tsx`, `ServerBulkBar.tsx`)**: Search, filters, and actions on several servers open from the "…" menu. If you leave search and filters open, they are open the next time as well.
- **Switching between mods and datapacks (`SegmentedTabs.tsx`)**: The switch no longer looks like the action buttons, and only the main action, finding and adding, has a strong color.
- **Main actions first, details below on every server page**: The console, players, mods and plugins, backups, automation, files, and settings show the common actions first. No option was removed.
- **Backup page (`BackupStatusCard.tsx`)**: It starts with when the last backup was made and whether automatic backups are on, and lets you back up or restore right there.
- **Automation list and editor (`describe.ts`)**: Each automation reads as a sentence: when something happens, do something. A trial run tells you first whether it would run.
- **Player page (`PlayerRow.tsx`)**: People who are playing come first, and the actions for each person are under "…".
- **File list and editor (`FileRow.tsx`, `EditorToolbar.tsx`)**: Besides right-clicking, every row has a "…" menu. The editor shows only the four most used buttons.
- **Server settings (`ServerSettingsTabs`)**: `server.properties` entries have explanations and named choices. The save button stays at the bottom of the screen only while there are unsaved changes.
- **Discord connections**: What was called a "credential set" is now called a "connection".
- **Default Home layout**: Home shows what needs attention, the servers, what happened while you were away, and what to do next. The former layout is available as "Cockpit", and layouts you have changed stay as they are.
- **Server overview**: The current state comes first in one sentence, followed by inviting friends and what is looked after automatically. Figures, graphs, and the MOTD are under "Show more".
- **Cards in the server list (`ServerCard.tsx`)**: Cards show the number of players and one main button. Everything else is in the "…" menu.
- **Importing a server (`ImportModal.tsx`)**: It asks where the files are first, and keeps settings that rarely need changing under "Advanced settings".
- **Starting during a backup (`useServerCardActions.ts`)**: Starting a stopped server while it is being backed up asks for confirmation first.
- **Page changes (`NavigationProgress.tsx`)**: A thin bar at the top shows progress instead of covering the whole screen.
- **Administration pages (`/admin/*`)**: Updates, Java, networking, users and permissions, sign-in security, the audit log, system logs, and shared settings show the conclusion and the common actions first. How updates, rollbacks, permissions, and re-authentication work is unchanged.
- **Shared automation (`/admin/automation`)**: It now says that this page is for work spanning several servers, and links to the automation of each server.
- **Users & permissions (`PermissionPicker.tsx`, `GrantForm.tsx`)**: Permissions are chosen by a readable name instead of a key, can be searched by name, and can be limited to a server.
- **Your sign-in security (`/security`)**: Two-step sign-in, passkeys, signed-in devices, and other sign-in services are explained together on one page.
- **Sign-in page (`app/page.tsx`)**: Fields and buttons are larger, and other ways to sign in are kept apart from the help for people who cannot sign in.
- **MOTD preview (`MotdPreview.tsx`)**: Its colors match the light theme. While you edit, it uses the dark background of the game.
- **About SectorTail (`AboutAppModal.tsx`)**: App information and the licenses of the software it uses are shown separately.
- **Text weight and typeface (`globals.css`, `frontend/src/app/fonts/`)**: Text uses three weights throughout, so it no longer looks heavier or different from page to page. The monospaced font in address and description fields is now limited to consoles, logs, and code.
- **Clear edges (`globals.css`)**: Tabs, switches, panels, and inputs no longer blend into the background. Surface colors and edges have fixed roles in both themes and apply to every page, and only buttons that perform an action look raised.

### Fixed
- **Typeface (`layout.tsx`)**: The app's own typeface was never applied and the device's default font was shown instead.
- **Broken link in Discord Bot settings**: The link to the settings page led to a 404 page.
- **Console of a stopped server**: Opening it no longer shows the same pop-up every time. The explanation appears only inside the console.
- **Address to share with friends**: When SectorTail was opened as `localhost`, it showed an address that other people could not use.
- **Setup guide that never opened**: After a standard installation, the guide did not appear at all.
- **Console after a quick start (`useConsoleConnection.ts`)**: The console now reconnects even when a server finishes starting between two status checks.
- **"Unlimited" backup count (`backup_runtime.py`)**: Older backups were deleted beyond 10 even when the number to keep was set to unlimited.
- **Backups failing because of a hook (`backup_runtime.py`)**: The safe flush preset ran server commands on the host computer, which made the backup fail. `say` is now sent to the server console.
- **Deleting backup settings (`backup.py`)**: Deleting settings that had been used caused an internal error (HTTP 500). Existing backups are kept.
- **Stopping the server for a restore (`RestoreModal.tsx`)**: "Stop automatically" did not stop the server, so the restore was refused. The message shown when a restore starts no longer says that it has finished.
- **"Outdated" backup warning (`dashboard_widget_builders.py`)**: Home kept calling backups outdated even after a successful one.
- **Version filter for mods and datapacks (`useModVersions.ts`)**: Searching right after opening the page ignored the server's version.
- **Changing the catalogue (`useModSearch.ts`)**: Switching catalogues with an item open tried to install it as if it came from the new catalogue.
- **Leaving the file list (`useFileManager.ts`)**: Going to another page at the moment the list finished loading cancelled the page change.
- **Wrong messages while loading**: "No permission" and "nobody is playing" no longer appear for a moment while the page is loading.
- **Memory settings (`ServerResourceLimitsCard.tsx`)**: A minimum above the maximum showed a misleading message about permissions.
- **Sideways scrolling on phones**: Long text no longer pushes the notifications and security pages wider than the screen.
- **Logo on the startup page (`SystemStatusScreen.tsx`, `startup_gate_template.py`)**: The page shown while SectorTail starts used a logo that is not the app's. Its text now follows the chosen language, including languages you have added.
- **Times and names in the audit log (`audit.py`)**: Times were off by the time zone, the person was often shown as unknown, and many actions appeared under internal names. Filtering by date now follows the displayed clock as well.
- **Severity in system logs (`logClassifier.ts`)**: Lines were colored and filtered as errors merely because a logger's name contained `error`.
- **Active hours of notification rules (`alertRules.ts`)**: The hours you entered were treated as UTC instead of your own time.
- **Times and normal ranges in analytics (`ComparePanel.tsx`, `MetricChart.tsx`)**: Busy hours and events were shown in UTC, the usual range was drawn incorrectly, and the number of missing samples was wrong.
- **Server names in notifications**: Notifications showed the internal name instead of the display name.
- **Language of dates (`datetimeTz.ts`)**: Some dates appeared in a language other than the chosen one, and the browser was always told that the page was in Japanese.
- **Text of rule notifications (`alert_notify.py`)**: The time of the event was written in UTC. Warnings sent to the game now say what reached which value.
- **Pages without permission (`PermissionGate.tsx`)**: Opening users, roles, or delegation without permission showed "nothing here yet" instead of explaining why.
- **Errors about permissions**: Some errors for roles, groups, and delegation were shown as untranslated internal text.
- **Adding a tunnel (`TunnelFormModal.tsx`)**: The port shown first did not belong to the selected server.
- **Message after changing a password (`PasswordChangeForm.tsx`)**: It asked you to sign in again even when that was not necessary.
- **Players right after a start (`servers.py`)**: Until the first measurement was in, asking the server how many people are playing always failed.

### Upgrade Notice
- **Upgrading from `v0.0.8`–`v0.0.11` to `v0.0.12`**: Update directly from the Web UI **`/admin/update`** (Online or Manual ZIP). From `v0.0.9`–`v0.0.11`, Python and Node.js dependencies are unchanged, so offline hosts need no extra preparation. From `v0.0.8`, `npm ci --include=dev` runs automatically, so offline hosts should prepare their npm cache first.
- **Names and places of pages**: The menu and pages are arranged differently, but no feature or URL was removed. The former page names still work in the Ctrl+K search. The [User Guide](docs/en/user-guide.md) lists the former and current names.
- **Requests to an outside service**: When you open "Set it up myself" in the port forwarding guide and the router cannot tell your home IP address, SectorTail asks `api.ipify.org` or `checkip.amazonaws.com`. To avoid this, turn it off under **Settings → Network & Tunnels → Advanced settings**.
- **Upgrading from `v0.0.10` or earlier**: Review your local backup destinations and delegation rules. See the Upgrade Notice of `[0.0.11]`.
- **Returning to `v0.0.11` or earlier**: Choose code + DB. After a code-only rollback, automations of a server group are read as global ones and their actions fail, and automations that use the condition "play time since the last success" (such as automatic backups set up with "No, only while we play") do not run. If you have to roll back the code only, first turn off the former and switch the latter to a fixed time.
- **Upgrading from `v0.0.1`–`v0.0.7` to `v0.0.12`**: To avoid the former `apply_clean_sync()` exclusion defect in `v0.0.7` and earlier, perform a one-time update through the CLI, installer, or Docker (`sudo bash install-ubuntu-service.sh`, `git pull --ff-only && bash setup-ubuntu.sh`, `setup-windows.ps1`, `setup-termux.sh`, or `docker compose up -d --build`).

---

## [0.0.11] - 2026-12-24

### Added
- **Crash Analysis (`crash_analysis_service.py`, `ServerCrashCard.tsx`, `LogCrashAnalysisPanel.tsx`)**: After a crash, SectorTail shows the probable cause from the crash report and logs (Java mismatch, out of memory, missing mods, and so on) with up to three suspected mods or plugins. Results appear on the server page, the log viewer, notifications, and Discord.
- **Automatic Starts Blocked for Servers That Keep Crashing (`crash_guard_service.py`)**: Automatic starts and restarts stop when crashes within 30 minutes exceed the limit, or when a restart cannot resolve the cause. Starting the server manually, or unblocking it on the server page, restores them.
- **Automated World Resets (`world_reset/`, `WorldResetScheduleSection.tsx`)**: Reset a world monthly, weekly, or on any other schedule, either at the scheduled time or right before the next start. You can reset only the terrain or recreate the whole world, including worlds added by plugins. A backup is made first, and the original world is put back if anything fails.
- **World Reset Templates (`automationTemplates.ts`)**: Start from **Monthly world reset** or **Weekly world reset**.

### Fixed
- **World Resets on Minecraft 26.1 or later (`world_manager.py`)**: Resetting the Overworld of a 26.1 or later world erased nothing but reported success, and the Nether and End could not be reset. The seed is now shown as well.
- **Failed World Resets (`world_manager.py`)**: A reset reported success even when files could not be deleted. The original world is now put back on failure. Resets also no longer overlap with server starts and backups, and an unusual `level-name` line no longer makes a different world the target.
- **Restoring Backups Made Before a Reset (`world_manager.py`)**: Restoring a backup that was made before a Nether or End restore replaced the entire world.
- **Automatic Restart After a Crash (`minecraft.py`)**: Servers with "Restart automatically on crash" enabled were not restarted and stayed in "Starting", where they could not be operated. The same defect also interrupted the shutdown triggered by the physical memory limit.
- **Crashes Mistaken for a Normal Stop (`minecraft.py`)**: A server that saves a crash report and then exits with code 0 is now treated as crashed.
- **Names and Versions of NeoForge Mods (`mod_parser.py`)**: Mods that only contain `neoforge.mods.toml` now show their details in the mod list.
- **`server.properties` Setting Swallowed by the Previous Line (`server_properties.py`)**: On Java editions, a value ending in `\` no longer causes the next line to be read as part of that value.
- **Delegation Rule and Group Errors (`delegation_service.py`)**: Creating a delegation rule, changing its delegatee, and editing group members as a non-admin no longer fail with an internal error (HTTP 500).
- **Backup Overwritten by an Upload of the Same Name (`backup.py`)**: Uploading a backup whose name already exists no longer replaces the stored file silently. It now returns HTTP 409.

### Changed
- **Manual World Resets (`world_manager.py`)**: On Paper-based servers before 26.1, resetting the Nether or End now erases only the terrain and keeps the seed and settings. The whole folder used to be erased, which could change the seed.
- **Crash Notifications (`crash_guard_service.py`)**: Crashes now appear in the notification center even when automatic restart is disabled.
- **Automations While Blocked (`minecraft_control.py`)**: While starts are blocked after crashes, automations, backup tasks, and boot auto-start skip starting the server.
- **Delegation Rules Are Evaluated One by One (`delegation_service.py`)**: Permissions and servers from different rules are no longer combined; an operation must fit into a single rule. Removing a role now needs the same delegation as assigning it, and the servers on which the role takes effect are checked too.
- **Local Backup Destination Limits (`backup_scope.py`)**: Non-admins can only configure local destinations inside `BACKUP_DIR/<server ID>`. Existing settings that point at another server's backup folder are refused at run time, including those of administrators.

### Security
- **Server Killed Through Chat (`minecraft.py`)**: A player could make SectorTail mistake chat such as `Segmentation fault` for a crash and kill the server.
- **RCON Password Protection Bypass (`server_properties.py`)**: Users with `server.settings.write` could change the RCON password without re-authentication, for example by adding a trailing space to the key name. Saving now rejects key names that contain whitespace, `=`, `:`, `\`, or control characters, or that start with `#` or `!`.
- **Privilege Escalation to Administrator (`user_service.py`)**: Non-admins with `user.update` and a delegation rule could turn another user into an administrator.
- **Access to Other Servers' Backups (`backup.py`, `backup_scope.py`)**: Users with backup permissions could view, restore, overwrite, and delete backups of servers they had no access to through a local destination.
- **Launch File Protection Bypass (`path_safety.py`, `files.py`)**: Non-admins could change startup scripts and JVM argument files through spellings such as `run.sh/.`, symbolic links, or by deleting or moving the parent folder.
- **Launch Files Replaced by a Restore (`backup_restore.py`)**: When a non-admin restores an archive whose hash does not match a backup created by SectorTail, its launch files are skipped and the current ones are kept.
- **Reuse of Saved Credentials (`backup.py`)**: Changing the host, port, or type of a backup destination no longer reuses the saved password or key. It must be entered again.
- **Credential Reset of More Privileged Users (`users.py`)**: Non-admins cannot reset the password or MFA of a user who holds permissions they lack.
- **Importing a Folder of Another Server (`import_local.py`)**: `orphan` imports only accept folders directly under `SERVERS_DIR`.
- **File Download Tickets Are Rechecked (`files.py`)**: Using a ticket now verifies that its issuer is still active and may still read the files.

### Upgrade Notice
- **Upgrading from `v0.0.8`–`v0.0.10` to `v0.0.11`**: Update directly from the Web UI **`/admin/update`** (Online or Manual ZIP). From `v0.0.9` and `v0.0.10`, Python and Node.js dependencies are unchanged, so offline hosts need no extra preparation. From `v0.0.8`, `npm ci --include=dev` runs automatically, so offline hosts should prepare their npm cache first.
- **Local Backup Destinations**: Profiles that store backups in another server's backup folder fail to save to that destination after the update. Choose a different destination.
- **Delegation Rules**: Operations that were allowed only by combining several rules are now refused. Put the required permissions and servers into a single rule.
- **Blocked Automatic Starts**: Servers that keep crashing no longer start automatically. Resolve the cause, then start them manually.
- **Returning to `v0.0.10`**: Choose code + DB. Cancel any world reset reservation first, and make sure that no reset is running. After a code-only rollback, automated world resets do nothing but are still recorded as successful.
- **Upgrading from `v0.0.1`–`v0.0.7` to `v0.0.11`**: To avoid the former `apply_clean_sync()` exclusion defect in `v0.0.7` and earlier, perform a one-time update through the CLI, installer, or Docker (`sudo bash install-ubuntu-service.sh`, `git pull --ff-only && bash setup-ubuntu.sh`, `setup-windows.ps1`, `setup-termux.sh`, or `docker compose up -d --build`).

---

## [0.0.10] - 2026-12-23

### Added
- **Event-Driven Automations (`event_dispatcher.py`, `AutomationTypePicker.tsx`)**: Choose "Schedule" or "Event" when creating an automation. Several events can be registered, and each occurrence of any of them starts one run. Conditions accept AND / OR combinations of states and "event occurred / did not occur within the last N seconds".
- **State Change Trigger (`state.changed`)**: Runs once when a condition such as "CPU is at least 90%" becomes true, with an optional repeat interval while it stays true.
- **Notification Center Display Setting (`notification_center_mode`)**: Choose "Always", "Failures only", or "Never" per automation. Schedules default to "Always" and events to "Failures only". Run history, logs, Discord deliveries, approval requests, and the in-app notification action are unaffected.
- **Type Tabs and Summaries (`AutomationListView.tsx`)**: Switch the list between "All / Schedule / Event" and see the trigger, conditions, and actions on each card.
- **Discord Variable Availability (`discord_placeholder_service.py`)**: Variables such as `{player}` can be selected only if the chosen trigger provides them.
- **Stale Documentation Detection (`doc_facts.py`, `check_docs_sync.py`, `check_app_info_sync.py`, `check_design.py`)**: `check_docs_sync.py --require-full-tree` compares counts, CI and Docker runtime versions, and `pip-audit` exemptions stated in the docs with their source files. `check_app_info_sync.py` checks every documented version string and latest-release link. `check_design.py` enforces the 300-line component limit and blocks growth of the 10 existing oversized files.
- **Change-Driven Update Map (`AGENTS.{md,ja.md}`, `release-guide.md`, `CLAUDE.md`)**: Lists what must be updated together for version bumps and other recurring changes, and adds a `CLAUDE.md` entry point that imports `AGENTS.md`.

### Changed
- **Scheduler Renamed and Redesigned as "Automation"**: Pages, database tables, permission keys, and translation keys use the new name.
  - The pages are `/admin/automation` and `/servers/[id]/automation` (each with `/test`). The former `/admin/scheduler` and `/servers/[id]/scheduler` URLs (each with `/test`) redirect with HTTP 307. These redirects are planned for removal in v0.1.0.
  - The API is `/api/automations`, and the permission keys are `server.automation.{read,write,execute}` and `menu.automation.read`.
  - Logs go to `logs/tasks/automation_YYYY-MM-DD.log` under the logger name `tasks.automation`.
- **Automatic Migration of Existing Data (`automation_migration.py`)**: The first start converts schedules, run history, approvals, permissions, and delegation rules. Migrated automations are set to "Always" in the notification center. A schedule that the new format cannot express is disabled with its name and actions kept, and its former trigger is written to the log.
- **Skipped Runs and Approval Order**: Runs skipped by unmet conditions are always recorded in the history. Approval is requested only after the conditions are met.
- **Node.js 22 for New Ubuntu Installations (`setup-ubuntu.sh`, `install-ubuntu-service.sh`)**: The scripts install Node.js 22 instead of 20, whose upstream support ended on 2026-04-30. An existing Node.js `20.9+` is not replaced.

### Removed
- **`/api/scheduler`**: External callers must switch to `/api/automations`.
- **Former JSON Imports**: Schedule JSON exported from v0.0.9 or earlier (format version 1) cannot be imported.
- **Options That Never Worked**: Removed 6 events without a source (`host.net_anomaly`, `backup.verified_failed`, `backup.rotation_done`, `update.server_update_detected`, `update.download_done`, `update.incompatible`) and 3 conditions without a measurement (`host.cpu_temp`, `backup.size_changed_mb`, `world.dimension_size_growth_mb`).

### Fixed
- **Duplicate Join Notifications and Skip Notification Floods**: One event starts exactly one run. The join notification template now uses an event trigger.
- **Repeated Runs from External Events and Log Matches**: A single received event or log match no longer keeps starting runs.
- **Cancelled Runs**: Their notifications no longer stay in progress, and the history records them as aborted.
- **Condition Summaries (`data/lang/{en_US,ja_JP}.json`)**: Corrected English word order such as "CPU usage is 80 is less than" and a doubled Japanese particle.
- **Failed Updates after Using Development Mode (`frontend/scripts/run-next.js`)**: Types left by the development server no longer reference deleted pages and break production builds or in-app updates.
- **Test Database Isolation (`backend/tests/conftest.py`)**: pytest uses a temporary database and no longer touches the working `data/sector_tail.db`.
- **Termux Data Location (`start-termux.sh`)**: The backend starts from the repository root, so `data/`, `servers/`, and `backups/` match `start-termux-dev.sh` and `start-termux-prod.sh`. Installations that already have `backend/data/sector_tail.db` keep using `backend/` and show a warning.
- **Documentation Corrections**: Fixed the console WebSocket path, a nonexistent `DATA_ENCRYPTION_KEY` variable, the `SECRET_KEY` placeholder, `pip-audit` commands, outdated counts and runtime versions, index links, and inconsistent or broken references in past release records.

### Upgrade Notice
- **Upgrading from `v0.0.8` or `v0.0.9` to `v0.0.10`**: Direct Web UI **`/admin/update`** (Online or Manual ZIP) is supported. From `v0.0.9`, Python and Node.js dependencies are unchanged, so offline hosts need no extra preparation. From `v0.0.8`, `npm ci --include=dev` runs automatically; offline hosts should prepare their npm cache first.
- **Automatic Conversion on First Start**: Scheduler settings, run history, approvals, and permissions are converted into automations. Review them on `/admin/automation` after updating.
- **Returning to `v0.0.9` or Earlier**: Restore code + DB. After a code-only rollback, schedules appear empty and non-administrators need their permissions assigned again.
- **Notification Center Setting and Backups**: A backup run by an automation set to "Failures only" or "Never" cannot be cancelled from the notification center.
- **Upgrading from `v0.0.1`–`v0.0.7` to `v0.0.10`**: Perform a one-time CLI/installer/Docker upgrade (`sudo bash install-ubuntu-service.sh`, `git pull --ff-only && bash setup-ubuntu.sh`, `setup-windows.ps1`, `setup-termux.sh`, or `docker compose up -d --build`) to bypass the pre-`v0.0.8` `apply_clean_sync()` source-exclusion defect.

---

## [0.0.9] - 2026-12-22

### Added
- **Per-Server Discord Bot Credential Set Linking (`models.py`, `database.py`, `schemas.py`, `discord_credentials.py`, `discord_service.py`, `routers/discord_credentials.py`, `routers/discord_bot.py`, `routers/servers.py`, `DiscordBotTokenSourceField`, `useBotCredentialOptions`)**: Added nullable indexed `minecraft_servers.discord_bot_credential_id` reference linking (plus `credential` vs. `direct` mode toggle) across both per-server settings and the create-server modal (global Bot sets only on creation), with `default_channel_id` fallback, HTTP `409 Conflict` delete protection (`in_use_by_servers`) and "In use" badges, immediate Bot disconnect on credential disable, active-only Bot restart on token rotation, clearing of legacy `discord_bot_token` when switching to a managed set, clone clearing, empty-state panel shortcut, and full backward compatibility for existing direct tokens.

### Fixed
- **Bedrock, Java & Proxy Dynamic Placeholder Propagation and Full 42+6 Placeholder Audit (`state_tracker.py`, `log_event_bridge.py`, `bedrock_players.py`, `metrics_service.py`, `server_properties.py`, `backup_runtime.py`, `minecraft.py`, `condition_eval.py`, `legacy_resource_monitor.py`, `scheduler_service.py`, `task_executor.py`, `task_handlers.py`, `task_handler_discord.py`, `discord_avatar_service.py`, `discord_placeholder_service.py`, `discord_delivery_service.py`, `discord_service.py`, `alert_service.py`, `alert_notify.py`, `dry_run_simulator.py`)**: Propagated per-event `trigger_meta` end-to-end across condition evaluation, scheduler execution (FIFO-serializing rapid consecutive player joins via pre-acquired lock when `queue_if_running=True`, draining up to 16 events per tick, preserving metadata across confirmation pauses, and restricting manual backfill to player-conditioned `run_mode="manual"`), and Discord rendering; fixed `profile.schedule_type`, `tracker.get_recent_events`, circular imports in `discord_placeholder_service.py`, legacy token clearing in `routers/servers.py`, and `player.ban`/`player.whitelist_reject` regexes; hardened Bedrock Dedicated Server (`NO LOG FILE! - `, ms delimiters, `pfid`, `Version:`), 9 Java editions (`UUID of player` cache, Floodgate UUID→XUID, Geyser `.`/spaced names, Folia headers while keeping anti-spoofing), and 4 proxy parsers (Velocity, BungeeCord, Geyser Standalone, WaterdogPE); added volatile shared player identity cache and multi-tier pure-BDS XUID/avatar lookups (GeyserMC → `mcprofile.io`/allowlisted Gamerpic → HTTP-200 `image/*`-verified `mc-api.io` → `MHF_Steve`); fixed `_LATEST_METRICS` keys, 0-online stale `player_list` leakage, `read_server_max_players_for_type`, backup filename/size & crash `detail` propagation, `alert_service` display name, `alert_notify` number formatting & test `server_name`, `resolve_tz` compatibility, `<60s` uptime formatting, Discord→MC `clean_content`/custom emoji normalization, empty markdown-wrapped Embed field pruning, and frontend `bedrock_version` live-preview forwarding.
- **Frontend Test & Security Audit Hardening (`frontend/package.json`, `frontend/package-lock.json`, `frontend/vitest.config.ts`, `frontend/vitest.setup.ts`, `data/license/node-licenses.json`, `.github/workflows/ci.yml`)**: Replaced `jsdom` (which pulled high-severity `parse5` `GHSA-wp8c-jm64-5g84`) with `happy-dom@^21.0.4` (MIT, Node `>=20.0.0`, net `-30` npm packages, `557` recorded Node licenses), added `minimatch@^11.0.0` override (`11.0.21`) clearing low-severity `GHSA-3924-r96c-gp9w`, and added a documented temporary `pip-audit` ignore for unpatched upstream `Pillow 13.0.0` `CVE-2026-137940` (`fix_versions: []`, unused `PIL.ImageMath` code path).

### Upgrade Notice
- **Upgrading from `v0.0.8` to `v0.0.9`**: Direct Web UI **`/admin/update`** (Online or Manual ZIP) is supported; online hosts automatically run `npm ci --include=dev` to sync the updated `devDependencies` (`happy-dom` / `minimatch`) and apply the idempotent `minecraft_servers.discord_bot_credential_id` schema migration on startup while keeping existing encrypted `discord_bot_token` entries working in `direct` mode. Air-gapped offline hosts should pre-populate their npm cache before updating because `devDependencies` changed.
- **Upgrading from `v0.0.1`–`v0.0.7` to `v0.0.9`**: Perform a one-time CLI/installer/Docker upgrade (`sudo bash install-ubuntu-service.sh`, `git pull --ff-only && bash setup-ubuntu.sh`, `setup-windows.ps1`, `setup-termux.sh`, or `docker compose up -d --build`) to bypass the pre-`v0.0.8` `apply_clean_sync()` source-exclusion defect.

---

## [0.0.8] - 2026-12-22

### Fixed
- **Production `/servers` & `/admin/logs` 404 After Web UI Update (`update_archive.py`, `update_service.py`, `rollback_update.py`, `check_spdx.py`, `.dockerignore`)**: Removed runtime directory names (`servers`, `backups`, `java_runtimes`, `logs`, `env`) from the depth-agnostic `EXCLUDED_DIR_NAMES` set in `update_archive.py` and scoped them strictly to repository root (`PROTECTED_REL_PREFIXES`) and `backend/` top level (`EXCLUDED_BACKEND_TOP_DIRS`), restoring all 18 previously pruned frontend files (`frontend/src/app/servers/**` 12 pages, `frontend/src/app/admin/logs/page.tsx`, and `frontend/src/components/logs/*.tsx` 5 components) in release ZIPs, clean syncs, and rollback snapshots. Added fail-closed `REQUIRED_FRONTEND_ROUTE_FILES` / `REQUIRED_BUILT_APP_ROUTES` validation in archive packaging/inspection and before/after `npm run build` (triggering automatic rollback if missing), aligned `check_spdx.py` and `.dockerignore` with root-anchored exclusions, extended `.github/workflows/release.yml` to verify all repository routes via an extracted-archive `next build`, and added Playwright production route navigation and reload smoke checks.
- **Command Palette Per-Server Subroute 404 Fix (`sidebarNavConfig.ts`, `CommandPaletteModal.tsx`, `CommandPaletteRoutes.test.tsx`)**: Fixed `SERVER_SUBROUTES` in `sidebarNavConfig.ts` where the Backups entry jumped to non-existent `/servers/[id]/backups` (now `/servers/[id]/backup`) and the Metrics entry jumped to non-existent `/servers/[id]/metrics` (now `/analytics?server=<id>` with `menu.metrics.read` permission gating via `resolveServerSubrouteHref`), and added unit tests verifying every `NAV_ITEMS`, `ADMIN_NAV_GROUPS`, and `SERVER_SUBROUTES` target resolves to a real App Router `page.tsx`.

### Upgrade Notice
- **Upgrading from `v0.0.1`–`v0.0.7` to `v0.0.8`**: Because `v0.0.7` and earlier running backends execute the old `apply_clean_sync()` exclusion filter (which strips `frontend/src/app/servers/**`, `frontend/src/app/admin/logs/**`, and `frontend/src/components/logs/**`), upgrading to `v0.0.8` requires a one-time CLI/installer/Docker update (`sudo bash install-ubuntu-service.sh`, `git pull --ff-only && bash setup-ubuntu.sh`, `setup-windows.ps1`, `setup-termux.sh`, or `docker compose up -d --build`). Once on `v0.0.8`, Web UI `/admin/update` and snapshot rollbacks preserve all 39 routes safely.

---

## [0.0.7] - 2026-12-21

### Added
- **Centralized 16-Type Server Capabilities, Protocol Ping & Monitoring Settings (`server_capabilities.py`, `server_protocol_ping.py`, `metrics_service.py`, `routers/settings.py`, `AdminGeneralSettingsTab`)**: Added a unified capability registry covering all 16 server types, pure-stdlib Java SLP (TCP) and Bedrock RakNet Unconnected Ping (UDP) probes, admin settings `metrics_player_probe_mode` (`auto` | `log_only` | `console_list`) and `metrics_console_probe_interval_seconds` (default `60`), Bedrock Stable/Preview release channel switching via Mojang's official download links API (`Bedrock-OSS` fallback), and `GET /api/players/{server_id}/online?refresh=true` for explicit live synchronization.
- **Discord Credential Set Test Send & Run-Now Condition Bypass (`discord_credentials.py`, `scheduler.py`, `DiscordCredentialsPanel`, `SchedulerRunNowModal`, `SchedulerExecutionHistoryDrawer`)**: Added `POST /api/discord/credentials/{credential_id}/test` and `POST /api/servers/{server_id}/discord/credentials/{credential_id}/test` with `DISCORD_CREDENTIAL_TEST` audit logging and UI test-send controls (supporting Bot target channel prompts and SSRF-checked Webhook tests), added `bypass_conditions` to `POST /api/scheduler/profiles/{profile_id}/run-now` (checked by default in `SchedulerRunNowModal` for conditional profiles while preserving confirmation and exclusive-lock guards), persisted `skipped` entries with diagnostic reasons, and added expandable per-task result/HTTP error diagnostics in the execution history drawer.
- **Unified Discord Dynamic Placeholders, 2D/3D Avatars, Local Icon Attachments & Template Library (`discord_placeholder_service.py`, `discord_avatar_service.py`, `discord_delivery_service.py`, `discord_template_catalog.py`, `discord_templates.py`, `DiscordPlaceholderPicker`, `DiscordTemplateBar`, `DiscordMessagePreview`)**: Added a single-pass 42-placeholder engine shared across server events, bidirectional chat relay, scheduler `discord_send`, and alert notifications with safe-by-default `allowed_mentions` (`{"parse": []}`), 2D/3D player avatars (`mc-heads.net` with Mojang/GeyserMC Bedrock lookups and bounded TTL caches), local `server-icon.png` multipart `attachment://server-icon.png` delivery, 17 built-in presets, and DB-backed global/server custom templates (`DiscordMessageTemplate` / `discord_message_templates`, `/api/discord/placeholders`, `/api/discord/templates`, `/api/servers/{server_id}/discord/templates`) with clickable picker chips, overwrite-safe template application, and live message/Embed previews.
- **Per-Server Bidirectional Chat Relay, Event Overrides & Alert Discord Embeds (`discord_service.py`, `alert_notify.py`, `alert_service.py`, `ServerDiscordChatRelayCard`, `ServerDiscordEventNotificationsCard`, `AlertDiscordChannelSection`)**: Added `minecraft_servers.discord_config_json` supporting `plain` / `embed` / `webhook_persona` MC→Discord relay modes (`2d`/`3d` avatars), customizable Discord→MC formatting/colors/Bedrock `tellraw|say`, and per-event (`start`, `stop`, `crash`, `restart`, `force_kill`, `backup`) enablement, mention policy, and custom templates; also added `alert_discord_template_json` and severity-colored Discord Embed delivery with `POST /api/alerts/channels/test` support for `"discord"`.
- **Cross-App Operator Tooltips, Guidance Cards & Starter Presets (Scheduler, Alerts, Security, Network, Backups, Server & Admin Settings)**: Added `NonDiscordTaskPresetsBar`, condition quick presets, `discord_daily_report` and `player_join_discord_welcome` starter templates, 7 alert rule presets with metric/advanced tooltips and SMTP presets, WebAuthn and SSO (Authentik / Keycloak / Entra ID) tooltips and quick presets, Tunnel provider guidance and UPnP diagnostics tooltips, Backup modular editors with WebDAV/S3/FTP-SFTP/path/Pre-Post command presets, `proxy_lightweight` runtime preset, MOTD starter templates with overwrite confirmation, `server.properties` custom key chips, retention day quick pills, JMX snippet copy helper, OAuth console guidance, `DEBUG` log warning tooltip, and `JavaVersionQuickRefCard`.

### Changed
- **Discord Per-Field Variable Picker, Responsive Live Preview & Scheduler Task Layout (`DiscordPlaceholderInsertButton`, `DiscordPlaceholderPicker`, `DiscordResponsiveWorkspace`, `DiscordMessagePreview`, `DiscordMessageEditorFields`, `SchedulerProfileModal`, `SchedulerTaskList`, `TaskItemEditor`, `TaskDynamicForm`, `TaskFieldRow`, `TaskStructuredInputs`, `TaskCommonMetaEditor`, `SchedulerProfileCard`, `ConditionRow`)**: Replaced distant placeholder chip walls and hover-only `title` tooltips with per-field `+ Var` portal triggers (floating Popover on desktop, Bottom Sheet on mobile) featuring keyword search, touch-visible bilingual labels/descriptions/samples, automatic URL-field filtering, caret insertion across `embed_fields` (`name`/`value`) and Discord→MC templates (`discord_d2m_ph.*`), and 1-tap auto-close. Unified all four Discord editing surfaces on `DiscordResponsiveWorkspace` (2-column sticky preview on desktop, `Edit / Preview` tabs on mobile, fullscreen preview modal) and tightened mobile `DiscordMessagePreview` spacing/wrapping to eliminate narrow-column text squeeze. Streamlined Scheduler task editing with full-width collapsible task cards (multi-task default collapse with 1-line summaries and Expand/Collapse All), full-width `Tasks` tab, 2-column compact field grid, hidden redundant legacy `discord_send` `template` dropdown, single-border `TaskCommonMetaEditor`, responsive `ConditionRow`, and task pipeline summary chips on `SchedulerProfileCard`.

### Fixed
- **Bedrock & Cross-Core Server Upgrade Failures, Config Loss, Resolution Unification & `/mc-versions` Race (`server_download.py`, `server_upgrade.py`, `routers/servers.py`, `useCreateServerVersions.ts`, `DownloadUrlPreview.tsx`, `CreateServerVersionFields.tsx`, `ServerVersionUpgradeModal.tsx`, `ServerUpgradeNotices.tsx`, `ServerGeneralSettingsTab.tsx`, `ServerSettingsTabBar.tsx`, `next.config.js`)**: Prevented Java Edition `latest_release` values from overwriting Bedrock or other non-Vanilla upgrade selections, unified Bedrock release resolution (`resolve_bedrock_download_target` / `normalize_bedrock_version`) across creation, preview, and upgrade using Mojang's official links API with safe warning-logged fallback to the active channel's latest release on non-4-segment strings (while preserving strict manual URL SSRF validation), persisted resolved Bedrock versions to `minecraft_servers.mc_version` on creation/download as well as upgrades, added an already-up-to-date banner with **Reinstall (Repair)** mode and modal `targetCore` resync, fixed `ServerGeneralSettingsTab` / `ServerSettingsTabBar` Bedrock version display and `server.description.*` lookup, added dev-only `Cache-Control: no-store, must-revalidate` for `/_next/static/:path*` to prevent stale unhashed JS chunks, protected existing `server.properties`/`allowlist.json`/`permissions.json` with executable `.bak` rollback, fixed `geyser_standalone` `target_build` naming, extended upgrade client timeout to 10 minutes with live process/download conflict guards, propagated real HTTP failure causes, and extended `compareMcVersions` to 4 numeric segments.
- **Periodic `list` Console Spam & Auxiliary App Mis-Polling (`metrics_service.py`, `metrics_probe.py`, `minecraft.py`, `routers/servers.py`, `routers/players.py`, `dashboard_widget_builders.py`, `discord_service.py`, `runtime_resolver.py`)**: Replaced periodic `list` loops with zero-log SLP/RakNet + join/leave log hybrid monitoring backed by a shared in-memory snapshot (rate-limiting drift reconciliation to one RCON-first `list` per 5 minutes only after sustained mismatch or orphan adoption), blocked `list` on proxies and `mc_xbox_broadcast` (treating `mc_xbox_broadcast` CPU/RAM samples as `ok` without false `data_missing` warnings), throttled stdin TPS/MSPT probes to `metrics_console_probe_interval_seconds` while preferring RCON, and supported Bedrock two-line `list` parsing in `metrics_probe.py`.
- **Bedrock & Java Player Join/Leave Detection & 2000-Line Log Buffer Fix (`log_event_bridge.py`, `state_tracker.py`, `condition_eval.py`, `legacy_resource_monitor.py`, `metrics_probe.py`, `runtime_resolver.py`, `minecraft.py`)**: Added anchored Bedrock Dedicated Server `Player connected:` / `Player Spawned:` (deduplicated within 120s) / `Player disconnected:` patterns (including spaced Gamertags) and strict Java server-header log parsing across Vanilla, Paper, Spigot, Purpur, Fabric, Forge, and NeoForge (stripping ANSI/`§` codes and blocking chat spoof lines), fixed the 2000-line ring-buffer freeze in both `scan_logs_and_record` (`total_lines` cursor) and `metrics_probe._capture_response`, prevented double condition evaluation on conditional manual triggers (`skip_conditions=True` fixing `edge="rising"`), enabled monotonic event-sequence consumption for rapid consecutive joins without duplicate refires, implemented `player.specific_player` evaluation, and added Bedrock `There are X/Y players online` fallback parsing.
- **Scheduler Discord Bot REST API Delivery, Channel Override & Error Visibility (`task_handler_discord.py`, `discord_credentials.py`, `task_normalize.py`, `TaskDynamicForm`, `validateProfileForm`)**: Replaced ephemeral `discord.Client().start()` Gateway connections and unintended managed-bot reuse with direct Discord REST API v10 (`POST /channels/{channel_id}/messages` via `httpx`), normalized Bot tokens (trimming whitespace/newlines and leading `Bot ` prefix), inverted channel ID precedence so task-level `channel_id` overrides credential `default_channel_id`, enforced 17–20 digit Snowflake and non-empty payload validation, classified HTTP `401` / `403` (`50001`/`50013`) / `404` / `429` / timeout responses, and replaced false green success toasts with localized failure toasts when `run-now` tasks fail.
- **Scheduler Template Alias Normalization & Task Field Metadata Parity (`task_normalize.py`, `task_definitions.py`, `taskDefinitions.ts`, `schedulerTemplates.ts`)**: Added `send_command` → `command` alias normalization across backend and frontend, updated `countdown_restart` and `periodic_save` starter templates to emit `command` directly, aligned `countdown_restart` cron to `0 5 * * *`, and wired missing `tooltip_key`/`placeholder_key` metadata across non-Discord scheduler task schemas (`backup_run_profile.profile_id`, `notify`, `webhook`, `http_request`, `command`, `script`).

### Upgrade Notice
- **Upgrading from `v0.0.6` vs. Earlier Releases (`v0.0.1`–`v0.0.5`)**:
  - Installations already running **`v0.0.6`** can upgrade directly via Web UI **`/admin/update`** (Online or Manual ZIP).
  - Installations still on **`v0.0.4`–`v0.0.5` under Ubuntu `systemd` (`/opt/sectortail`)**, **Android Termux (`start-termux-prod.sh`)**, or with global **`NODE_ENV=production`**, as well as any **`v0.0.1`–`v0.0.3`** installation, must perform a one-time CLI/installer/Docker upgrade (`sudo bash install-ubuntu-service.sh`, `git pull --ff-only && bash setup-ubuntu.sh`, `git pull --ff-only && bash setup-termux.sh`, or `git pull --ff-only && docker compose up -d --build`) to reach `v0.0.7`.

---

## [0.0.6] - 2026-12-16

### Fixed
- **Online/Offline Update `NODE_ENV=production` `devDependencies` Pruning & Rollback Hardening (`update_service.py`, `update_archive.py`, `rollback_update.py`, `sectortail.service`, OS setup/launchers)**:
  - Stripped `NODE_ENV`, `NPM_CONFIG_PRODUCTION`, and `NPM_CONFIG_OMIT` during updater/rollback/installer npm runs and enforced `npm ci --include=dev --prefer-offline --no-audit --no-fund` (`npm install --include=dev` fallback when `package-lock.json` is absent), preventing Next.js `getPostCssPlugins` (`@tailwindcss/postcss`) build failures when running under `systemd` or global `NODE_ENV=production`.
  - Replaced raw text manifest comparisons with `compute_node_manifest_deps_sha256` (ignoring app-only `"version"` bumps in `package.json` / `package-lock.json`) combined with `_find_missing_frontend_build_packages` checks (`next`, `@tailwindcss/postcss`, `tailwindcss`, `postcss`, `typescript`, `serwist`) so version-only updates safely skip npm while missing build packages trigger automatic self-repair.
  - Hardened automatic and CLI rollbacks to verify `sync-app-info.js` and `npm run build` exit codes (no longer marking failed rebuilds as successful), repair missing/changed `node_modules` with `--include=dev` before rebuilding, removed service-wide `NODE_ENV=production` from `deploy/sectortail.service` and `start-termux-prod.sh` (scoping it strictly to Next.js subprocesses via `startup_process_ops.py`), and added masked detailed failure logging plus high-signal error line extraction (`_log_command_failure` / `_format_command_failure_summary`).

### Upgrade Notice
- **Upgrading `systemd` / Termux `v0.0.4`–`v0.0.5` and Legacy `v0.0.1`–`v0.0.3` Environments**:
  - Installations running **`v0.0.4`–`v0.0.5` under Ubuntu `systemd` (`/opt/sectortail`)**, **Android Termux (`start-termux-prod.sh`)**, or with global **`NODE_ENV=production`** inherit `NODE_ENV=production` in the running pre-`v0.0.6` updater process (causing `npm install` to prune `devDependencies` during update) and must upgrade once via CLI/installer (`sudo bash install-ubuntu-service.sh`, `git pull --ff-only && bash setup-ubuntu.sh`, or `git pull --ff-only && bash setup-termux.sh`).
  - Existing **`v0.0.1`–`v0.0.3`** installations on any platform must continue performing a one-time CLI/installer/Docker upgrade to bypass the pre-`v0.0.4` modal stacking bug. Once on `v0.0.6`, Web UI `/admin/update` operates cleanly across all supported native platforms.

---

## [0.0.5] - 2026-12-15

### Added
- **Notification Cleanup & Dashboard Triage Acknowledgement (`notifications.py`, `dashboard_triage_service.py`, `TriageWidget.tsx`, `NotificationCenter.tsx`, `notifications/page.tsx`)**: Added `DELETE /api/notifications/{notification_id}` and `DELETE /api/notifications` (permitting administrators or personal-notification owners to delete finished `success`/`failed`/`cancelled` entries while protecting active `running`/`cancelling` tasks with `409` and keeping `security` notifications isolated), added optimistic delete / bulk **Clear finished** controls in Notification Center and `/notifications`, filtered read and `superseded_by_retry` failed notifications out of Dashboard Triage, and added one-click **Acknowledge** buttons on failed Triage rows.
- **Direct ServerCard Retry Download (`ServerCard.tsx`, `ServerCardModals.tsx`, `useServerCardActions.ts`)**: Surfaced a one-click **Retry Download** action on stopped incomplete server cards (`!jar_ready`), exposed immediate **Retry** actions on collapsed failed notifications with `retry_endpoint`, cleaned stale top-level `.part` files via confined `cleanup_stale_part_files`, and auto-superseded/marked read prior failed setup notifications on retry.

### Fixed
- **HTTP 500 on Server Deletion & Download Retry When Idle (`task_manager.py`, `servers.py`)**: Fixed `TaskManager.has_active_task_for_server` missing the `task_types` keyword argument (which caused `DELETE /api/servers/{server_id}` and `POST /api/servers/{server_id}/download-jar` to raise `TypeError` 500 whenever no download job was active in memory), added `TaskManager.purge_server_tasks`, hardened `delete_server` to clean all dependent tables in topological dependency order under SQLite `PRAGMA foreign_keys=ON` (recording the `server_delete` audit row without an orphaned server FK), and aligned `download-jar` RBAC with `download/cancel`.

### Documentation
- **Cross-Platform Uninstallation Guide & Cross-Links (`docs/{en,ja}/uninstalling.md`, `index.md`, `README*`)**: Added the bilingual `uninstalling.md` guide (permanent topic #20) covering data-preserving vs. complete removal steps for Ubuntu `systemd` (`/opt/sectortail`), Ubuntu manual Git/ZIP, Windows 10/11, Docker / Docker Compose, and Android Termux, and cross-linked it across `README`, `index.md`, `getting-started.md`, `deployment.md`, `operations.md`, `updating-and-rollback.md`, and `troubleshooting-and-faq.md`.

---

## [0.0.4] - 2026-12-15

### Fixed
- **Online Update / High-Privilege Action Step-Up Reauth Deadlock & Progress Resilience (`ReauthModal`, `reauth.ts`, `layout.tsx`, `useSystemUpdateExecution.ts`, `UpdateRestartOverlay.tsx`, `update_service.py`)**: Rendered `ReauthModal` via a `document.body` React Portal at `z-[10020]` with `Toaster` raised to `zIndex: 10050` (preventing `UpdateConfirmModal` at `z-[10000]` or nested confirmation modals at `z-[60]` from hiding the step-up prompt and freezing the UI at "Starting..."), added `Escape` / backdrop dismissal and `ReauthCancelledError` handling (`isReauthCancelled`) across all `withReauth` callers, deferred `setSystemRestarting(true)` until `202 Accepted`, mapped `verify_checksum` / `auto_rollback` stages cleanly (`update.progress.auto_rolling_back_notice`), transitioned fast-restarted `idle` status polls into health-check verification, and synchronized backend `_starting_job` concurrency guards and initial `running` state before `202` return.

### Upgrade Notice
- **Upgrading from `v0.0.1` / `v0.0.2` / `v0.0.3`**: Because those earlier builds contain the `ReauthModal` z-index stacking defect fixed in `v0.0.4`, in-app Web UI updates (`/admin/update` online or manual ZIP) cannot complete when running `v0.0.1`–`v0.0.3`. Please upgrade once from the host CLI or installer (`sudo bash install-ubuntu-service.sh` for Ubuntu `systemd`, `git pull --ff-only` followed by your OS setup script for native checkouts, or `git pull --ff-only && docker compose up -d --build` for Docker); from `v0.0.4` onward, Web UI `/admin/update` operates normally.

---

## [0.0.3] - 2026-12-15

### Added
- **Cross-Platform Administrator Emergency Recovery (`recover-admin.sh`, `recover-admin.bat`, `scripts/recover_admin.py`)**: Added host-authenticated administrator recovery supporting interactive `getpass` password resets (plaintext CLI password args rejected), temporary `0600` recovery password generation (`data/admin_recovery_password.txt`, expiring after `ADMIN_RECOVERY_TEMP_PASSWORD_TTL_MINUTES=30` via `users.recovery_password_expires_at`), multi-instance target isolation (`--db-path` > `--env-file` > `--app-dir`, ambiguity guard, pre-write instance fingerprint & `--dry-run` / `--list-admins`), POSIX UID/WAL `0600` protection with automatic `root` privilege drop, `--reset-mfa` / `--reset-passkeys` / `--reactivate` / `--create-admin` / `--no-password-reset`, one-shot startup trigger `<DATA_DIR>/RESET_ADMIN_REQUEST` (`ADMIN_RECOVERY_TRIGGER_ENABLED=true`, unlinked before DB writes), read-only `LoginRecoveryHelpModal` on `/`, live `UserSession` / `token_invalid_before` / Console WebSocket revocation, audit logging (`admin.emergency_recovery`, `auth.recovery_password.expired`), and [Admin Recovery Guide](docs/en/admin-recovery.md).
- **Server Download Cancellation, Retry & Startup Orphan Reconciliation**: Added `POST /api/servers/{server_id}/download/cancel` (RBAC + audit action `server_download_cancel`) alongside `backend/services/server_download_jobs.py` job registry, `TaskManager` `cancelling`/`cancelled` states, `409` duplicate-download guard, automatic active-download cancellation on server deletion, immediate cancel buttons on `ServerCard` and `NotificationCardItem` for `server` notifications, one-click `retry_endpoint` support on failed/cancelled server notifications, and `_reconcile_orphaned_job_notifications` startup repair (`server`/`backup`/`restore`).
- **Configurable Server Download Timeouts (`.env` / `config.py`)**: Added `SERVER_DOWNLOAD_CONNECT_TIMEOUT_SECONDS=30`, `SERVER_DOWNLOAD_STALL_TIMEOUT_SECONDS=60`, and `SERVER_DOWNLOAD_TOTAL_TIMEOUT_SECONDS=900` with positive-integer config validation.

### Fixed
- **Multi-Instance `.env` `APP_PORT` Resolution & Next.js `/api/*` Proxy Misrouting**: Fixed `start-{ubuntu,termux,windows}-{dev,prod}*`, `deploy/sectortail.service`, `install-ubuntu-service.sh`, `scripts/startup_supervisor.py`, `frontend/next.config.js`, and `frontend/src/lib/api.ts` so explicit `HOST`/`PORT` overrides take precedence over `.env` `APP_HOST`/`APP_PORT` (defaulting to `0.0.0.0`/`11443`) across both backend binding and `/api/*` proxy rewrites, preventing coexisting instances from colliding on port `11443` or forwarding WebUI logins to another instance's backend.
- **Bedrock & Multi-Type Server Download Stalls & Permanent Running Notifications**: Replaced unthrottled per-chunk notification DB writes (`ThrottledSetupNotifier`), fixed a Bedrock archive size-cap fallback reading `IMPORT_MAX_ARCHIVE_BYTES` safely from `IMPORT_MAX_EXTRACT_BYTES`, added HTTP/2-first streaming with automatic IPv4 + HTTP/1.1 fallback transport retries (`stream_url_to_file_with_resilience`) and stall/total deadlines across all 16 server types, deduplicated `create_server` background tasks, and ensured corrupt archives (`BadZipFile`), timeouts, and cancellation always clean up temporary files/subprocesses and settle notification/task state cleanly.

### Security
- **Docker Node.js Base Image Upgrade (`Dockerfile`)**: Migrated the frontend builder and copied container runtime from End-of-Life `node:20-bookworm-slim` to `node:22-bookworm-slim` (Node.js 22 LTS `22.24.0+`, mitigating the December 2026 Node.js security advisories including `CVE-2026-143941`–`CVE-2026-143948`).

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
