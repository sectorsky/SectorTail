# SectorTail v0.0.14 Risk Register

**Language / 言語**: **English** | [日本語](RISK_REGISTER.ja.md)

**v0.0.14 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Risk Summary

| ID | Risk | Severity | Mitigation | Status |
|---|---|---|---|---|
| **R-14-01** | An upload damages or loses files that were already there | High | Files are put in place only after everything has arrived. The originals are set aside and put back after a failure | Mitigated, tested |
| **R-14-02** | Replacing world files of a running server damages the world | High | The user is asked whether to stop the server first | Mitigated, tested |
| **R-14-03** | An update on an offline host fails because packages changed | Medium | Guides and release notes ask to prepare the pip and npm caches. A failed update returns to the former version by itself | Documented |
| **R-14-04** | After returning to `v0.0.13`, uploads and archives that stopped partway cannot continue | Low | Guides and release notes ask to finish or cancel them first | Documented |
| **R-14-05** | Files of a deleted server stay on the drive | Medium | The deletion goes on after a restart, and a notification names the place of files that cannot be deleted | Mitigated, tested |
| **R-14-06** | Deleting in the background removes the wrong folder | High | Only the folder of the deleted server is moved and deleted. A folder that contains all servers is refused, and links are not followed | Mitigated, tested |
| **R-14-07** | Bookmarks of the former scheduler URLs lead to 404 | Low | `CHANGELOG`, guides, and release notes name the new URLs | Documented |
| **R-14-08** | Unfixed `Pillow` `CVE-2026-137940` | Low | SectorTail never uses `PIL.ImageMath`; the `pip-audit` exemption stays until a fix is released | Tracked |
| **R-14-09** | Direct update from `v0.0.1`–`v0.0.7` loses pages | High | One-time CLI, installer, or Docker upgrade is documented | Documented |

---

## 2. Rollback

- **Native**: Finish or cancel uploads and imports, then restore code + DB from `/admin/update`, or run `bash rollback.sh` (`rollback.bat` on Windows).
- **Docker**: Finish or cancel uploads and imports, restore a database backup taken before the update, then rebuild from tag `v0.0.13`.
- **After publishing**: Do not replace assets. Remove the **Latest** label if a serious defect is found, and publish a new patch version.
