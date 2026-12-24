# SectorTail v0.0.11 Risk Register

**Language / 言語**: **English** | [日本語](RISK_REGISTER.ja.md)

**v0.0.11 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Risk Summary

| ID | Risk | Severity | Mitigation | Status |
|---|---|---|---|---|
| **R-11-01** | An automated reset destroys a world or erases the wrong folder | High | Verified backup first, reversible moves, and refusal when the layout is unclear | Mitigated, tested |
| **R-11-02** | SectorTail stops in the middle of a reset | High | The next start undoes or completes it before any server starts | Mitigated, tested |
| **R-11-03** | Backups to another server's folder stop after the update | Medium | `CHANGELOG`, guides, and release notes ask users to review destinations | Documented |
| **R-11-04** | Delegations that combined several rules are refused | Medium | `CHANGELOG`, guides, and release notes ask users to merge the rules | Documented |
| **R-11-05** | A blocked server does not start automatically | Medium | The reason appears on the server page and in notifications; a manual start is always possible | Mitigated, tested |
| **R-11-06** | After a code-only rollback to `v0.0.10`, resets do nothing but are recorded as successful | Medium | Guides and release notes ask for code + DB | Documented |
| **R-11-07** | Unfixed `Pillow` `CVE-2026-137940` | Low | SectorTail never uses `PIL.ImageMath`; the `pip-audit` exemption stays until a fix is released | Tracked |
| **R-11-08** | Direct update from `v0.0.1`–`v0.0.7` loses pages | High | One-time CLI, installer, or Docker upgrade is documented | Documented |

---

## 2. Rollback

- **Native**: Cancel world reset reservations, then restore code + DB from `/admin/update`, or run `bash rollback.sh` (`rollback.bat` on Windows).
- **Docker**: Restore a database backup taken before the update, then rebuild from tag `v0.0.10`.
- **After publishing**: Do not replace assets. Remove the **Latest** label if a serious defect is found, and publish a new patch version.
