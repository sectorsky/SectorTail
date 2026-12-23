# SectorTail v0.0.10 Risk Register

**Language / 言語**: **English** | [日本語](RISK_REGISTER.ja.md)

**v0.0.10 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Risk Summary

| ID | Risk | Severity | Mitigation | Status |
|---|---|---|---|---|
| **R-10-01** | Scheduler data is lost or changed during migration | High | One transaction, row count checks, and startup stops with the old data intact on failure | Mitigated, tested |
| **R-10-02** | Stale development types break the build during an update | High | Production builds remove them first | Mitigated, tested |
| **R-10-03** | Code-only rollback to `v0.0.9` shows no schedules | Medium | Guides and release notes require code + DB | Documented |
| **R-10-04** | External tools still call `/api/scheduler` | Medium | Listed as removed in `CHANGELOG` and release notes | Documented |
| **R-10-05** | Unfixed `Pillow` `CVE-2026-137940` | Low | SectorTail never uses `PIL.ImageMath`; the `pip-audit` exemption stays until a fix is released | Tracked |
| **R-10-06** | Direct update from `v0.0.1`–`v0.0.7` loses pages | High | One-time CLI, installer, or Docker upgrade is documented | Documented |

---

## 2. Rollback

- **Native**: Restore code + DB from `/admin/update`, or run `bash rollback.sh` (`rollback.bat` on Windows).
- **Docker**: Restore a database backup taken before the update, then rebuild from tag `v0.0.9`.
- **After publishing**: Do not replace assets. Remove the **Latest** label if a serious defect is found, and publish a new patch version.
