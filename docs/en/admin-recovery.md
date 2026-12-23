# Administrator Emergency Recovery Guide

> **Language / 言語**: **English** | [日本語](../ja/admin-recovery.md)

Use this guide when an administrator account is locked out, loses its password, TOTP MFA authenticator, or WebAuthn passkeys, becomes disabled, or when no active administrator remains.

---

## 1. Host-Trusted Security Model & When to Use Emergency Recovery

SectorTail deliberately avoids SMTP-based unauthenticated administrator password resets over the web UI. Instead, **operating-system / container host access** is the sole trust boundary for administrator recovery:

- **Primary Recovery Path (`recover-admin.sh` / `recover-admin.bat`)**: Run locally on the SectorTail host or inside the container via `exec`. Interactive password entry reads from the TTY (`getpass`) and never accepts plaintext passwords on the command line (avoiding shell history and `ps` leaks).
- **Zero-Leakage Login Help Modal**: The `"Cannot sign in? / Forgot password"` button on the login screen opens a read-only help modal containing generic host commands and a link to this guide without querying backend APIs or exposing filesystem paths or usernames.
- **Role Boundary**: Recovery strictly targets accounts where `role == "admin"` (unless `--create-admin` explicitly restores a missing admin). Regular users should contact their server administrator.
- **No Persistent Reset Env Vars**: Environment variables that automatically reset passwords on every boot are never used, preventing accidental re-execution on future restarts.

---

## 2. Recovery Commands by Environment

Choose the command matching your deployment method ([Deployment Guide](deployment.md)):

```bash
# Ubuntu / Linux (systemd installation under /opt/sectortail)
sudo /opt/sectortail/recover-admin.sh

# Native Linux / Android Termux (run from the SectorTail root directory)
./recover-admin.sh

# Docker Compose (while container is running)
docker compose exec sectortail ./recover-admin.sh
```

```bat
:: Windows (native installation; run from SectorTail root or target --app-dir)
recover-admin.bat
```

### One-Shot Startup Trigger for Docker GUI / NAS Environments

If you manage Docker through a web GUI or NAS interface where attaching an interactive `exec` shell is inconvenient, you can place a one-shot trigger file named `RESET_ADMIN_REQUEST` inside the mounted `<DATA_DIR>` directory (default `./data/RESET_ADMIN_REQUEST`) and restart SectorTail:

```ini
# Optional directives in data/RESET_ADMIN_REQUEST (an empty file resets 'admin' with a temp password)
username=admin
reset_mfa=false
reset_passkeys=false
reactivate=true
```

Security rules enforced automatically by `consume_startup_recovery_trigger_if_present()`:
1. **Unlink Before DB Write**: SectorTail rejects symlinks and files over `4096` bytes, deletes `RESET_ADMIN_REQUEST` *before* mutating SQLite (aborting if the directory is mounted read-only), and generates a temporary password written solely with `0600` permissions to `<DATA_DIR>/admin_recovery_password.txt`.
2. **Plaintext Password Forbidden**: Placing `password=`, `new_password=`, or `pass=` inside `RESET_ADMIN_REQUEST` is rejected and ignored.
3. **Opt-Out Available**: Set `ADMIN_RECOVERY_TRIGGER_ENABLED=false` in `.env` to disable startup trigger handling entirely.

---

## 3. Safe Target Selection in Multi-Instance Environments

When multiple SectorTail installations coexist on one machine (for example, production in `/opt/sectortail` and staging in another directory), explicit precedence prevents resetting the wrong database:

1. **Path Resolution Precedence**: `--db-path <file>` > `--env-file <file>` > `--app-dir <dir>` > script root (`SECTOR_TAIL_HOME` in containers). Relative paths inside `.env` (`DATABASE_URL`, `DATA_DIR`, `LOG_DIR`) always resolve relative to the target app directory rather than your current working directory.
2. **Ambiguity Guard**: Running without `--app-dir`, `--env-file`, or `--db-path` from a working directory that contains another `.env` or `data/sector_tail.db` aborts immediately with exit code `2`.
3. **Inspection & Dry-Run Before Mutation**: Every invocation prints the **Target Instance Fingerprint** (resolution source, app dir, `.env` path, DB path/owner/size/mtime, `APP_PORT`, `FRONTEND_PORT`, server count + sample names, and admin account flags) and asks you to type the target username or `yes` before writing anything.

