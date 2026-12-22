# SectorTail v0.0.9 Release Risk Register

**Language / 言語**: **English** | [日本語](RISK_REGISTER.ja.md)

**v0.0.9 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Summary Risk Matrix

| Risk ID | Category | Severity | Likelihood | Mitigation / Control | Status |
|---|---|---|---|---|---|
| **R-09-01** | Upstream Unpatched `Pillow 13.0.0` `CVE-2026-137940` | **Low** (in SectorTail) | Low | `fix_versions: []` upstream; affects `PIL.ImageMath` mode-`I` TIFF division/modulo (`INT32_MIN / -1`), which SectorTail never imports or calls. Temporarily ignored in `ci.yml` with explicit removal note once Pillow ships a patch | Mitigated & tracked |
| **R-09-02** | Offline `devDependencies` Change (`jsdom` -> `happy-dom`) | **Medium** | Medium (air-gapped hosts) | Online `/admin/update` auto-runs `npm ci --include=dev` to install `happy-dom@^21.0.4` / `minimatch@11.0.21`. Air-gapped upgrade notices advise pre-populating npm caches; failure triggers automatic snapshot rollback | Mitigated via notice & auto-rollback |
| **R-09-03** | Legacy `v0.0.1`–`v0.0.7` Web UI Upgrade Path | **High** | High (if Web UI used directly from `<=v0.0.7`) | Prominent notice retained in `CHANGELOG.{md,ja.md}`, `docs/{en,ja}/updating-and-rollback.md`, and Release Notes instructing `v0.0.1`–`v0.0.7` hosts to perform a one-time CLI/installer/Docker upgrade (`v0.0.8` supports direct Web UI updates) | Mitigated via documentation |
| **R-09-04** | External Avatar / Discord API Availability | **Low** | Medium | Multi-tier pure-BDS avatar lookup enforces allowlisted HTTPS hosts, short timeouts, bounded TTL caches, and safe `MHF_Steve` fallback without crashing event delivery | Mitigated (`test_v009_*`) |
| **R-09-05** | Unverified Host / CI Boundaries | **Medium** | Unknown | Windows CI matrix, Android Termux runtime, full Docker image build (`DOCKER_DAEMON=DOWN` locally), live Bedrock/Java/Discord runtime E2E, and tag `v0.0.9` `release.yml` remain `[Unverified]` until CI/staging execution | Documented & `[Unverified]` |

---

## 2. Detailed Risk Analysis & Rollback Safeguards

### R-09-01: Temporary `pip-audit` Exclusion (`CVE-2026-137940`)
- **Risk**: `Pillow 13.0.0` is the latest PyPI release with no patched version (`fix_versions: []`). Without `--ignore-vuln CVE-2026-137940`, CI `security-and-container` would fail unconditionally despite zero exposure (`git grep ImageMath` returns 0 hits across `backend/` and `scripts/`).
- **Mitigation**: Scope the ignore exclusively to `CVE-2026-137940` in `.github/workflows/ci.yml` with EN/JA removal instructions; re-audit on the next Pillow release.

### R-09-02 & R-09-03: Upgrade Safety (`v0.0.8` -> `v0.0.9` vs. `<=v0.0.7`)
- **Risk**: Changing `devDependencies` (`happy-dom` / `minimatch`) changes the Node manifest hash, triggering `npm ci --include=dev` during `/admin/update`. Pre-`v0.0.8` hosts additionally suffer from the legacy `apply_clean_sync()` filter.
- **Mitigation**: Online `v0.0.8` -> `v0.0.9` updates complete automatically while preserving legacy `discord_bot_token` values in `direct` mode and running idempotent `discord_bot_credential_id` schema migration (verified by `test_v008_to_v009_upgrade_migration_legacy_token_and_rollback`). Air-gapped hosts are warned to stage npm caches; `<=v0.0.7` hosts are directed to run a one-time CLI/installer/Docker upgrade.

### R-09-04 & R-09-05: Rollback Procedure
- **Rollback Plan**: Revert `v0.0.8` <-> `v0.0.9` native installs cleanly via `/admin/update` snapshot restore or `bash rollback.sh` (`rollback.bat` on Windows), and Docker installs via previous tag + `docker compose up -d --build`. Adding nullable `discord_bot_credential_id` is backward compatible with `v0.0.8` SQLite reads.
