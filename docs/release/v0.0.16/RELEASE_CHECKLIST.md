# SectorTail v0.0.16 Release Checklist

**Language / 言語**: **English** | [日本語](RELEASE_CHECKLIST.ja.md)

**v0.0.16 release documents**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Sign-Off Rules

`[Automated]` items must pass after the final edit. `[Human]` items stay open until the work on GitHub or on real devices is done.

---

## 2. Gate 1 — Code and Tests

- [x] `[Automated]` `version=0.0.16` matches in every derived file (`check_app_info_sync.py`).
- [x] `[Automated]` `pytest` passes on Python 3.11, 3.12, and 3.13 (**1727** each).
- [x] `[Automated]` Frontend checks and builds pass on Node.js 20.18 and 22 (Vitest **334**).
- [x] `[Automated]` Playwright E2E passes (**16**).
- [x] `[Automated]` `pip-audit` and `npm audit --audit-level=high` pass.

---

## 3. Gate 2 — Update and Archive

- [x] `[Automated]` Online update, code + DB rollback, and ZIP update succeed from `v0.0.15`, `v0.0.14`, `v0.0.13`, `v0.0.12`, `v0.0.11`, `v0.0.10`, `v0.0.9`, and `v0.0.8`.
- [x] `[Automated]` `SectorTail-v0.0.16.zip` contains all **43** pages, and the extracted archive builds on its own.

---

## 4. Gate 3 — Documentation

- [x] `[Automated]` `CHANGELOG`, `README` with five new screenshots, the guides, and six release documents updated in both languages.
- [x] `[Automated]` All static audits pass, including `--check-git-diff origin/main`.

---

## 5. Gate 4 — GitHub and After the Release

- [ ] `[Human]` Push `dev`, open the PR to `main`, and confirm that `CI gate` is green, including Windows and the Docker build.
- [ ] `[Human]` Merge without deleting `dev`, then create and push tag `v0.0.16` on `main`.
- [ ] `[Human]` Confirm that [`release.yml`](../../../.github/workflows/release.yml) published 5 assets, edit the release notes, and keep **Set as the latest release** on.
- [ ] `[Human]` Update a real `v0.0.15` installation from `/admin/update`, and confirm that a scheduled group restart starts every server.
- [ ] `[Human]` Before relying on "Elsewhere only", save and restore one backup with the real destination.
