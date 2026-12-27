# SectorTail v0.0.14 Audit Evidence

**Language / 言語**: **English** | [日本語](AUDIT_EVIDENCE.ja.md)

**v0.0.14 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Scope

All results were observed on 2026-12-27 and 2026-12-28 on Linux, in clean copies of the `v0.0.14` candidate. Items that could not be run are listed in Section 3.

---

## 2. Observed Results

| Check | Result |
|---|---|
| `check_app_info_sync.py` | OK, `version=0.0.14` |
| `ruff check backend scripts .github/scripts` | `All checks passed!` |
| `pytest` on Python 3.11 / 3.12 / 3.13 | `1374 passed` each |
| Upload, import, and removal tests with a clock that moves in steps of 15.6 ms, as on Windows | `254 passed` |
| `pytest` with the Windows build of Python 3.12, run under Wine | `1354 passed`, `17 skipped`. The other 3 need Git or Node.js, which are not available there |
| `pip-audit` (both requirement files) | No known vulnerabilities, `1 ignored` (`CVE-2026-137940`) |
| `npm ci` and `npm audit --audit-level=high` | Exit code `0` |
| `tsc`, ESLint, Vitest, `next build`, license check on Node.js `20.18.3` / `22.21.1` | Exit code `0`, Vitest `312 passed` |
| Playwright E2E | `15 passed` |
| `check_config`, `check_comments --strict`, `check_spdx`, `check_i18n`, `check_design` | OK (`7858` keys per language) |
| `check_docs_sync.py --strict --require-full-tree` and `--check-git-diff origin/main` | OK, `120` document pairs |
| Release archive | `1097` files, `43` pages, no development files. The extracted archive builds every route on its own |
| Frontend stage of the `Dockerfile` | `next build` succeeds with only the files it copies |
| SBOM and checksums | CycloneDX 1.6 for Python and Node.js, `sha256sum -c` OK |
| Compose | `docker compose config --quiet` OK |

### Large Uploads

Measured with a production build and Chrome on the same computer as SectorTail. These runs were made on 2026-12-27, before the last changes to deletion, server groups, notifications, and the connection screen.

| Case | Result | Slowest health check | Memory of the browser tab |
|---|---|---|---|
| 300,000 files (4.9 GB) as a folder, replacing all of them | 250 seconds, all files identical | 0.97 seconds | 357 MB |
| 300,000 files chosen one by one | 474 seconds, all files identical | 2.4 seconds, cause fixed afterwards | 1,424 MB |
| One file of 300 GB | 37 minutes. Received parts were compared and then released, because the drive was too small. 273.8 GB have a recorded comparison without differences | 0.17 seconds | 255 MB |
| One file of 20 GB | The hash of the whole file is identical | 4.3 seconds, cause fixed afterwards | 139 MB |
| Import of 50,000 files, as a folder and as an archive | All files identical | Not measured | Not measured |

Pausing, a forced restart of SectorTail, a lost connection, and a closed tab were part of these runs. Deleting a server with 300,000 files was answered after 0.8 seconds and finished after a forced restart.

### Update Rehearsal

The published archives of `v0.0.13`, `v0.0.12`, `v0.0.11`, `v0.0.10`, `v0.0.9`, and `v0.0.8` were installed separately and started with their own production supervisor. Each was updated by its own updater from a local release server. `.env` still contained the two retired settings.

| Step | `v0.0.13` | `v0.0.12` | `v0.0.11` | `v0.0.10` | `v0.0.9` | `v0.0.8` |
|---|---|---|---|---|---|---|
| Online update found, checksum verified, and applied | OK | OK | OK | OK | OK | OK |
| Update refused while files of an import are being sent | OK | OK | OK | OK | OK | OK |
| Worlds, backups, users, `.env`, custom language, and automations kept | OK | OK | OK | OK | OK | OK |
| All 43 pages answer 200, and the former scheduler URL answers 404 | OK | OK | OK | OK | OK | OK |
| A folder and an archive that had stopped partway continue with the rest | OK | OK | OK | OK | OK | OK |
| File manager upload and deletion of a server with its files | OK | OK | OK | OK | OK | OK |
| Code + DB rollback restores the former schema and data, and is recorded in the audit log | OK | OK | OK | OK | OK | OK |
| Manual ZIP update | OK | OK | OK | OK | OK | OK |
| No errors in the application logs | OK | OK | OK | OK | OK | OK |
| Code-only rollback, then update again | OK | Not run | Not run | Not run | Not run | Not run |

---

## 3. Unverified Items

- `[Unverified: Docker image build, reason: no access to a Docker daemon, how to verify: Docker Build job of GitHub Actions]`
- `[Unverified: real Windows and Android Termux, reason: only Wine was available, how to verify: Windows CI jobs and a Termux device]`
- `[Unverified: phones, Firefox, and Safari, reason: no devices, how to verify: send a few files in each of them]`
- `[Unverified: release.yml on tag v0.0.14, reason: the maintainer pushes the tag, how to verify: Actions and the published assets]`
