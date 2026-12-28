# SectorTail v0.0.14 Final Release Audit

**Language / 言語**: **English** | [日本語](FINAL_RELEASE_AUDIT.ja.md)

**v0.0.14 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Decision

**`READY FOR COMMIT, PR, TAG & GITHUB RELEASE`**, provided that `CI gate` passes on `dev` and the PR, including Windows and the Docker build.

- **Tests**: All local gates pass. See the [Audit Evidence](AUDIT_EVIDENCE.md).
- **Updates**: `v0.0.8`–`v0.0.13` update directly from `/admin/update`, and a code + DB rollback restores the former state. `v0.0.1`–`v0.0.7` need a one-time CLI, installer, or Docker upgrade.

---

## 2. Audit by Area

| Area | Result | Basis |
|---|---|---|
| Uploads in the file manager | **PASS** | Tests, E2E, and uploads of 300,000 files and of single files up to 300 GB |
| Safety of files already there | **PASS** | Tests for placement, undo, restarts, and running servers |
| Imports | **PASS** | Tests for failures, restarts, and continued archives, and imports of 50,000 files |
| Deleting servers and restarting groups | **PASS** | Tests with real processes, and a server with 300,000 files deleted in a browser |
| Paths, links, and permissions | **PASS** | Tests for paths that lead outside, links, launch files, and SFTP on Windows |
| Screens in both themes, both languages, and phone width | **PASS** | Component tests, E2E, and screens opened in a browser |
| Updates | **PASS** | Tests and rehearsals from `v0.0.8`, `v0.0.9`, `v0.0.10`, `v0.0.11`, `v0.0.12`, and `v0.0.13` |
| Dependencies and licenses | **PASS** | `pip-audit`, `npm audit`, and license check after the package updates |
| Packaging and documentation | **PASS** | Archive dry run, extracted build, and static audits |

---

## 3. Open Items

- `[Unverified: Docker image build, Windows, Termux, phones, Firefox, Safari, and release.yml on tag v0.0.14, reason: not available in this environment, how to verify: GitHub Actions and staging, as listed in the Audit Evidence]`
