# SectorTail v0.0.13 Audit Evidence

**Language / 言語**: **English** | [日本語](AUDIT_EVIDENCE.ja.md)

**v0.0.13 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Scope

All results were observed on 2026-12-26 on Linux, in clean copies of the `v0.0.13` candidate. Items that could not be run are listed in Section 3.

---

## 2. Observed Results

| Check | Result |
|---|---|
| `check_app_info_sync.py` | OK, `version=0.0.13` |
| `ruff check backend scripts .github/scripts` | `All checks passed!` |
| `pytest` on Python `3.11.17` / `3.12.16` / `3.13.16` | `1300 passed` each |
| Import tests with a clock that moves in steps of 15.6 ms, as on Windows | `139 passed` |
| Import and SFTP isolation tests with the Windows build of Python `3.13.17`, run under Wine 11 | `143 passed` |
| `pip-audit` (both requirement files) | No known vulnerabilities, `1 ignored` (`CVE-2026-137940`) |
| `npm ci` and `npm audit --audit-level=high` | Exit code `0` |
| `tsc`, ESLint, Vitest, `next build`, license check on Node.js `20.18.3` / `22.24.0` | Exit code `0`, Vitest `282 passed` |
| Playwright E2E | `14 passed` |
| `check_config`, `check_comments --strict`, `check_spdx`, `check_i18n`, `check_design` | OK (`7791` keys per language) |
| `check_docs_sync.py --strict --require-full-tree` and `--check-git-diff origin/main` | OK, `114` document pairs |
| Release archive | `1086` files, `43` pages, no development files; the extracted archive builds every route |
| Frontend stage of the `Dockerfile` | The files it copies build on their own with `next build` |
| SBOM and checksums | CycloneDX 1.6 for Python and Node.js, `sha256sum -c` OK |
| Compose | `docker compose config --quiet` OK |

### Large Imports

Measured with a production build, opened in Chrome over plain HTTP on a LAN address. The browser and SectorTail ran on the same computer.

| Item | 100,004 files (9.3 GB) | One 20 GB file |
|---|---|---|
| Time until everything was sent | 83 seconds | 125 seconds |
| Health checks during the transfer | 182 of 182 succeeded, at most 0.74 seconds | 284 of 284 succeeded, at most 0.15 seconds |
| Highest memory of the browser tab / backend | 599 MB / 279 MB | 305 MB / 248 MB |
| Content compared with the source | All files identical | Size identical |

A server restart, a lost connection, pausing, an unreadable file, several JAR files, and cancelling were also tried in the browser.

### Update Rehearsal

The published archives of `v0.0.12`, `v0.0.11`, `v0.0.10`, `v0.0.9`, and `v0.0.8` were installed in isolation, ran under their own production supervisor, and used their own updater against a local release server. After the last code change, the rehearsal from `v0.0.12` was repeated in full with the final archive.

| Step | `v0.0.12` | `v0.0.11` | `v0.0.10` | `v0.0.9` | `v0.0.8` |
|---|---|---|---|---|---|
| Online update detected, checksum verified, and applied | OK | OK | OK | OK | OK |
| Update refused while an import is receiving files | OK | OK | OK | OK | OK |
| Worlds, backups, users, `.env`, custom language, and automations preserved | OK | OK | OK | OK | OK |
| All 43 pages return 200 | OK | OK | OK | OK | OK |
| Import left unfinished by the earlier version completed by sending only the rest | OK | OK | OK | OK | OK |
| Code + DB rollback restores the former schema and data, and is recorded in the audit log | OK | OK | OK | OK | OK |
| Manual ZIP update | OK | OK | OK | OK | OK |
| No errors in the application logs | OK | OK | OK | OK | OK |
| Code-only rollback, then update again | OK | Not run | Not run | Not run | Not run |

---

## 3. Not Verified

- `[Unverified: Docker image build, reason: no access to a Docker daemon here, how to verify: Docker Build job in GitHub Actions]`
- `[Unverified: Windows itself and Android Termux, reason: only part of the tests could be run under Wine, how to verify: Windows CI jobs and a Termux device]`
- `[Unverified: phones, Firefox, Safari, and the folder picker of the operating system, reason: no devices, or it cannot be automated, how to verify: import a small folder on each of them]`
- `[Unverified: a transfer of 100 GB, reason: not enough free space for a test on this computer, how to verify: import such a folder in a staging environment]`
- `[Unverified: release.yml on tag v0.0.13, reason: the tag is pushed by the maintainer, how to verify: Actions and the published assets]`
