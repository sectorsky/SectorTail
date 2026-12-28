# SectorTail v0.0.15 Final Release Audit

**Language / 言語**: **English** | [日本語](FINAL_RELEASE_AUDIT.ja.md)

**v0.0.15 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Decision

**`READY FOR COMMIT, PR, TAG & GITHUB RELEASE`**, provided that `CI gate` passes on `dev` and the PR, including Windows and the Docker build.

- **Tests**: All local gates pass. See the [Audit Evidence](AUDIT_EVIDENCE.md).
- **Updates**: `v0.0.8`–`v0.0.14` update directly from `/admin/update`, and a code + DB rollback restores the former state. `v0.0.1`–`v0.0.7` need a one-time CLI, installer, or Docker upgrade.

---

## 2. Audit by Area

| Area | Result | Basis |
|---|---|---|
| Settings changed in the app | **PASS** | Tests, E2E, and a running installation across restarts |
| Protection of sensitive settings | **PASS** | Tests for roles, re-authentication, encryption, masking, and audit records |
| Settings that stay in `.env` | **PASS** | Classification of every setting, enforced by `check_config.py` |
| Repaired settings and defects | **PASS** | Tests for retention, log settings, world archives, and the forwarded port |
| Screens in both themes, both languages, and phone width | **PASS** | Component tests, E2E, and screens opened in a browser |
| Updates | **PASS** | Tests and rehearsals from `v0.0.8`, `v0.0.9`, `v0.0.10`, `v0.0.11`, `v0.0.12`, `v0.0.13`, and `v0.0.14` |
| Dependencies and licenses | **PASS** | No package changes, `pip-audit`, `npm audit`, and license check |
| Packaging and documentation | **PASS** | Archive dry run, extracted build, and static audits |

---

## 3. Open Items

- `[Unverified: Docker image build, Windows, Termux, phones, Firefox, Safari, and release.yml on tag v0.0.15, reason: not available in this environment, how to verify: GitHub Actions and staging, as listed in the Audit Evidence]`
