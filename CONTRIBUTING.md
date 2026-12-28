# Contributing to SectorTail (`CONTRIBUTING.md`)

> **Language / 言語**: **English** | [日本語 (CONTRIBUTING.ja.md)](CONTRIBUTING.ja.md)

Thank you for your interest in SectorTail. SectorTail is open-source software released under the [GNU General Public License v3.0 or later](LICENSE) (`GPL-3.0-or-later`), built to provide a unified, accessible management platform for Minecraft servers.

---

## 1. Welcome Contributions via Issues

We enthusiastically welcome community participation through GitHub Issues:
- **Bug Reports**: Include reproduction steps, deployment environment (`Ubuntu`, `Windows`, `Docker`, `Termux`), SectorTail version, Minecraft server type, and sanitized logs.
- **Feature Requests & UX Proposals**: Suggest workflow improvements, server edition enhancements, or UI ergonomics.
- **Security Reports**: **Do NOT disclose vulnerabilities in public Issues.** Follow the private disclosure instructions in [SECURITY.md](SECURITY.md).

### Maintainer & Languages
The maintainer (**SectorSky**) is Japanese, primarily communicates in Japanese, and is still new to GitHub and open-source repository management—**and Issues are welcome in any language!** For non-Japanese Issues, I will read them with translation tools and do my best to reply in your language or in English. Please understand that translated phrasing outside Japanese may occasionally sound a bit unnatural, and that GitHub workflows or labeling may occasionally have rough edges as I continue learning.

### Contributors & Sponsors Recognition
To express appreciation for community contributions and project support, contributors whose submitted Issues (bug reports, feature requests, UX proposals) are adopted and supporters who sponsor SectorTail via [GitHub Sponsors](https://github.com/sponsors/sectorsky) are credited by name on the in-app **Contributors & Sponsors** page (`/contributors`, configured via [`data/contributors.json`](data/contributors.json)) and in project documentation. Names are listed using your GitHub username or preferred display name, and requests to remain anonymous, opt out, or remove a listing later are always respected.

---

## 2. Pull Request & Clean-Room Policy

SectorTail applies a strict repository stewardship policy: **external code Pull Requests (PRs) are not merged directly and will be closed.**

### Why Pull Requests Are Not Merged Directly
To keep licensing clear without heavyweight Contributor License Agreements (CLAs) and maintain cohesive multi-platform architecture across Ubuntu, Windows, Docker, and Termux, **all repository source copyrights remain unified under SectorSky.**

### How External PRs Are Handled
1. **Closed Without Direct Merge**: Submitted code PRs are reviewed politely and closed without merging.
2. **No Code Copying**: Submitted code from external PRs is never copied or cherry-picked into the codebase.
3. **Independent Clean-Room Reimplementation**: Useful bug diagnoses, protocol findings, or architectural proposals shared in Issues or discussions may be independently designed and implemented from scratch by the maintainer.
4. **Acknowledgement**: Contributors whose issue reports or ideas are adopted—alongside donors and sponsors—are credited in commit history, [CHANGELOG.md](CHANGELOG.md), and the in-app **Contributors & Sponsors** page (`/contributors`, unless anonymity or opt-out is requested).

---

## 3. Code, Design, i18n & Documentation Standards

All changes inside the repository adhere to the following automated checks:
- **Bilingual Comments & SPDX Headers**: English (`EN:`) and Japanese (`JA:`) comments explaining design intent plus GPL-3.0-or-later headers — see [Development Guide](docs/en/development.md) (`scripts/check_comments.py --strict`, `scripts/check_spdx.py`).
- **UI Design Guidelines**: All UI changes follow [DESIGN.md](DESIGN.md) and [docs/design-tokens.json](docs/design-tokens.json) (`scripts/check_design.py`).
- **i18n Parity**: User-facing strings must exist symmetrically in `data/lang/en_US.json` and `data/lang/ja_JP.json` (`scripts/check_i18n.py`).
- **`.env` Settings**: Every setting is classified as changeable in the app or `.env` only — see [Adding or Changing an `.env` Setting](docs/en/development.md#adding-an-env-setting) (`scripts/check_config.py`).
- **Bilingual Documentation**: Updates to paired English/Japanese documentation must update both languages together (`scripts/check_docs_sync.py --strict --require-full-tree`).
- **Licensing, Releases & QA**: Review [Testing & Licensing](docs/en/testing-and-licensing.md), [Release Guide](docs/en/release-guide.md), and [Code of Conduct](CODE_OF_CONDUCT.md) before opening proposals.

```bash
ruff check backend scripts
.venv/bin/python -m pytest -W default backend/tests
python3 scripts/check_app_info_sync.py && python3 scripts/check_config.py && python3 scripts/check_comments.py --strict && python3 scripts/check_spdx.py && python3 scripts/check_i18n.py && python3 scripts/check_design.py && python3 scripts/check_docs_sync.py --strict --require-full-tree
(cd frontend && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js)
```

---

## 4. License Notice

SectorTail is free software distributed under the [GNU General Public License v3.0 or later](LICENSE) (`GPL-3.0-or-later`). Copyright (C) 2026 SectorSky.
