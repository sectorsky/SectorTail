# SectorTail v0.0.16 Audit Evidence

**Language / 言語**: **English** | [日本語](AUDIT_EVIDENCE.ja.md)

**v0.0.16 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Scope

All results were observed on 2026-12-29 on Linux, in clean copies of the `v0.0.16` candidate. Items that could not be run are listed in Section 3.

---

## 2. Observed Results

| Check | Result |
|---|---|
| `check_app_info_sync.py` | OK, `version=0.0.16` |
| `ruff check backend scripts .github/scripts` | `All checks passed!` |
| `pytest` on Python 3.11 / 3.12 / 3.13 | `1727 passed`, `1 skipped` each |
| `pytest` with the Windows build of Python 3.12, run under Wine | `1700 passed`, `25 skipped`. The other 3 need Git or Node.js, which are not available there |
| `pip-audit` (both requirement files) | No known vulnerabilities, `1 ignored` (`CVE-2026-137940`) |
| `npm ci` and `npm audit --audit-level=high` | Exit code `0` |
| `tsc`, ESLint, Vitest, `next build`, license check on Node.js `20.18.3` / `22.24.0` | Exit code `0`, Vitest `334 passed` |
| Playwright E2E | `16 passed` |
| `check_config`, `check_comments --strict`, `check_spdx`, `check_i18n`, `check_design` | OK (`8117` keys per language) |
| `check_docs_sync.py --strict --require-full-tree` and `--check-git-diff origin/main` | OK, `132` document pairs |
| Release archive | `1136` files, `43` pages, no development files. The extracted archive builds every route on its own |
| Frontend stage of the `Dockerfile` | `next build` succeeds with only the files it copies |
| SBOM and checksums | CycloneDX 1.6 for Python and Node.js, `sha256sum -c` OK |
| Compose | `docker compose config --quiet` OK |

### Group Restart

A scheduled restart of two real processes was run before and after the fix. The second one leaves closing connections on its port, which Linux keeps for 60 seconds.

| Code | Result |
|---|---|
| Before the fix | The first server starts, the second fails with `port_in_use` |
| `v0.0.16` | Both start, the second once its port is free |
| Port used by another program | Still reported as `port_in_use` |

### Old and New Code on the Same Data

| Step | Result |
|---|---|
| `v0.0.16` on data of `v0.0.15` | Settings and history unchanged. Old backups restored from the local file and from the destination |
| Backup written directly, only elsewhere | Nothing left locally |
| Code-only rollback to `v0.0.15` | All backups listed. "Elsewhere only" keeps a local copy too, as documented |
| Updated again | The backup that exists only elsewhere is restored |

### Update Rehearsal

The published archives of `v0.0.15`, `v0.0.14`, `v0.0.13`, `v0.0.12`, `v0.0.11`, `v0.0.10`, `v0.0.9`, and `v0.0.8` were installed separately and started with their own production supervisor. Each was updated by its own updater from a local release server.

| Step | `v0.0.15` | `v0.0.14` | `v0.0.13` | `v0.0.12` | `v0.0.11` | `v0.0.10` | `v0.0.9` | `v0.0.8` |
|---|---|---|---|---|---|---|---|---|
| Online update found, checksum verified, and applied | OK | OK | OK | OK | OK | OK | OK | OK |
| Update refused while files of an import are being sent | OK | OK | OK | OK | OK | OK | OK | OK |
| Worlds, backups, users, `.env`, custom language, and automations kept | OK | OK | OK | OK | OK | OK | OK | OK |
| Backup columns and table added, and a new backup saved locally | OK | OK | OK | OK | OK | OK | OK | OK |
| All 43 pages answer 200 | OK | OK | OK | OK | OK | OK | OK | OK |
| A folder and an archive that had stopped partway continue with the rest | OK | OK | OK | OK | OK | OK | OK | OK |
| Settings changed in the app still apply after a restart | OK | OK | OK | OK | OK | OK | OK | OK |
| Code + DB rollback restores the former schema and data, and is recorded in the audit log | OK | OK | OK | OK | OK | OK | OK | OK |
| Manual ZIP update | OK | OK | OK | OK | OK | OK | OK | OK |
| No errors in the application logs | OK | OK | OK | OK | OK | OK | OK | OK |
| Code-only rollback, then update again | OK | Not run | Not run | Not run | Not run | Not run | Not run | Not run |

Updating from `v0.0.14` and `v0.0.15` skipped the installation of Python and Node.js packages, because their definitions are unchanged. After the rehearsal, only these release documents changed, and they are not part of the archive.

---

## 3. Unverified Items

- `[Unverified: Docker image build, reason: no access to a Docker daemon, how to verify: Docker Build job of GitHub Actions]`
- `[Unverified: real Windows and Android Termux, reason: only Wine was available, how to verify: Windows CI jobs and a Termux device]`
- `[Unverified: Google Drive, OneDrive, Dropbox, S3, and a NAS, reason: no accounts or devices, only simulated services, how to verify: save and restore one backup with each destination in use]`
- `[Unverified: group restart with a real Bedrock server, reason: the running installation was not touched, how to verify: scheduled group restart after the update]`
- `[Unverified: phones, Firefox, and Safari, reason: no devices, how to verify: open the backup settings in each of them]`
- `[Unverified: release.yml on tag v0.0.16, reason: the maintainer pushes the tag, how to verify: Actions and the published assets]`
