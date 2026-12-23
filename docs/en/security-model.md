# Security Model & Hardening Checklist (`docs/en/security-model.md`)

> **Language / 言語**: **English** | [日本語](../ja/security-model.md)

SectorTail operates privileged local server runtimes, file archives, credentials, and network ports on self-hosted machines. This document summarizes its trust boundaries, enforced defense layers, and operator hardening steps.

---

## 1. Architecture Trust Boundaries

- **External Reverse Proxy -> Next.js (`3000`) / FastAPI (`11443`)**: Public traffic terminates TLS at Nginx/Caddy (`PROXY_TRUSTED_HOSTS`, `X-Forwarded-Proto`, `X-Forwarded-For`) and passes sanitized origins validated by `CORSMiddleware` and `is_allowed_origin`.
- **Browser -> Backend Auth Session**: Authenticated browser sessions use `HttpOnly` JWT cookies (`st_access_token`) plus `X-CSRF-Token` double-submit headers rather than storing session JWTs in `localStorage`.
- **Control Plane -> Minecraft & Subprocesses**: Managed game servers run inside confined instance folders (`SERVERS_DIR`) with JVM flag validation and isolated stdio logs (`logs/instances/<server_id>.log`). On Ubuntu `systemd` deployments, the entire process tree runs under the dedicated unprivileged system user `sectortail` (`User=sectortail`, `Group=sectortail`, `NoNewPrivileges=yes`, empty `CapabilityBoundingSet=`, `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`, `KillMode=mixed`, `LimitNOFILE=65536`), isolating managed server/mod/tunnel workloads from login user homes and `root`.
- **Control Plane -> Remote Storage & Mod APIs**: Outbound HTTP/storage connectors enforce SSRF IP validation and TLS/OAuth state signatures.

---

## 2. Authentication, Session Lifecycle & Access Control

- **Password Hashing & Token Security**: Passwords hash with **Argon2id** (`argon2-cffi`); JWTs sign/verify using **`joserfc`** (`HS256`/`HS384`/`HS512`). Production mode refuses default, short, or low-entropy `SECRET_KEY` values (`validate_runtime_security`).
- **First-Boot Random Admin Password**: Fresh databases seed `admin` with a random password written with `0600` permissions to `data/initial_admin_password.txt`, and enforce password replacement via `/security` (`must_change_password=true`) before permitting general API or SFTP usage.
- **MFA & Recovery Codes**: Users may enroll TOTP authenticators (`/api/security/mfa/setup`) with step reuse prevention (`mfa_last_used_step`), single-use `mfa_pending` JWT tracking (`_CONSUMED_MFA_PENDING`), and one-time recovery codes; per-user MFA policies (`User.mfa_policy`: `required` / `optional` / `disabled`) can be configured by admins via `PUT /api/users/{user_id}/mfa/policy`.
- **Passkeys / WebAuthn (`webauthn_service.py`, `cbor_minimal.py`)**: Pure-Python CBOR/COSE WebAuthn verification using `cryptography` supporting ES256 (`-7`), RS256 (`-257`), and EdDSA (`-8`), enforcing strict single-use challenge cache consumption, RP ID & Origin validation (`WEBAUTHN_RP_ID`, `WEBAUTHN_ORIGINS`), monotonic `sign_count` rollback rejection, `must_change_password` / `LoginLockout` parity, plus WebAuthn second-factor MFA and `X-Reauth-Token` issuance.
- **User Login OIDC / OAuth2 SSO (`sso_service.py`)**: Admin-configured external providers (`sso_providers`, strictly isolated from cloud backup `oauth_client_secrets`) enforce HTTPS/loopback issuer checks, PKCE S256 + HKDF-signed `state` verification, OIDC `id_token` `alg` allowlists (rejecting `alg=none` and symmetric confusion), redirect URI query/fragment rejection, fail-closed `jit_provisioning=false` default, `must_change_password` enforcement, and `X-Reauth-Token` for admin provider changes.
- **DB-Backed Login Lockout (`LoginLockout`)**: Failed login/MFA/Passkey attempts across HTTP `/api/auth/*`, SFTP passwords, and SFTP MFA trigger persistent DB lockout tracking (`(username, ip_address)`) resilient across restarts, while HTTP `/api/auth/mfa/verify`, `/api/auth/passkeys/*`, and `/api/auth/sso/*` enforce rate limits with audit and notification logging.
- **Session Tracking & Step-Up Re-Auth**: Active logins record sessions in `UserSession` allowing individual/bulk revocation (`/api/security/sessions`), while high-risk actions require short-lived `X-Reauth-Token` verification.
- **Scoped RBAC & Delegation**: Fine-grained `Permission` grants, `Role`, `Usergroup`, `RoleServerScope`, temporary `UserPermissionGrant` / `GroupPermissionGrant` expirations, and bounded `DelegationRule` permissions restrict users to authorized servers and actions, backed by synchronous `audit_logs` + `logs/audit/operations_YYYY-MM-DD.log`.
- **Delegation Boundaries (`delegation_service.py`)**: A non-admin may add or remove a role or permission only when one active delegation rule covers both the role (or permission) and the servers, and the actor holds that permission on those servers. Ranges of several rules are never combined. Changing group members applies the same check to the group's roles and grants. Only administrators can change a user to `admin`, and resetting a password or MFA requires the actor to hold every permission of the target user.
- **Host-Trusted Administrator Emergency Recovery**: Administrator lockout, MFA/Passkey loss, and missing-admin recovery are isolated from the unauthenticated web surface (the login help modal is strictly read-only) and executed via `recover-admin.sh` / `recover-admin.bat` (`getpass` TTY entry, zero CLI plaintext passwords, POSIX UID/WAL `0600` guards, multi-instance ambiguity checks) or one-shot `RESET_ADMIN_REQUEST` triggers (`0600` temporary passwords expiring after `ADMIN_RECOVERY_TEMP_PASSWORD_TTL_MINUTES`), immediately revoking `UserSession` rows, advancing `token_invalid_before`, and disconnecting open Console/Events WebSockets ([Admin Recovery Guide](admin-recovery.md)).

