# Server Import & Multi-Target Backup Guide (`docs/en/import-and-backup.md`)

> **Language / 言語**: **English** | [日本語](../ja/import-and-backup.md)

SectorTail provides resumable server import pipelines for onboarding existing Minecraft servers alongside multi-destination backup profiles supporting 10 local and remote storage providers.

> The server overview shows what is looked after automatically and has a **Back up now** button. If no backup profile exists yet, the first backup creates a basic one that keeps seven copies. Starting a stopped server while it is being backed up asks for confirmation first.

---

## 1. Server Import & Re-Registration (4 Modes)

Use the Server Import workflow (`/api/v1/import/sessions`, `PUT .../chunks`, `POST .../files`, `PUT .../batch`, `POST .../commit`, `/api/v1/import/local`, `GET /api/v1/import/local/directories`) to bring existing servers into SectorTail management:

| Import Mode | Mechanism | Key Safeguards & Features |
|---|---|---|
| **`archive`** | Archive sent from the browser (`.zip`, `.tar`, `.tar.gz`, `.tar.bz2`, `.tar.xz`, `.7z`) | Resumable (up to `IMPORT_CHUNK_SIZE_BYTES=8 MiB` per request), ZipSlip & symlink rejection, decompression size (`200 GB` default `IMPORT_MAX_EXTRACT_BYTES`), entry count (`1000000` `IMPORT_MAX_ENTRIES`), and compression-ratio limits (`100x` `IMPORT_MAX_COMPRESSION_RATIO`) |
| **`folder`** | Sends a whole folder from the browser, grouping small files and splitting large ones | Resumes where it stopped, checks free space on the servers volume, validates paths, and sends `IMPORT_FOLDER_PARALLEL=3` requests at a time (at most 4 in the browser) |
| **`directory`** | Register an existing local filesystem directory (**admin-only**) | Requires `role == "admin"`; inspects server binaries and configs cleanly before creating database ownership |
| **`orphan`** | Re-adopt an unregistered folder directly under `SERVERS_DIR` | Scans the top level of `SERVERS_DIR` for directories not currently bound to any DB record and registers them without file duplication |

### Import Session Lifecycle
1. Create an import session (`POST /api/v1/import/sessions`): validates available disk space, suggests a server name, reserves non-conflicting server ports (`IMPORT_PORT_SCAN_LIMIT=200`), and returns active validation limits.
2. Send a folder or an archive (register the list with `POST /api/v1/import/sessions/{session_id}/files`, then send the contents with `PUT .../batch`), or select a local source (`POST /api/v1/import/local`).
3. Commit the session (`POST .../commit`): background workers (`import_execution_worker.py` / `ImportTask`) run edition auto-detection, Java compatibility resolution, `server.properties` alignment, and ownership setup while `gc_loop` handles interrupted sessions after `IMPORT_INTERRUPT_MINUTES=30` and expires historical records after `IMPORT_COMPLETED_RETENTION_DAYS=7`.

Incoming files are kept in `SERVERS_DIR/.import-staging/` and renamed into the server folder at the end. The file list and the received positions are stored beside them in `state.db`, so the main database does not grow with the number of files.

The server type, version, and Java are detected from the files unless you pick them.

### Importing a Large Folder

For folders above 5 GB or 20,000 files, the size, free space, expected time, and other ways are shown before anything is sent. Folders with hundreds of thousands of files can be sent, but the time depends on the speed of your connection.

| Where the folder is | Recommended way |
|---|---|
| On the machine running SectorTail | Choose **The machine running SectorTail**. It is registered at once without a copy (folders outside `servers` need an administrator) |
| On another device in the same LAN | Copying it into the `servers` folder with a shared folder or a USB drive and registering it under **In SectorTail's folder** is the most reliable way. Sending it from the browser also works |
| Somewhere else | Send it from the browser. If it is cut off, it continues where it stopped |

- **Choosing**: With many files, drag the folder onto the screen. In Chrome and Edge over HTTPS or `localhost`, the button also starts counting at once. Otherwise, nothing changes on screen after using the button until the browser has counted every file.
- **While sending**: It continues while you use other SectorTail screens. Keep the tab open. Phones may stop when the screen turns off.
- **When it stops partway**: It continues by itself once the connection is back. If the tab was closed, choose the same folder again on the import screen to send only the rest. Partial data is deleted `IMPORT_COMPLETED_RETENTION_DAYS=7` days after the interruption.
- **Files that cannot be sent**: They are listed after everything else has been sent. You can send them again or import without them. Files left out are recorded in the warnings and the audit log.
- **When a choice is needed**: If there are several JAR files, or a server with the same name has appeared, you can choose again without sending the data a second time.
- **When an import fails**: If the disk is full or something unexpected happens, what you sent is kept and a notification tells you. Remove the cause and press "Try again" to continue without sending it a second time. The data is deleted `IMPORT_COMPLETED_RETENTION_DAYS=7` days after you last looked at it, or at once when you cancel the import. Damaged archives and unsupported formats are deleted immediately, because trying again cannot help.

