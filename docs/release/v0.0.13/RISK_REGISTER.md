# SectorTail v0.0.13 Risk Register

**Language / 言語**: **English** | [日本語](RISK_REGISTER.ja.md)

**v0.0.13 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Risk Summary

| ID | Risk | Severity | Mitigation | Status |
|---|---|---|---|---|
| **R-13-01** | A very large import blocks other work or exhausts memory | High | The list is kept outside the main database, requests have a size limit, and files are never loaded as a whole | Mitigated, tested |
| **R-13-02** | An import loses files without anyone noticing | High | It cannot be completed while a file is missing. Files are left out only by the user's choice, which is recorded in the audit log | Mitigated, tested |
| **R-13-03** | Imports started before the update are lost | Medium | The first start converts them, and choosing the same folder again sends only the rest | Mitigated, tested |
| **R-13-04** | After returning to `v0.0.12`, partly sent data stays in `servers/.import-staging` and is listed as an unregistered folder | Low | `CHANGELOG`, guides, and release notes ask to finish or cancel imports first | Documented |
| **R-13-05** | The drive fills up during an import | Medium | Free space on the servers volume is checked before the start, when resuming, and with every request | Mitigated, tested |
| **R-13-06** | CI reuses a result that does not match the files | High | Reuse needs an identical Git tree and a complete push run from the last hour. Security audits always run | Mitigated, tested |
| **R-13-07** | Unfixed `Pillow` `CVE-2026-137940` | Low | SectorTail never uses `PIL.ImageMath`; the `pip-audit` exemption stays until a fix is released | Tracked |
| **R-13-08** | Direct update from `v0.0.1`–`v0.0.7` loses pages | High | One-time CLI, installer, or Docker upgrade is documented | Documented |

---

## 2. Rollback

- **Native**: Finish or cancel imports, then restore code + DB from `/admin/update`, or run `bash rollback.sh` (`rollback.bat` on Windows).
- **Docker**: Finish or cancel imports, restore a database backup taken before the update, then rebuild from tag `v0.0.12`.
- **After publishing**: Do not replace assets. Remove the **Latest** label if a serious defect is found, and publish a new patch version.
