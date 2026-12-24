# SectorTail v0.0.12 Risk Register

**Language / 言語**: **English** | [日本語](RISK_REGISTER.ja.md)

**v0.0.12 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Risk Summary

| ID | Risk | Severity | Mitigation | Status |
|---|---|---|---|---|
| **R-12-01** | People cannot find a feature after the pages were rearranged | Medium | URLs are unchanged, former names work in the Ctrl+K search, and the User Guide lists old and new names | Mitigated, tested |
| **R-12-02** | A group operation competes with another operation on the same server | High | One operation at a time per server, and an update cancels group operations first | Mitigated, tested |
| **R-12-03** | One server of a group fails, and the rest keep starting | Medium | The operation stops, shows the reason, and can continue from that server | Mitigated, tested |
| **R-12-04** | After a code-only rollback, automations of a group run as global ones and fail, and automations based on play time do not run | Medium | `CHANGELOG`, guides, and release notes ask for code + DB | Documented |
| **R-12-05** | The home IP address is sent to or shown to others | Medium | Asked only when the router cannot tell, only at two fixed services, never stored or logged, and covered on screen; can be turned off | Mitigated, tested |
| **R-12-06** | A power cut right after playing prevents a backup | Medium | The next start makes the missing backup | Mitigated, tested |
| **R-12-07** | Unfixed `Pillow` `CVE-2026-137940` | Low | SectorTail never uses `PIL.ImageMath`; the `pip-audit` exemption stays until a fix is released | Tracked |
| **R-12-08** | Direct update from `v0.0.1`–`v0.0.7` loses pages | High | One-time CLI, installer, or Docker upgrade is documented | Documented |

---

## 2. Rollback

- **Native**: Restore code + DB from `/admin/update`, or run `bash rollback.sh` (`rollback.bat` on Windows).
- **Docker**: Restore a database backup taken before the update, then rebuild from tag `v0.0.11`.
- **After publishing**: Do not replace assets. Remove the **Latest** label if a serious defect is found, and publish a new patch version.