Archives can also be paused, continue after the tab was closed, and show their progress on other screens. If you choose a different file, SectorTail notices the difference and stops. Extracting needs free space for the contents as well; the archive is deleted once it has been extracted.

---

## 2. Backup Profiles & Multi-Target Pipelines

`/servers/[id]/backup` shows when the last backup was made and whether automatic backups are on, and lets you back up or restore right there. **Backup settings** (profiles) decide what is saved and where, and each server can have several:

- **Profile Scope, Format & Encryption**: Choose target inclusions/exclusions, archive format (`zip`, `tar.gz`, or `7z`), retention caps (`BACKUP_MAX_COUNT=10` by default; `0` follows that shared limit and `-1` keeps every backup), optional streaming `AES-256-GCM` + `Argon2id` archive encryption (`.enc` / `STENC1`, with legacy Fernet decryption fallback), and priority-ordered storage destinations (`/destinations/reorder`). *(Automated schedules are defined separately on `AutomationProfile` via `backup_run_profile`.)*
- **Pre-Backup Checks & Execution**: Verify source readiness (`/check-source`), inspect active backup jobs, cancel in-flight jobs if necessary, and verify destination reachability (`/test-connection`) and remote directory trees (`/browse`, `/select-root`).
- **Deleting Settings**: Backups made with a profile stay in the history after the profile is deleted.
- **Trying again**: A failed transfer is tried again up to the number of times in the settings. `0` means it is not.
- **Where Command Hooks Run**: Hooks that start with `say` are sent to the server console. `save-off`, `save-on`, and `save-all` are skipped because the backup already takes care of them. Everything else runs as a command on the host OS.
- **Command Hooks Timeout**: Administrator backup command hooks execute with strict timeout ceilings (`BACKUP_COMMAND_HOOK_TIMEOUT_SECONDS=300`, range `1–3600` seconds).

### Where Backups Are Saved

"Local" means the device running SectorTail.

| Choice | Where Backups Stay | Suited To |
|---|---|---|
| **Local only** | Locally | Saving and restoring quickly |
| **Local and elsewhere** | Locally and at the destinations you add | Being prepared for a broken device |
| **Elsewhere only** | Only at the destinations you add | Little local space |

With "Elsewhere only", the local file is deleted after the size at the destination has been checked. Where the service reports a hash, that is compared too. With "Read it back after saving", the whole file is read once more to check its contents, which takes about twice the traffic.

- **Some destinations fail**: The copies that arrived stay, and the backup is marked "Partly failed".
- **All destinations fail**: Only the latest backup is held locally. Choose "Send again" or "Discard" in the history. It disappears by itself after the next successful backup. Automations and alerts treat this as a failure.
- **Number kept**: Only successful backups count. If this backup fails, no older one is deleted.

### Saving Without Local Space (Writing Directly)

With "Elsewhere only", you can also choose how backups are made.

| | Make Locally, Then Send (Recommended) | Write Directly |
|---|---|---|
| Local space | One backup, only while it is being made | None |
| When it fails partway | It can be sent again from the local file | Nothing is left of that backup |
| Server | Keeps running | Keeps running or is stopped (a running Bedrock server is stopped) |
| Formats | All | `zip`, `tar.gz` |
| Destinations | All | The first cannot be OneDrive |

- **While the server keeps running**: Minecraft's autosave is paused until the world has been read, for 15 minutes at most. You can change this limit. If the time is likely to run out, the backup is cancelled and autosave resumes. If the server is killed in the meantime, changes made since the pause may be lost. With a slow connection or a large world, stop the server instead.
- **Several destinations**: The backup is written to the first one (the relay source). Autosave then resumes, and the other destinations are supplied from there. If that fails, the first copy stays and the backup is marked "Partly failed". Reorder the list to change the relay source. OneDrive cannot be one, because it does not accept files whose size is not yet known.
- **Partly written files**: Anything a failure or crash leaves at a destination is deleted at the next start or backup.

---

## 3. All 10 Supported Storage Destinations

| Storage Identifier | Protocol / Label | Auth Model | Primary Configuration Notes |
|---|---|---|---|
| `local` | Local Disk | `none` | Restricted strictly to `BACKUP_DIR` (`./backups`) plus explicit directories configured in `BACKUP_ALLOWED_LOCAL_ROOTS` |
| `google_drive` | Google Drive | `oauth` | Uses OAuth 2.0 Client ID/Secret stored encrypted in `OAuthClientSecret` and state-bound HMAC verification |
| `onedrive` | OneDrive / Microsoft 365 | `oauth` | Uses OAuth 2.0 authorization & automatic token refresh |
| `dropbox` | Dropbox | `oauth` | Uses OAuth 2.0 offline refresh tokens |
| `s3` | Amazon S3 / S3-Compatible | `access_key` | Compatible with AWS S3, MinIO, Cloudflare R2, etc. (endpoint, bucket, region, keys) |
| `ftp` | FTP | `basic` | Standard username/password remote target |
| `ftps` | FTPS | `basic` | Explicit TLS FTP endpoint |
| `sftp` | SFTP | `ssh` | SSH password or private-key remote SFTP storage |
| `smb` | SMB / CIFS | `basic` | Windows / Samba network share target |
| `webdav` | WebDAV | `basic` | HTTP/HTTPS WebDAV server (Nextcloud, ownCloud, Apache, etc.) |

