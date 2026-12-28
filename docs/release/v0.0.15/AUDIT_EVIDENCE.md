# SectorTail v0.0.15 Audit Evidence

**Language / 言語**: **English** | [日本語](AUDIT_EVIDENCE.ja.md)

**v0.0.15 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Scope

All results were observed on 2026-12-28 on Linux, in clean copies of the `v0.0.15` candidate. Items that could not be run are listed in Section 3.

---

## 2. Observed Results

| Check | Result |
|---|---|
| `check_app_info_sync.py` | OK, `version=0.0.15` |
| `ruff check backend scripts .github/scripts` | `All checks passed!` |
| `pytest` on Python 3.11 / 3.12 / 3.13 | `1423 passed` each |
| `pytest` with the Windows build of Python 3.13, run under Wine | `1403 passed`, `17 skipped`. The other 3 need Git or Node.js, which are not available there |
| `pip-audit` (both requirement files) | No known vulnerabilities, `1 ignored` (`CVE-2026-137940`) |
| `npm ci` and `npm audit --audit-level=high` | Exit code `0` |
| `tsc`, ESLint, Vitest, `next build`, license check on Node.js `20.18.3` / `22.22.0` | Exit code `0`, Vitest `325 passed` |
| Playwright E2E | `15 passed` |
| `check_config`, `check_comments --strict`, `check_spdx`, `check_i18n`, `check_design` | OK (`7968` keys per language) |
| `check_docs_sync.py --strict --require-full-tree` and `--check-git-diff origin/main` | OK, `126` document pairs |
| Release archive | `1111` files, `43` pages, no development files. The extracted archive builds every route on its own |
| Frontend stage of the `Dockerfile` | `next build` succeeds with only the files it copies |
| SBOM and checksums | CycloneDX 1.6 for Python and Node.js, `sha256sum -c` OK |
| Compose | `docker compose config --quiet` OK |

### Settings in a Running Installation

Observed with a production build before the version was raised. Later changes concerned only how values and the search box are displayed, tests, checks, and documents.

| Case | Result |
|---|---|
| SFTP turned on and its port changed | Real connections succeed on the new port, and the old port refuses them |
| SFTP port that another program uses | The value is saved, SFTP reports the reason, and a free port repairs it |
| Protected setting without confirming the identity | Answered with `403`, nothing saved |
| Restart of SectorTail | Changed settings, the encrypted key, and the log level still apply |
| Key searched for in logs, audit records, and the database file | Not found |
| Phone, tablet, and desktop widths in both themes | No overflow, and no errors in the browser |

### Update Rehearsal

The published archives of `v0.0.14`, `v0.0.13`, `v0.0.12`, `v0.0.11`, `v0.0.10`, `v0.0.9`, and `v0.0.8` were installed separately and started with their own production supervisor. Each was updated by its own updater from a local release server. `.env` still contained the retired settings and `METRICS_RETENTION_DAYS=45`.

| Step | `v0.0.14` | `v0.0.13` | `v0.0.12` | `v0.0.11` | `v0.0.10` | `v0.0.9` | `v0.0.8` |
|---|---|---|---|---|---|---|---|
| Online update found, checksum verified, and applied | OK | OK | OK | OK | OK | OK | OK |
| Update refused while files of an import are being sent | OK | OK | OK | OK | OK | OK | OK |
| Worlds, backups, users, `.env`, custom language, and automations kept | OK | OK | OK | OK | OK | OK | OK |
| All 43 pages answer 200 | OK | OK | OK | OK | OK | OK | OK |
| A folder and an archive that had stopped partway continue with the rest | OK | OK | OK | OK | OK | OK | OK |
| Number of backups saved in the old version kept, and `METRICS_RETENTION_DAYS` from `.env` applied | OK | OK | OK | OK | OK | OK | OK |
| Settings changed in the app after the update still apply after a restart, with keys encrypted | OK | OK | OK | OK | OK | OK | OK |
| World archive imported | OK | OK | OK | OK | OK | OK | OK |
| Code + DB rollback restores the former schema and data, and is recorded in the audit log | OK | OK | OK | OK | OK | OK | OK |
| Manual ZIP update | OK | OK | OK | OK | OK | OK | OK |
| No errors in the application logs | OK | OK | OK | OK | OK | OK | OK |
| Code-only rollback, then update again, with the settings changed in the app applying again | OK | Not run | Not run | Not run | Not run | Not run | Not run |

The updates from `v0.0.14` skipped the installation of Python and Node.js packages, because their definitions are unchanged. After the rehearsal, only one note on rollback in the update guide was reworded.

The whole backend suite was also run twice with artificial delays, once around commits and threads and once before notifications, to find tests that depend on a fast machine: `1423 passed` each.

---

## 3. Unverified Items

- `[Unverified: Docker image build, reason: no access to a Docker daemon, how to verify: Docker Build job of GitHub Actions]`
- `[Unverified: real Windows and Android Termux, reason: only Wine was available, how to verify: Windows CI jobs and a Termux device]`
- `[Unverified: phones, Firefox, and Safari, reason: no devices, how to verify: change a setting in each of them]`
- `[Unverified: release.yml on tag v0.0.15, reason: the maintainer pushes the tag, how to verify: Actions and the published assets]`
