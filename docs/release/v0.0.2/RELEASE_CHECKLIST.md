# SectorTail v0.0.2 Release Go / No-Go Checklist

**Language / 言語**: **English** | [日本語](RELEASE_CHECKLIST.ja.md)

**v0.0.2 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Gate Overview & Sign-Off Rules

- **Target Version**: `0.0.2` (defined solely in [`data/app-info.json`](../../../data/app-info.json)) / **Release Tag**: `v0.0.2` (Standard Latest Release)
- **Rule**: Every `[Automated]` gate must pass cleanly after final code and documentation edits before merging `dev` into `main` or pushing tag `v0.0.2`. Host-dependent or GitHub UI actions remain marked `[Human]` until executed.

---

## 2. Gate 1 — Version SSOT, Dependencies & Legal Compliance

- [x] `[Automated]` [`data/app-info.json`](../../../data/app-info.json) updated to `0.0.2` and synchronized cleanly via `sync-app-info.js`; `python3 scripts/check_app_info_sync.py` confirms all 9 targets match (`version=0.0.2`).
- [x] `[Automated]` HTTP `_USER_AGENT` strings in [`tunnel_binary_service.py`](../../../backend/services/tunnel_binary_service.py), [`upnp_service.py`](../../../backend/services/upnp_service.py), and [`catalog_providers.py`](../../../backend/services/catalog_providers.py) reference `APP_VERSION` dynamically instead of hardcoded version literals.
- [x] `[Automated]` `python3 scripts/check_spdx.py` passes across all source and script files (`SPDX-License-Identifier: GPL-3.0-or-later`).
- [x] `[Automated]` `pip-audit` (`backend/requirements.txt` & `backend/requirements-termux.txt`) and `npm audit --audit-level=high` report zero High/Critical vulnerabilities, and `node frontend/scripts/validate-licenses.js` reports `0 error(s) / 0 warning(s)`.
- [x] `[Automated]` Zero external server-management product names or comparative phrases appear in modified code, scripts, or documentation.

---

## 3. Gate 2 — Ubuntu `systemd` Isolation, Security & Cross-Platform Parity

- [x] `[Automated]` [`deploy/sectortail.service`](../../../deploy/sectortail.service) enforces `User=sectortail`, `Group=sectortail`, `UMask=0027`, `KillMode=mixed`, `TimeoutStopSec=120`, `LimitNOFILE=65536`, `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`, `NoNewPrivileges=yes`, empty `CapabilityBoundingSet=`, `CacheDirectory=sectortail` (`0750`), and orders all `Environment=` defaults before `EnvironmentFile=-/opt/sectortail/.env`.
- [x] `[Automated]` Legacy `deploy/sectortail-backend.service` and `deploy/sectortail-frontend.service` are deleted and pruned cleanly during clean archive updates and rollbacks (`CLEAN_SYNC_DIRS` contains `deploy`, `CLEAN_SYNC_EXTENSIONS` contains `.service`).
- [x] `[Automated]` [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh) blocks `/home`/`/root`/`/run/user` targets and `.env` paths, rejects user-home runtimes (`nvm`/`pyenv` via `readlink -f`), rejects ports `<1024`, pre-creates `/var/cache/sectortail`, preserves `+x` on extensionless binaries under `--fix-permissions` (`u+rwX,g+rX,g-w,o-rwx`), performs safe non-deleting code sync + copy-based `--migrate-from`, and cleans drop-ins on `--uninstall`.
- [x] `[Automated]` [`rollback.sh`](../../../rollback.sh) blocks execution while `systemd` units are active and safely drops `root` privileges to directory owner with recursion guards.
- [x] `[Automated]` [`backend/database.py`](../../../backend/database.py) clamps POSIX SQLite `.db`, `-wal`, and `-shm` files to `0600` in race-safe fashion; Windows, Termux, Docker Compose (`docker compose config --quiet`), and local dev launchers remain intact.

---

## 4. Gate 3 — Quality Suites, Bilingual Doc Parity & Archive Dry-Run

- [x] `[Automated]` `ruff check backend scripts` passes with zero errors; `.venv/bin/python -m pytest -W default backend/tests` and clean-room Python `3.12.16` (`release.yml` parity) both pass all `736` tests (including `test_ubuntu_systemd_service.py` and `test_dashboard.py`).
- [x] `[Automated]` Frontend `npm ci`, `npx tsc --noEmit`, `npm run lint`, `npm run test:unit` (`13 files / 35 tests`), `npm run build`, and `npm run sbom` pass cleanly.
- [x] `[Automated]` `check_config.py`, `check_comments.py --strict`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, and simulated `check_docs_sync.py --check-git-diff origin/main` pass with zero errors.
- [x] `[Automated]` Local `SectorTail-v0.0.2.zip` archive dry-run succeeds cleanly while excluding `backend/tests/`, `docs/release/`, and dev-only files, and working tree has zero unintended `dist/` or `next-env.d.ts` artifacts.

---

## 5. Gate 4 — GitHub PR, Tagging & Post-Release Human Checks

- [ ] `[Human]` Push updated `dev` branch via GitHub Desktop and confirm all PR checks targeting `main` (including `Backend` / `--check-git-diff origin/main`, `Frontend`, `lint`, `design-lint`) pass green.
- [ ] `[Human]` Merge `dev` -> `main` (without deleting `dev`), pull `main` locally, create and push annotated tag `v0.0.2`.
- [ ] `[Human]` Confirm [`.github/workflows/release.yml`](../../../.github/workflows/release.yml) publishes all 5 release assets (`SectorTail-v0.0.2.zip`, `.zip.sha256`, `SHA256SUMS.txt`, `.python.sbom.cdx.json`, `.node.sbom.cdx.json`), curate Release Notes, verify **Latest** flag, and smoke-test live `sudo bash install-ubuntu-service.sh` + `/admin/update`.