> [!CAUTION]
> **SSRF & Local Path Boundaries**
> Loopback (`127.0.0.0/8`, `::1`, `localhost`), link-local/cloud metadata (`169.254.0.0/16`), and CGNAT targets are **always blocked** regardless of configuration. By default `BACKUP_ALLOW_PRIVATE_NETWORK=false` also blocks RFC1918/ULA private LAN targets; allow it under Shared settings > Basics, or set `BACKUP_ALLOW_PRIVATE_NETWORK=true`, only when intentionally targeting a trusted internal NAS or MinIO server. For local backups outside `./backups`, configure `BACKUP_ALLOWED_LOCAL_ROOTS` explicitly in `.env` — see [Configuration](configuration.md).

### Local Destinations & Permissions

- **Non-admins**: Can only configure paths inside `BACKUP_DIR/<server ID>`. Ask an administrator to set up any other location. Backups can also be saved to a shared folder set by an administrator, but only copies recorded for that server can be viewed or restored.
- **All users**: Another server's backup folder cannot be used as a destination. If an existing profile points at one, saving to that destination fails, so change the setting.
- **Changing the endpoint**: After changing the type, host, or port, enter the password or key again.

### After Deleting Settings or a Destination

If some backups exist only there, SectorTail keeps just the connection details, encrypted, so that you can still get them back. The confirmation shows how many there are.

- The details are deleted by themselves once no such backup is left. Backups you deleted at the destination yourself can be taken out with "Remove from history".
- "Connections kept for old backups" on the backup screen lists what is kept and lets you delete it.
- To delete them at once, turn on "Delete the connection right away as well" in the confirmation. Those backups can then no longer be restored from the screen.

---

## 4. Preview, Download & Safe Restore Workflow

1. **Archive Inspection (`/api/backup/{server_id}/preview`)**: Inspect archive contents safely before overwriting active server files. For a ZIP elsewhere, only the necessary parts are read. TAR and 7Z archives, and anything on FTP or FTPS, are fetched as a whole first. You can restore everything without waiting for the list.
2. **Encrypted/Safe Download via POST One-Time Ticket**: Call `POST /api/backup/{server_id}/download-ticket` (`{ path, decrypt, password }`) so decryption passwords stay inside encrypted-in-transit POST bodies rather than URL query strings, then fetch `GET /api/backup/{server_id}/download?ticket=...` (authenticated user must hold `server.backup.read` and match the ticket issuer; query-string `password` parameters are rejected with HTTP `400`). A wrong decryption password answers `400` when the ticket is requested. A backup that exists only elsewhere is fetched first, and the download then starts. The fetched file is deleted 30 minutes after its last use.
3. **Stop-Guarded Restore (`/api/backup/{server_id}/restore`)**: Verify server status before restoring so live Minecraft world chunks are never corrupted mid-write. Always verify world integrity on startup after restoration.
4. **Backups before world resets (`BACKUP_DIR/dimension_resets/`)**: Made before manual and automated resets and restored from the world management screen. They do not appear in the regular backup history. Backups of manual resets are never deleted automatically. Those of automated resets are deleted from the oldest once the configured number is exceeded. Terrain-only backups in the storage format used before 26.1 cannot be restored to a world that has moved to the 26.1 format.
5. **Launch Files**: When a non-admin restores an archive that cannot be confirmed as created by SectorTail, such as a manual upload, launch files like `run.sh` and `user_jvm_args.txt` are not restored and the current ones remain. The completion notification shows how many were skipped. To restore launch files as well, have an administrator run the restore.

### How Restoring From Elsewhere Works

1. The archive is fetched and compared with the recorded SHA-256. If they differ, the restore ends without touching the server. The limits for size, number of files, and compression ratio, shared with imports, are checked here too.
2. The server is stopped, a copy of its current state is made, and the files are restored. The server keeps running until the archive has been fetched and checked.

**When local space is short**, you can agree to restore straight from the destination. The whole archive is read once first to check it, so this takes about twice the traffic and time.

- The copy of the current state is made at the same destination. It can be deleted automatically after the restore, or later from the history. It cannot be made on OneDrive.
- 7Z archives, and anything on FTP or FTPS, cannot be restored this way. Free up some space instead.
- If the connection is lost partway, old and new files are mixed. That server cannot start until you restore again or allow starting on the backup screen.