```bash
# List administrators and inspect the target instance without making changes
sudo /opt/sectortail/recover-admin.sh --app-dir /opt/sectortail-staging --list-admins

# Preview planned changes in dry-run mode using an explicit .env file
./recover-admin.sh --env-file /srv/sectortail-prod/.env --dry-run

# Unattended reset with a temporary 0600 password file (requires explicit target outside containers)
sudo /opt/sectortail/recover-admin.sh --app-dir /opt/sectortail --generate-password --yes
```

---

## 4. Recovering MFA, Passkeys, Lockouts, Disabled Accounts & Missing Admins

Every recovery run **always** clears all `LoginLockout` records for the target administrator across every IP address and invalidates all active JWT/cookie sessions and WebSocket connections. You can combine options as needed:

```bash
# Unlock account + clear active sessions WITHOUT changing the password
sudo /opt/sectortail/recover-admin.sh --no-password-reset

# Reset lost TOTP MFA secret/recovery codes (preserves mfa_policy, e.g. 'required') and Passkeys
sudo /opt/sectortail/recover-admin.sh --no-password-reset --reset-mfa --reset-passkeys

# Re-enable a disabled administrator account and generate a 15-minute temporary password
sudo /opt/sectortail/recover-admin.sh --reactivate --generate-password --ttl-minutes 15

# Emergency restore if the 'admin' user was deleted
sudo /opt/sectortail/recover-admin.sh --username admin --create-admin --generate-password
```

- When `--reset-mfa` is applied to a user whose `mfa_policy` is `"required"`, SectorTail preserves `mfa_policy="required"` so the next login routes cleanly into mandatory MFA re-enrollment (`mfa_setup_required`).
- Adding `--force-change` during an interactive password reset sets `must_change_password=True` so the operator is prompted to rotate it at `/security`.
- Passing `--password` or `--new-password` on the command line is explicitly rejected (exit code `2`).

---

## 5. Temporary Password Expiry, Session/WebSocket Revocation & Exit Codes

- **Temporary Password Lifetime**: Passwords issued via `--generate-password` or `RESET_ADMIN_REQUEST` expire after `ADMIN_RECOVERY_TEMP_PASSWORD_TTL_MINUTES` (default `30` minutes) stored in `users.recovery_password_expires_at`. Once expired, sign-ins via web login or SFTP fail with `401` (`i18n:auth.recovery_password_expired`), record `auth.recovery_password.expired` in audit logs, and delete `data/admin_recovery_password.txt`. Changing or resetting the password clears both the expiration timestamp and any leftover temporary/initial password files.
- **POSIX Ownership & SQLite WAL Protection**: Running SQLite tools directly as `root` on a service owned by `sectortail` can leave `-wal`/`-shm` owned by `root:root` and break the daemon. `recover-admin.sh` automatically drops privileges to the target DB owner (`runuser` / `gosu` / `sudo`), while `scripts/recover_admin.py` refuses UID mismatches (exit code `3`) and clamps `sector_tail.db*` to `0600`.
- **Live Session & WebSocket Termination**: Recovery advances `User.token_invalid_before`, deletes all `UserSession` rows, and causes open Console (`/api/console/{server_id}/ws`) and Events (`/api/events/ws`) WebSockets to disconnect (`4001`). Every execution appends `admin.emergency_recovery` (`HIGH_RISK_ACTIONS`) to `audit_logs` and `logs/audit/operations_YYYY-MM-DD.log` with zero credential leakage (see [Security Model](security-model.md) and [Configuration Reference](configuration.md)).

| Exit Code | Meaning |
|---|---|
| `0` | Success (including `--list-admins` and `--dry-run`) |
| `1` | Unexpected I/O or SQLite error |
| `2` | Invalid arguments, forbidden `--password` flag, missing TTY, or ambiguous multi-instance target |
| `3` | POSIX UID mismatch (`root` / wrong user vs DB owner) |
| `4` | Target file/user not found, non-admin target, disabled admin without `--reactivate`, or password strength failure |
