# SectorTail v0.0.7 Release Risk Register

**Language / 言語**: **English** | [日本語](RISK_REGISTER.ja.md)

**v0.0.7 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md)

---

## 1. Summary Risk Matrix

| Risk ID | Category | Severity | Likelihood | Mitigation / Control | Status |
|---|---|---|---|---|---|
| **R-07-01** | External API / Discord Mentions & SSRF | **High** | Low | Enforced safe-by-default `allowed_mentions` (`{"parse": []}`), SSRF host/IP checks on Webhook & manual URLs, bounded TTL caches on Mojang/GeyserMC lookups, and non-fatal avatar/icon fallbacks (`mc-heads.net` / `attachment://server-icon.png`) | Mitigated (`test_discord_placeholders_and_delivery.py`) |
| **R-07-02** | Monitoring / SLP & RakNet Fallback & Drift | **Medium** | Low | Pure-stdlib Java SLP/RakNet probes degrade gracefully to log-based tracking, never send `list` to proxies or `mc_xbox_broadcast`, and rate-limit drift reconciliation to one RCON-first `list` per 5 minutes (`metrics_player_probe_mode` configurable) | Mitigated (`test_protocol_ping_and_capabilities.py`) |
| **R-07-03** | Upgrade / Bedrock Release Resolution & Config Loss | **High** | Low | Unified Mojang links API resolution (`Bedrock-OSS` fallback), warning-logged latest fallback on non-4-segment inputs (strict SSRF preserved for manual URLs), config snapshot protection, and `.bak` executable rollback | Mitigated (`test_bedrock_and_core_upgrade.py`) |
| **R-07-04** | Database / New ORM Table & JSON Columns | **Medium** | Low | Idempotent `_run_migrations` creates `discord_message_templates` (44th ORM model) and adds `minecraft_servers.discord_config_json` / `alert_discord_template_json` with safe NULL/default parsing | Mitigated (clean-room & migration tests) |
| **R-07-05** | Upgrade Boundary & External CI/Host Runtime | **Medium** | Unknown | `v0.0.6` upgrades cleanly via Web UI `/admin/update`; `v0.0.1`–`v0.0.5` `systemd`/Termux/`NODE_ENV=production` still require one CLI/installer upgrade; Windows CI, Termux, live Docker build, and live Discord/Mojang traffic remain `[Unverified]` until CI & maintainer verification | Documented & `[Unverified]` until CI |

---

## 2. Detailed Risk Analysis & Rollback Safeguards

### R-07-01: External Avatar Lookups, Mention Injection & Local Icon Privacy
- **Risk**: Dynamic placeholders populated from player names/messages could trigger unintended `@everyone`/`@here` pings, expose internal LAN hosts via Webhook URLs, or stall delivery if Mojang/GeyserMC/`mc-heads.net` is slow or unreachable.
- **Mitigation**: `discord_delivery_service.py` enforces `{"parse": []}` by default, runs SSRF checks on Webhook URLs, uses bounded TTL caches and graceful fallbacks for avatar lookups, and embeds local `server-icon.png` directly via multipart `attachment://server-icon.png` without requiring public host exposure.

### R-07-02 & R-07-03: Hybrid Player Probes & Bedrock Channel Resolution
- **Risk**: Firewalled game ports or non-standard server software could cause missing player counts or console spam, while Mojang CDN/versioning changes could break Bedrock upgrades or overwrite existing server configs.
- **Mitigation**: SLP/RakNet probes automatically combine with anchored join/leave log tracking and a 5-minute cooldown RCON-first drift check, keeping `metrics_player_probe_mode` selectable (`auto` / `log_only` / `console_list`). Bedrock upgrades share one resolver with server creation, protect `server.properties`/`allowlist.json`/`permissions.json`, and preserve `.bak` executables for automatic rollback.

### R-07-04 & R-07-05: Schema Compatibility & Post-Release Rollback
- **Rollback Plan**: `.github/workflows/release.yml` publishes SHA-256 verified `SectorTail-v0.0.7.zip` + `.sha256` + `SHA256SUMS.txt`. Native installs revert cleanly via `/admin/update` rollback or `bash rollback.sh` (`rollback.bat` on Windows) including automatic SQLite snapshot restoration, and Docker installs revert via the previous tag + `docker compose up -d --build`.
