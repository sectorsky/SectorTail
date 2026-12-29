# SectorTail v0.0.16 Risk Register

**Language / 言語**: **English** | [日本語](RISK_REGISTER.ja.md)

**v0.0.16 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Risks

| ID | Risk | Severity | Mitigation | Status |
|---|---|---|---|---|
| **R-16-01** | A backup kept only elsewhere is lost or damaged | High | The local file is deleted only after the size, and a hash where the service returns one, has been checked. Reading back is available, and a backup that could not be sent is held locally | Mitigated, tested |
| **R-16-02** | A cloud service or NAS behaves differently from the simulated one | High | Transfers are tested against simulated services. The release notes ask users to save and restore once before relying on "Elsewhere only" | Open until checked with real accounts |
| **R-16-03** | A restore from elsewhere is cut short and mixes old and new files | High | Files are fetched and checked first. After an interrupted direct restore, the server does not start until it is restored again or allowed | Mitigated, tested |
| **R-16-04** | Writing directly pauses world saving for too long | Medium | A limit of 15 minutes, which can be changed. Saving is always resumed, and Bedrock must be stopped | Mitigated, tested |
| **R-16-05** | Kept connection details expose credentials | High | Encrypted, never returned by the API, removed when no longer needed, and deletable at once | Mitigated, tested |
| **R-16-06** | A start waits although another app uses the port | Low | Only ports with nothing but closing connections are waited for, for at most 125 seconds. Otherwise the former limits apply | Mitigated, tested |
| **R-16-07** | After returning to `v0.0.15` or earlier, backups that exist only elsewhere cannot be restored | Medium | The guide and release notes ask users to download what they need first. After updating again, all backups can be used | Documented, tested |
| **R-16-08** | Unfixed `Pillow` `CVE-2026-137940` | Low | The affected `PIL.ImageMath` is not used. The `pip-audit` exemption stays until a fixed version is released | Tracked |
| **R-16-09** | Updating directly from `v0.0.1`–`v0.0.7` loses pages | High | A one-time CLI, installer, or Docker upgrade is documented | Documented |

---

## 2. Rollback

- **Native**: Download backups that exist only elsewhere and finish interrupted restores. Then restore code + DB from `/admin/update`, or run `bash rollback.sh` (`rollback.bat` on Windows).
- **Docker**: Restore the database backup taken before the update, then rebuild from tag `v0.0.15`.
- **After publishing**: Assets are not replaced. If a serious defect is found, remove the **Latest** mark and publish a new patch version.
