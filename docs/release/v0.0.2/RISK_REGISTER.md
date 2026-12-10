# SectorTail v0.0.2 Release Risk Register

**Language / 言語**: **English** | [日本語](RISK_REGISTER.ja.md)

**v0.0.2 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Summary Risk Matrix

| Risk ID | Category | Severity | Likelihood | Mitigation / Control | Status |
|---|---|---|---|---|---|
| **R-02-01** | Deployment / `systemd` | **High** | Medium | [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh) pre-checks `/home`/`/root`/`/run/user` targets, `.env` paths, parent `+x` traversal, and `start-ubuntu-prod.sh --install-systemd` home delegation | Mitigated (`test_ubuntu_systemd_service.py`) |
| **R-02-02** | Runtime Toolchain | **High** | Medium | `readlink -f` validation rejects `nvm`/`pyenv` home-scoped toolchains early (exit `3`) before installing packages or creating units | Mitigated (`test_ubuntu_systemd_service.py`) |
| **R-02-03** | Permissions / Binaries | **Critical** | Medium | `--fix-permissions` applies relative `u+rwX,g+rX,g-w,o-rwx` (never blanket `0640`) preserving `+x` on extensionless JVM/Bedrock/venv/tunnel binaries | Mitigated (`test_ubuntu_systemd_service.py`) |
| **R-02-04** | Database / Locking | **High** | Low–Med | `database._enforce_sqlite_file_permissions()` ignores transient `OSError` races on WAL/SHM, uses `cursor.fetchall()`, and `--migrate-from` stops processes and uses `sqlite3.backup()` | Mitigated (`pytest 735 passed`) |
| **R-02-05** | Shutdown / Data Loss | **High** | Low–Med | `deploy/sectortail.service` sets `KillMode=mixed` + `TimeoutStopSec=120` paired with `45s` supervisor stop timeout so worlds flush cleanly before `SIGKILL` | Mitigated (`test_ubuntu_systemd_service.py`) |
| **R-02-06** | Recovery / Privilege Drop | **Medium** | Low | `rollback.sh` blocks active `systemd` units and guards root-to-owner privilege drop against infinite recursion | Mitigated (`test_ubuntu_systemd_service.py`) |
| **R-02-07** | CI / Bilingual Diff Parity | **Medium** | Low | Synced `docs/ja/automation-and-monitoring.md` and added `--check-git-diff origin/main` verification to `release-guide.{md,ja.md}` | Mitigated (Verified vs `origin/main`) |
| **R-02-08** | Host / External Runtimes | **Medium** | Unknown | Sandbox lacks `sudo`/PID 1 `systemd`, Windows host, and Docker daemon build execution in this turn | `[Unverified]` until PR CI & human host check |

---

## 2. Detailed Risk Analysis & Rollback Safeguards

### R-02-01 & R-02-02: `ProtectHome=yes` and User-Home Toolchains
- **Risk**: Standard Ubuntu home directories (`0750`) and `systemd` `ProtectHome=yes` hide `/home`, `/root`, and `/run/user`, causing `200/CHDIR` or `nvm`/`pyenv` execution failures under user `sectortail`.
- **Mitigation**: [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh) fails fast (exit codes `2` and `3`) with actionable `/opt/sectortail` / system package guidance, and [`start-ubuntu-prod.sh`](../../../start-ubuntu-prod.sh) automatically routes `--install-systemd` invoked from `/home` to `/opt/sectortail` instead of `--in-place`.

### R-02-03 & R-02-04: Extensionless Executable Preservation & SQLite WAL Races
- **Risk**: Naive `0640` file permission resets break `.venv/bin/*`, `node_modules/.bin/*`, `java`, `jspawnhelper`, `bedrock_server`, and `cloudflared`, while unchecked `os.chmod` on `-wal`/`-shm` during SQLite checkpoints risks `FileNotFoundError`.
- **Mitigation**: `apply_workspace_permissions()` uses relative `chmod -R u+rwX,g+rX,g-w,o-rwx` plus targeted `.sh` `+x` and secret/`*.db*` `0600`; [`backend/database.py`](../../../backend/database.py) wraps `.db`/`-wal`/`-shm` permission clamping in `except OSError: pass`.

### R-02-06 & R-02-08: Emergency Rollback & Unverified Host Boundaries
- **Rollback Plan**: If an operator encounters issues after upgrading to `v0.0.2`, stop the service (`sudo systemctl stop sectortail.service`) and run `sudo bash /opt/sectortail/rollback.sh` (automatically drops `root` -> `sectortail` safely), or copy back preserved `--migrate-from` source directories. Live PID 1 `systemd` host startup, native Windows CI, and full Docker image builds remain documented as explicit `[Unverified]` items pending CI PR run and maintainer smoke testing.
