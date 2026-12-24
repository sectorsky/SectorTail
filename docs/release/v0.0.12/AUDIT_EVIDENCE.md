# SectorTail v0.0.12 Audit Evidence

**Language / 言語**: **English** | [日本語](AUDIT_EVIDENCE.ja.md)

**v0.0.12 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Scope

All results were observed on 2026-12-25 in clean clones of the `v0.0.12` candidate on Linux. Items that could not be run are listed in Section 3.

---

## 2. Observed Results

| Check | Result |
|---|---|
| `check_app_info_sync.py` | OK, `version=0.0.12` |
| `ruff check backend scripts` | `All checks passed!` |
| `pytest` on Python `3.11.17` / `3.12.16` / `3.13.16` | `1256 passed` each |
| `pytest` with a clock that moves in steps of 15.6 ms, as on Windows | `1256 passed` |
| `pip-audit` (both requirement files) | No known vulnerabilities, `1 ignored` (`CVE-2026-137940`) |
| `npm ci` and `npm audit --audit-level=high` | Exit code `0` |
| `tsc`, ESLint, Vitest, `next build`, license check on Node.js `20.18.3` / `22.24.0` | Exit code `0`, Vitest `261 passed` |
| Playwright E2E | `13 passed` |
| `check_config`, `check_comments --strict`, `check_spdx`, `check_i18n`, `check_design` | OK (`7740` keys per language) |
| `check_docs_sync.py --strict --require-full-tree` and `--check-git-diff origin/main` | OK, `108` document pairs |
| Release archive | `1072` files, `43` pages, no development files; the extracted archive builds every route |
| Frontend stage of the `Dockerfile` | The files it copies build on their own with `npm ci` and `next build` |
| SBOM and checksums | CycloneDX 1.6 for Python and Node.js, `sha256sum -c` OK |
| Shell syntax and Compose | `bash -n` on `12` scripts and `docker compose config --quiet` OK |

### Update Rehearsal

The published archives of `v0.0.11`, `v0.0.10`, `v0.0.9`, and `v0.0.8` were installed in isolation, ran under their own production supervisor, and used their own updater against a local release server.

| Step | `v0.0.11` | `v0.0.10` | `v0.0.9` | `v0.0.8` |
|---|---|---|---|---|
| Online update detected, checksum verified, and applied | OK | OK | OK | OK |
| Worlds, backups, users, settings, and automations preserved | OK | OK | OK | OK |
| New table and columns added; all pages return 200 | OK | OK | OK | OK |
| Code + DB rollback restores the former schema and data, and is recorded in the audit log and notifications | OK | OK | OK | OK |
| Manual ZIP update | OK | OK | OK | OK |
| Server group and its automation created after the update | OK | OK | OK | OK |
| No errors in the application logs | OK | OK | OK | OK |
| Code-only rollback, then update again | OK | OK | Not run | Not run |

---

## 3. Not Verified

- `[Unverified: Docker image build, reason: no access to a Docker daemon here, how to verify: security-and-container job in GitHub Actions]`
- `[Unverified: Windows and Android Termux, reason: Linux environment only, how to verify: Windows CI jobs and a Termux device]`
- `[Unverified: live Minecraft servers, routers, and Discord delivery, reason: no servers, devices, or tokens, how to verify: staging environment]`
- `[Unverified: release.yml on tag v0.0.12, reason: the tag is pushed by the maintainer, how to verify: Actions and the published assets]`
