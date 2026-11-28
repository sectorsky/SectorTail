# Security Policy (`SECURITY.md`)

> **Language / 言語**: **English** | [日本語 (SECURITY.ja.md)](SECURITY.ja.md)

The SectorTail maintainers take the security of self-hosted Minecraft server infrastructure seriously. Please report potential vulnerabilities responsibly using private disclosure channels.

---

## 1. Supported Versions

| Version Line | Security Fix Status | Notes |
|---|---|---|
| `0.0.x` (`v0.0.1`+) | **Supported** | Active security and stability patches for the current release line |
| Pre-release snapshots / unsupported forks | **Unsupported** | Upgrade to the latest tagged `0.0.x` release or rebuild container images from updated source |

---

## 2. How to Report a Vulnerability (Private Disclosure Only)

**Please DO NOT report security vulnerabilities in public GitHub Issues, Discussions, or Pull Requests.**

To report a security issue privately:
1. Open the repository on GitHub and navigate to **Security** -> **Advisories** -> **Report a vulnerability** (GitHub Private Vulnerability Reporting).
2. Provide a clear technical summary including:
   - Affected SectorTail version (`data/app-info.json` or release tag) and deployment environment (`Ubuntu`, `Windows`, `Docker`, `Termux`).
   - Affected endpoint, component, or attack vector (e.g., auth bypass, path traversal, privilege escalation, SSRF, archive handling, XSS/CSRF).
   - Step-by-step reproduction details or minimal sanitized proof of concept.
   - Redacted logs or HTTP traces (ensure passwords, tokens, keys, and server IPs are scrubbed).
   - Suggested impact assessment and optional remediation ideas.

---

## 3. Disclosure Timeline & Scope

- **Initial Acknowledgement**: Maintainers aim to acknowledge valid private reports promptly once triaged through GitHub Security Advisories.
- **Coordinated Remediation**: Fixes are developed in private advisory branches and released alongside updated version tags, release archives, SHA-256 checksums, CycloneDX SBOMs, and security advisories (container users rebuild from updated source).
- **Architecture & Threat Model**: Review [Security Model](docs/en/security-model.md) for documented defense boundaries (`HttpOnly` cookies, CSRF, `resolve_within` confinement, archive bomb guards, SSRF filters, RBAC scopes, and embedded SFTP isolation) before filing a report.

### Out of Scope Examples

- Vulnerabilities triggered only by misconfiguration explicitly warned against in documentation (for instance, setting `CORS_ORIGINS=*`, disabling TLS behind public internet proxies, or running debug mode `APP_DEBUG=true` in production).
- Upstream bugs in third-party Minecraft server software (Paper, Forge, Fabric, Mojang server binaries) unrelated to SectorTail integration code.