---

## 3. Filesystem, Archive, SSRF, JVM & SFTP Defenses

| Threat Surface | Enforced Defense Mechanism |
|---|---|
| **Path Traversal & Symlinks** | User file/backup/import/log paths validate containment through `resolve_within` (`Path.resolve()` + `relative_to()`), while `ensure_no_symlink_ancestors` and archive extractors reject symlinks cleanly. Local backup targets require `BACKUP_DIR` or `BACKUP_ALLOWED_LOCAL_ROOTS`. |
| **Other Servers' Backups & Saved Credentials (`backup_scope.py`)** | `BACKUP_DIR/<server ID>` of another registered server is never accepted as a destination, even for administrators. Non-admins can only configure their own server's area, and in a shared root set by an administrator they can open only recorded copies. Masked secrets are reused only for the storage type, host, and port they were saved with. |
| **Launch File Tampering (`path_safety.py`)** | Files such as `run.sh` and `user_jvm_args.txt` are identified after collapsing `.` / `..`, removing Windows trailing dots and alternate data streams, and resolving symlinks. Non-admins also cannot delete, move, or copy folders that contain them. When a non-admin restores an archive whose SHA-256 does not match a backup created by SectorTail, its launch files are skipped. |
| **Archive Attacks (ZipSlip / Bombs)** | Both importer and file extractors inspect entries prior to extraction, rejecting `..`, drive prefixes, symlinks, hardlinks, excess entry counts (`200000`), compression-ratio bombs (`100x`), and byte caps (`IMPORT_MAX_EXTRACT_BYTES` / `2 GiB` updater cap). |
| **SSRF on Remote Backup / Modpacks / OAuth / Catalogs** | Remote storage/webhook checks resolve hostnames and block RFC1918 private IPs by default (`BACKUP_ALLOW_PRIVATE_NETWORK=false`), while loopback (`127.0.0.0/8`, `::1`), link-local metadata (`169.254.0.0/16`), and CGNAT (`100.64.0.0/10`) are always blocked. Mod/Modpack/Datapack downloads (`mod_download_guard.py`) unconditionally enforce HTTPS, trusted CDN allowlists (`modrinth.com`, `curseforge.com`, `hangarcdn.papermc.io`, `api.spiget.org`, etc.), and fail-closed DNS/IP checks. OAuth/SSO redirect state binds with HKDF-derived HMAC. |
| **Datapacks Confinement (`datapack_service.py`)** | Inspects `.zip` archives with ZipSlip, symlink/hardlink, compression-ratio/size caps, and `pack.mcmeta` structural validation confined strictly to `<world_dir>/datapacks/` via `resolve_within`; optional live `/reload` requires explicit `server.console.write`. |
| **UPnP LAN Boundary & Tunnel Isolation** | `upnp_service.py` restricts gateway discovery/control URLs strictly to RFC 1918 LAN targets with custom XML DOCTYPE/entity rejection; `tunnel_binary_service.py` and `tunnel_manager.py` require `X-Reauth-Token` for installs and tunnel mutations, verify official GitHub release SHA-256 digests into protected `data/tunnels/bin/`, store `frpc.toml`/`cloudflared` configs with `0600` perms under `data/tunnels/runtime/`, and execute subprocesses without shell expansion. |
| **`server.properties` Tampering (`server_properties.py`)** | The settings API never returns `rcon.password` or accepts changes to it (regeneration requires `X-Reauth-Token`). Key names are trimmed before the check, and characters that Java could resolve to a different key (whitespace, `=`, `:`, `\`, control characters, or a leading `#` / `!`) are rejected. Line breaks and NUL are stripped from values, and a trailing `\` that would continue the line is escaped for Java editions. |
| **Command & JVM Injection** | Custom startup options pass JVM flag blocklist validation (`FORBIDDEN_JVM_ARG_PREFIXES`, `@argfile` rejection) and admin-only protected launch-file checks; `data/config/executable_allowlist.default.json` governs import-time Unix `0755` executable permission grants; no user fields invoke unescaped shells. |
| **Embedded SFTP (`SFTP_ENABLED=false`)** | Disabled and localhost-bound (`127.0.0.1`) by default with an auto-generated `0600` `ssh-ed25519` host key (`data/sftp_host_key`); enforces `must_change_password`, DB lockout, user MFA/TOTP verification, and per-server RBAC file scopes (`build_sftp_server_scopes`). |
| **Web Content Security, WS Auth & Log Privacy** | Security headers (Next.js `nosniff`, `X-Frame-Options: DENY`, CSP, `Cache-Control: no-store, must-revalidate`; FastAPI conditional `HSTS` & `Permissions-Policy`), single-use 60s download / 30s WS tickets, `Origin` validation, and regex log masking (`***MASKED***`). Both console WS and shared event bus `/api/events/ws` enforce per-channel RBAC/server scopes and close revoked or deactivated sessions (`4001`). |

---

## 4. Operator Production Hardening Checklist

1. Generate a strong unique `SECRET_KEY` (>= 32 chars) and keep `APP_DEBUG=false`.
2. Rotate the bootstrap `admin` password immediately on `/security` and enable TOTP MFA.
3. Place SectorTail behind an HTTPS reverse proxy (Nginx/Caddy with WebSocket support), set `PROXY_TRUSTED_HOSTS` precisely, keep `COOKIE_SECURE_MODE=auto` (or `true`), and restrict `CORS_ORIGINS` to exact public URLs without `*`.
4. Leave `SFTP_ENABLED=false` and `BACKUP_ALLOW_PRIVATE_NETWORK=false` unless explicitly needed; keep `BACKUP_ALLOWED_LOCAL_ROOTS` minimal.
5. Ensure POSIX production deployments isolate processes under a non-privileged system account (`install-ubuntu-service.sh` creates `sectortail` with `UMask=0027`, preserves `0600` on `.env`, `data/initial_admin_password.txt`, `data/sftp_host_key`, and `data/sector_tail.db*`, and blocks paths under `/home`, `/root`, or `/run/user`).
6. Regularly run offline DB `.backup` verification and inspect [SECURITY.md](../../SECURITY.md) for reporting channels.
