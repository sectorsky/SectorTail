# SectorTail v0.0.15 Release Checklist

**Language / 言語**: **English** | [日本語](RELEASE_CHECKLIST.ja.md)

**v0.0.15 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Rules

`[Automated]` items must pass after the final edit. `[Human]` items stay open until a person completes them on GitHub or real hardware.

---

## 2. Gate 1 — Code and Tests

- [x] `[Automated]` `version=0.0.15` is synchronized with every derived file (`check_app_info_sync.py`).
- [x] `[Automated]` `pytest` passes on Python 3.11, 3.12, and 3.13 (**1423** tests each).
- [x] `[Automated]` Frontend checks and build pass on Node.js 20.18 and 22 (Vitest **325** tests).
- [x] `[Automated]` Playwright E2E passes (**15** tests).
- [x] `[Automated]` `pip-audit` and `npm audit --audit-level=high` pass.

---

## 3. Gate 2 — Update and Packaging

- [x] `[Automated]` `v0.0.14`, `v0.0.13`, `v0.0.12`, `v0.0.11`, `v0.0.10`, `v0.0.9`, and `v0.0.8` update online, roll back with code + DB, and update again from the ZIP.
- [x] `[Automated]` `SectorTail-v0.0.15.zip` contains all **43** pages, and the extracted archive builds on its own.

---

## 4. Gate 3 — Documentation

- [x] `[Automated]` `CHANGELOG`, `README` with its five screens, guides, and the six release document pairs are updated in both languages.
- [x] `[Automated]` All static audits pass, including `--check-git-diff origin/main`.

---

## 5. Gate 4 — GitHub and After Release

- [ ] `[Human]` Push `dev`, open the PR to `main`, and confirm that `CI gate` is green, including Windows and the Docker build.
- [ ] `[Human]` Merge without deleting `dev`, then create and push tag `v0.0.15` on `main`.
- [ ] `[Human]` Confirm that [`release.yml`](../../../.github/workflows/release.yml) published five assets, edit the release notes, and keep **Set as the latest release** on.
- [ ] `[Human]` Before updating a real `v0.0.14` installation, check `METRICS_RETENTION_DAYS` in its `.env`. Then update from `/admin/update` and change a setting under Shared settings.
