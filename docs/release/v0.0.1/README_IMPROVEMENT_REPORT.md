# SectorTail v0.0.1 README Improvement Report

**Language / 言語**: **English** | [日本語](README_IMPROVEMENT_REPORT.ja.md)

**v0.0.1 Release Engineering Suite**:
[Implementation Plan](IMPLEMENTATION_PLAN.md) | [Test Plan](TEST_PLAN.md) | [Documentation Plan](DOCUMENTATION_PLAN.md) | [README Improvement Plan](README_IMPROVEMENT_PLAN.md) | [Release Checklist](RELEASE_CHECKLIST.md) | [Risk Register](RISK_REGISTER.md) | [Audit Evidence](AUDIT_EVIDENCE.md) | [Final Doc Audit](DOCUMENTATION_FINAL_AUDIT.md) | [README Report](README_IMPROVEMENT_REPORT.md) | [Final Doc Index](FINAL_DOCUMENTATION_INDEX.md) | [Final Release Audit](FINAL_RELEASE_AUDIT.md) | [Final Cleanup Report](FINAL_CLEANUP_REPORT.md)

---

## 1. Improvement Goals & Summary

Upgraded [`README.md`](../../../README.md) (English) and [`README.ja.md`](../../../README.ja.md) (Japanese) as comprehensive, symmetrically maintained GitHub entry portals so first-time visitors can grasp SectorTail's capabilities, architecture, hardware/OS requirements, installation caveats, daily workflow, governance, and legal terms cleanly.

---

## 2. Before vs. After Structure Comparison (15 Recommended Components)

| Component | Pre-Audit State (Phase 7/8 README) | Improved State (`2026-11-28`) |
|---|---|---|
| **Logo & Title** | Centered `frontend/public/images/logo.svg` + `# SectorTail` | Retained verified official SVG mark and crisp title layout |
| **Short Description & Badges** | 7 static badges (missing Windows/Termux visibility) | Updated OS badge (`Ubuntu | Windows | Docker | Termux`) alongside Version, License, Python, Node.js, Next.js, FastAPI |
| **Language Switcher** | **Duplicated** in both HTML `<p>` (L12) and blockquote (L25) | Consolidated to **one** clean Markdown switcher within top 25 lines; added GitHub-safe section jump bar |
| **Project Overview** | Brief paragraph without dedicated `##` section | Added dedicated `## Overview` / `## プロジェクト概要` explaining value proposition & multi-OS model |
| **Core Capabilities** | Table had archive compress ambiguity & scheduler dry-run conflation | Refined exact compress/extract formats (`zip`/`tar.gz` vs `7z`/`rar`), scheduler vs alert dry-run distinction, 16 types, and Known Limitations link |
| **Visual Previews** | 5 real PNG screenshots under `docs/assets/screenshots/` | Retained all 5 real screenshots with explicit synthetic capture & ZIP exclusion disclosure |
| **System Architecture** | Mermaid incorrectly depicted WS defaulting direct to port `11443` | Corrected Mermaid & explanation to default **same-origin port `3000` `/api/*` proxy** (matching `frontend/src/lib/api.ts`), with dotted optional direct WS/API |
| **Platforms & Requirements** | Platform matrix existed, Docker showed `image pull`; missing explicit Requirements table | Added explicit `### System Requirements` table (`Python`, `Node.js`, `Java/OpenJDK` incl. Termux `21/23/24/25`, `p7zip`, `SQLite WAL`, ports) and fixed Docker upgrade (`--build`) |
| **Installation & Setup** | Docker quickstart had `cp .env.example .env` trap overriding `data/.env` keygen | Replaced quickstart command with `python3 scripts/init_env.py` + `docker compose up -d --build` and added explicit `> [!TIP]` warning on placeholder `SECRET_KEY` |
| **Basic Usage** | **Absent** (no step-by-step usage guide) | Added dedicated `## Basic Usage` / `## 基本的な使い方` 5-step operational walkthrough |
| **Documentation Hub** | 6-persona table present without link to complete inventory | Retained 6-persona hub and added direct links to [`FINAL_DOCUMENTATION_INDEX.md`](FINAL_DOCUMENTATION_INDEX.md) and [`docs/en/index.md`](../../en/index.md) |
| **Dev & Contributing** | Merged concisely into bottom Governance bullets without command block | Added dedicated `## Development & Contributing` section with runnable test/lint commands & `CONTRIBUTING`/`CODE_OF_CONDUCT` links |
| **Security Reporting** | Single bullet under bottom section | Elevated to dedicated `## Security Reporting` section highlighting private Advisories policy & `security-model` link |
| **License & Copyright** | Linked directory `data/license/` instead of concrete JSON files | Linked concrete [`node-licenses.json`](../../../data/license/node-licenses.json) & [`python-licenses.json`](../../../data/license/python-licenses.json), `LICENSE`, `NOTICE`, Copyright `© 2026 SectorSky`, and Mojang disclaimer |
| **FAQ & Support** | 4 FAQ items (`SECRET_KEY` omitted RCON/SMTP/backup secret impact) | Updated `SECRET_KEY` impact list accurately and added `https://github.com/sectorsky/SectorTail/issues` link |

---

## 3. Visual Assets, Badges & GitHub Compatibility Verification

- **Logo (`frontend/public/images/logo.svg`)**: Verified first-party SectorTail vector graphic released under `GPL-3.0-or-later`; zero third-party copyrighted Mojang artwork or unattributed assets used.
- **Screenshots (`docs/assets/screenshots/*.png`)**: All 5 PNG files (`dashboard-light.png`, `dashboard-dark.png`, `console-dark.png`, `scheduler-light.png`, `analytics-dark.png`) verified present on disk, captured during Phase 8 from an isolated synthetic demo instance, and confirmed excluded from release/update ZIPs via `RELEASE_EXCLUDED_REL_PREFIXES`.
- **GitHub Rendering Safety**: Uses only GitHub Flavored Markdown, standard GFM alerts (`[!NOTE]`, `[!TIP]`, `[!CAUTION]`, `[!IMPORTANT]`), standard Mermaid `flowchart LR` (double-quoted labels, zero HTML inside nodes), `img.shields.io` static badges, and safe `<p align="center">` / `<a href="#...">` tags (zero custom JS or CSS; zero invented external URLs).
- **Structural Parity & Checkers**: Verified **Exit 0** via `check_docs_sync.py --strict --require-full-tree` (`36` pairs, `0` issues), `check_app_info_sync.py`, and full Markdown link/anchor verification (`73` `.md` files: `0` broken links, `0` broken anchors).

---

## 4. Known Limitations & Unverified Items

- `[Unverified: Live github.com visual rendering of upgraded README.md / README.ja.md (SVG logo, screenshots, Mermaid diagram, jump anchors, shields badges), reason: repository push and GitHub publication are prohibited during this audit phase, how to verify: push updates and inspect both READMEs on github.com in a logged-out incognito browser]`
