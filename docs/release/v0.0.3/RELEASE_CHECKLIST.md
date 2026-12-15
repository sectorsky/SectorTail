# SectorTail v0.0.3 Release Go / No-Go Checklist

**Language / 言語**: **English** | [日本語](RELEASE_CHECKLIST.ja.md)

**v0.0.3 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Gate Overview & Sign-Off Rules

- **Target Version**: `0.0.3` (defined solely in [`data/app-info.json`](../../../data/app-info.json)) / **Release Tag**: `v0.0.3` (Standard Latest Release)
- **Rule**: Every `[Automated]` gate must pass cleanly after final code and documentation edits before committing `dev`, merging `dev` -> `main`, or pushing tag `v0.0.3`. Host-dependent or GitHub UI actions remain marked `[Human]` until executed.

---

## 2. Gate 1 — Version SSOT, Dependencies & Security Compliance

- [x] `[Automated]` [`data/app-info.json`](../../../data/app-info.json) updated to `0.0.3` and synchronized via `sync-app-info.js`; `python3 scripts/check_app_info_sync.py` confirms all 9 targets match (`version=0.0.3`, `GPL-3.0-or-later`).
- [x] `[Automated]` [`Dockerfile`](../../../Dockerfile) migrated from EOL `node:20-bookworm-slim` to `node:22-bookworm-slim` (`test_docker_and_container_mode.py` verified).
- [x] `[Automated]` `python3 scripts/check_spdx.py` passes across all source and script files (`SPDX-License-Identifier: GPL-3.0-or-later`).
- [x] `[Automated]` `pip-audit` (`backend/requirements.txt` & `backend/requirements-termux.txt`) and `npm audit --audit-level=high` report zero High/Critical vulnerabilities, and `node frontend/scripts/validate-licenses.js` reports `0 error(s) / 0 warning(s)`.
- [x] `[Automated]` Administrator emergency recovery enforces TTY `getpass` input, rejects plaintext `--password` CLI/trigger directives, protects `0600` temp passwords + SQLite WAL ownership, adds microsecond `iat_us` precision, and disconnects revoked Console WebSockets (`4001`).

---

## 3. Gate 2 — Download Resilience & Multi-Instance Port Isolation

- [x] `[Automated]` [`server_download.py`](../../../backend/services/server_download.py) & [`server_download_jobs.py`](../../../backend/services/server_download_jobs.py) pass all resilience, cancellation (`POST /api/servers/{id}/download/cancel`), deduplication, and startup orphan repair checks (`test_server_download_resilience_and_cancel.py` & `ServerDownloadCancel.test.tsx`).
- [x] `[Automated]` [`start-ubuntu-dev.sh`](../../../start-ubuntu-dev.sh), prod launchers, [`startup_supervisor.py`](../../../scripts/startup_supervisor.py), [`deploy/sectortail.service`](../../../deploy/sectortail.service), [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh), [`next.config.js`](../../../frontend/next.config.js), and [`api.ts`](../../../frontend/src/lib/api.ts) resolve `HOST`/`PORT` > `.env APP_HOST`/`APP_PORT` > `0.0.0.0`/`11443` while excluding `process.env.PORT` from Next.js rewrites (`test_ubuntu_systemd_service.py` & `nextConfigRewrites.test.ts`).

---

## 4. Gate 3 — Quality Suites, Bilingual Doc Parity & Archive Dry-Run

- [x] `[Automated]` `ruff check backend scripts` passes (`All checks passed!`) and clean-room Python `3.12.16` (`release.yml` parity) passes all `753` backend tests cleanly.
- [x] `[Automated]` Frontend `npm ci`, `npx tsc --noEmit`, `npm run lint`, `npm run test:unit` (`16 files / 43 tests`), `npm run build` (`38` routes), `npm run sbom`, and Playwright E2E (`4 passed`) all pass cleanly.
- [x] `[Automated]` `check_config.py`, `check_comments.py --strict`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, and `--check-git-diff origin/main` pass with `0` issues across all EN/JA pairs (`52` pairs total).
- [x] `[Automated]` `bash -n` across 9 scripts, Windows CRLF preservation, `docker compose config --quiet`, and local `SectorTail-v0.0.3.zip` archive dry-run (`838` files, zero test/dev/`docs/release/` leaks) pass with zero lingering `dist/` or `next-env.d.ts` noise.

---

## 5. Gate 4 — GitHub PR, Tagging & Post-Release Human Checks

- [ ] `[Human]` Commit and push `dev` via GitHub Desktop and confirm all PR CI checks targeting `main` (`Backend` Windows/Ubuntu Python `3.11`/`3.12`/`3.13`, `Frontend`, `Browser E2E Smoke`, `Dependency Security & Docker Build`, `lint`, `design-lint`, including `--check-git-diff origin/main`) pass green.
- [ ] `[Human]` Merge `dev` -> `main` (preserving `dev`), pull `main` locally in GitHub Desktop, and create + push annotated tag `v0.0.3`.
- [ ] `[Human]` Confirm [`.github/workflows/release.yml`](../../../.github/workflows/release.yml) publishes all 5 release assets (`SectorTail-v0.0.3.zip`, `.zip.sha256`, `SHA256SUMS.txt`, `.python.sbom.cdx.json`, `.node.sbom.cdx.json`), publish bilingual Release Notes with **Latest** selected, and smoke-test `./start-ubuntu-dev.sh` / `./recover-admin.sh` + `/admin/update`.
