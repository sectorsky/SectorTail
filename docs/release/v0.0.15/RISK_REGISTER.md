# SectorTail v0.0.15 Risk Register

**Language / 言語**: **English** | [日本語](RISK_REGISTER.ja.md)

**v0.0.15 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Risk Summary

| ID | Risk | Severity | Mitigation | Status |
|---|---|---|---|---|
| **R-15-01** | A stolen session weakens protection through the new screens | High | Settings that guard startup, sign-in, and updates stay in `.env`. Others that widen exposure need an administrator who confirms their identity | Mitigated, tested |
| **R-15-02** | A wrong or damaged stored value prevents startup | High | Ranges are checked on saving. Unusable stored values are ignored at startup, and the value from `.env` applies | Mitigated, tested |
| **R-15-03** | Records are deleted after the update because `METRICS_RETENTION_DAYS` takes effect | Medium | `CHANGELOG`, guides, and release notes ask to check the number first. The usual value of 30 changes nothing | Documented |
| **R-15-04** | API keys are disclosed | High | Keys are encrypted at rest, masked in answers, and kept out of logs and audit records | Mitigated, tested |
| **R-15-05** | SFTP is opened to the internet by accident | Medium | It stays off and local by default, needs re-authentication, and the screen explains what the wider choice means | Mitigated |
| **R-15-06** | A lowered upload size interrupts running transfers | Low | Transfers continue with the size they began with | Mitigated, tested |
| **R-15-07** | Settings changed in the app are lost when returning to `v0.0.14` or earlier | Low | Guides and release notes ask to write needed values to `.env` first. After a code-only rollback, the saved values apply again after the next update | Documented |
| **R-15-08** | Unfixed `Pillow` `CVE-2026-137940` | Low | SectorTail never uses `PIL.ImageMath`; the `pip-audit` exemption stays until a fix is released | Tracked |
| **R-15-09** | Direct update from `v0.0.1`–`v0.0.7` loses pages | High | One-time CLI, installer, or Docker upgrade is documented | Documented |

---

## 2. Rollback

- **Native**: Write settings changed in the app to `.env` if you still need them, then restore code + DB from `/admin/update`, or run `bash rollback.sh` (`rollback.bat` on Windows).
- **Docker**: Restore a database backup taken before the update, then rebuild from tag `v0.0.14`.
- **After publishing**: Do not replace assets. Remove the **Latest** label if a serious defect is found, and publish a new patch version.
