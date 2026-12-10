# SectorTail v0.0.2 Quality Assurance & Test Plan

**Language / 言語**: **English** | [日本語](TEST_PLAN.ja.md)

**v0.0.2 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Purpose & Evidence Policy

This Test Plan defines the automated and manual verification gates for **SectorTail `v0.0.2`**. Every verification claim must distinguish directly observed command passes (`[Verified]`) from host-only or post-merge operations (`[Unverified]` / `[Human]`) without extrapolation.

---

## 2. Automated Test Coverage Added for `v0.0.2`

[`backend/tests/test_ubuntu_systemd_service.py`](../../../backend/tests/test_ubuntu_systemd_service.py) adds 8 automated verification cases:
1. **`test_deploy_systemd_unit_hardening_and_env_order`**: Verifies required hardening directives in [`deploy/sectortail.service`](../../../deploy/sectortail.service), absence of legacy `sectortail-{backend,frontend}.service` templates, omission of JVM/psutil-breaking directives, and strict ordering of all `Environment=` defaults before `EnvironmentFile=`.
2. **`test_supervisor_stop_timeout_aligns_with_systemd`**: Verifies [`scripts/startup_supervisor.py`](../../../scripts/startup_supervisor.py) configures `45.0s` non-container stop timeout safely below `TimeoutStopSec=120`.
3. **`test_update_archive_and_rollback_include_service_installer_and_clean_deploy`**: Verifies `build_release_archive` packs `install-ubuntu-service.sh` and `deploy/sectortail.service`, and `apply_clean_sync` prunes stale two-unit `.service` files while preserving executable `.sh` permissions.
4. **`test_sqlite_enforce_file_permissions_and_race_safety`**: Verifies POSIX `_enforce_sqlite_file_permissions` clamps `.db`, `-wal`, and `-shm` to `0o600` while ignoring missing/transient WAL/SHM paths safely.
5. **`test_ubuntu_shell_scripts_syntax_and_cli_guards`**: Runs `bash -n` on all Ubuntu shell scripts and validates exit-code-`2` rejection across `/home`, `/root`, `/run/user`, privileged ports (`<1024`), duplicate ports, `--user root`, and orphan `--remove-user`.
6. **`test_fix_permissions_preserves_extensionless_executables`**: Confirms `apply_workspace_permissions` retains `+x` (`0o750`) on extensionless binaries (`.venv/bin/python`, `next`, `java`, `jspawnhelper`, `bedrock_server`, `cloudflared`), sets `+x` on `.sh` scripts, keeps plain config files non-executable (`0o640`), and clamps secrets and `data/*.db*` to `0o600`.
7. **`test_install_script_env_validation_and_unit_rendering`**: Verifies `.env` home-path rejection, `--migrate-from` source-path rejection (`exit 4`), external `ReadWritePaths` unit rendering with valid `Environment=` ordering, and safe non-deleting code synchronization.
8. **`test_start_ubuntu_prod_home_delegation_and_rollback_guard`**: Verifies `build_systemd_delegate_args` omits `--in-place` for user home directories, confirms `rollback.sh` recursion/active-unit guards, and tests `check_runtime_binary_location` rejection for `/home/.../.nvm` paths.

---

## 3. Mandatory Pre-Release Verification Matrix

| Gate Category | Command | Required Outcome | Target Platform |
|---|---|---|---|
| **SSOT Sync** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0`, `version=0.0.2`, 9 targets synced | Cross-platform |
| **Backend Lint & Suite** | `ruff check backend scripts && .venv/bin/python -m pytest -W default backend/tests` | Exit `0`, all 735 tests pass cleanly | Linux & Windows CI |
| **Python Vulnerability Audit** | `uvx pip-audit --cache-dir /tmp/pip-audit-cache -r backend/requirements.txt --progress-spinner=off` (& `requirements-termux.txt`) | Exit `0`, `No known vulnerabilities found` | Cross-platform |
| **Static Compliance Suite** | `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, `check_docs_sync.py --check-git-diff origin/main` | All Exit `0`, 0 one-sided doc diffs | Repository-wide |
| **Shell Syntax & Compose** | `bash -n install-ubuntu-service.sh start-ubuntu-prod.sh setup-ubuntu.sh rollback.sh && docker compose config --quiet` | Exit `0` | Linux / Docker |
| **Frontend Suite** | `cd frontend && npm ci && npm audit --audit-level=high && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null` | Exit `0`, 0 high/critical CVEs, 35 Vitest tests pass, 0 license warnings/errors | Linux & Windows CI |
| **Archive Dry-Run** | Build `SectorTail-v0.0.2.zip` via `services.update_archive.build_release_archive` | Valid root prefix, mandatory files present, `backend/tests/` & `docs/release/` excluded | Linux / Windows |

---

## 4. Host & Post-Release Unverified Boundaries

The following checks require privileged host access or live GitHub infrastructure and remain tracked until executed by the maintainer:
- Live execution of `sudo bash install-ubuntu-service.sh` and `systemctl status sectortail.service` on an Ubuntu host PID 1 environment.
- Full `docker build -t sectortail:ci-test .` and Playwright E2E `npm run test:e2e` runtime pass after `0.0.2` edits.
- Native Windows CI pass on the `dev` PR and live `.github/workflows/release.yml` asset generation + `/admin/update` smoke test once `v0.0.2` is tagged.
