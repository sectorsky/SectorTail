#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Single Source of Truth (data/app-info.json) synchronization validation linter.
JA: Single Source of Truth (data/app-info.json) 同期検証リンター。

EN: Verifies that metadata, configuration files, and generated artifacts are
    consistently synchronized with data/app-info.json. Dynamic expected values
    are loaded directly from the SSOT file at runtime.
JA: 正本 (data/app-info.json) の変更時に、関連設定ファイル・メタデータ・生成物が
    自動的に同期されているかを検証する。実行時に data/app-info.json から動的に期待値をロードする。

Target verification files / 検証対象:
  1. frontend/public/manifest.json: name, short_name == appInfo["name"]
  2. frontend/package.json, frontend/package-lock.json: version == appInfo["version"] (and license)
  3. frontend/src/lib/appInfo.generated.json: data/app-info.json deep equal
  4. pyproject.toml: project.version == appInfo["version"], project.license.file == "LICENSE"
  5. data/lang/ja_JP.json: pwa.manifest_name, pwa.manifest_short_name == appInfo["name"]
  6. data/lang/en_US.json: pwa.manifest_name, pwa.manifest_short_name == appInfo["name"]
  7. frontend/src/contexts/i18nFallbacks.ts: footer copyright
  8. README.md / README.ja.md: Contains appInfo["copyright"]["holder"] and year
  9. DOC_VERSION_RULES: current version strings and latest-release links in the documentation
"""

from __future__ import annotations

import json
import re
import sys
import tomllib
from pathlib import Path
from typing import Any

# EN: Project root path and SSOT data path.
# JA: プロジェクトルートパスおよびSSOTデータパス。
ROOT = Path(__file__).resolve().parent.parent
APP_INFO_PATH = ROOT / "data" / "app-info.json"

# EN: Metadata files compared field by field in main().
# JA: main() で項目ごとに照合するメタデータファイル群。
METADATA_TARGETS: tuple[str, ...] = (
    "frontend/public/manifest.json",
    "frontend/package.json",
    "frontend/package-lock.json",
    "frontend/src/lib/appInfo.generated.json",
    "pyproject.toml",
    "data/lang/ja_JP.json",
    "data/lang/en_US.json",
    "frontend/src/contexts/i18nFallbacks.ts",
    "README.md",
    "README.ja.md",
)

_VER = r"(\d+\.\d+\.\d+)"
_RELEASE_LINK = rf"docs/release/v{_VER}/"
_INDEX_RELEASE_LINK = rf"\(v{_VER}\)\]\(\.\./release/v{_VER}/"

# EN: Documentation statements naming the current version; each pattern must match at least once.
# JA: 文書内で現行バージョンを示す記述。各パターンは最低 1 箇所に一致しなければならない。
DOC_VERSION_RULES: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (
        ("README.md", "README.ja.md"),
        (rf"badge/Version-{_VER}-", rf'alt="(?:Version|バージョン) {_VER}"', rf"^\|.*`v{_VER}`", rf"\(`v{_VER}`\)", _RELEASE_LINK),
    ),
    (("AGENTS.md", "AGENTS.ja.md"), (rf"(?:version \(|バージョン（)`{_VER}`", _RELEASE_LINK)),
    (("docs/en/index.md", "docs/ja/index.md"), (rf"SectorTail v{_VER}", _INDEX_RELEASE_LINK)),
    (("docs/en/configuration.md", "docs/ja/configuration.md"), (rf"(?:version \(|バージョン（)`{_VER}`",)),
    (("docs/en/user-guide.md", "docs/ja/user-guide.md"), (rf"SectorTail v{_VER}", rf"IMPORT_MAX_SESSIONS.*`v{_VER}`")),
    (("docs/en/updating-and-rollback.md",), (rf"\*\*Upgrading to `v{_VER}`",)),
    (("docs/ja/updating-and-rollback.md",), (rf"\*\*`v{_VER}` への更新について",)),
    ((".github/ISSUE_TEMPLATE/bug_report.yml",), (rf"e\.g\., v{_VER}",)),
)


def _read_json(path: Path) -> dict[str, Any]:
    """
    EN: Read and parse JSON content from a file with UTF-8 encoding.
    JA: UTF-8エンコーディングでファイルからJSONコンテンツを読み込み解析する。
    """
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    raw = path.read_text(encoding="utf-8-sig")
    return json.loads(raw)


def check_doc_versions(root: Path, expected_version: str) -> list[str]:
    """
    EN: Report documentation statements that name a version other than the current one.
    JA: 現行バージョン以外を示している文書内の記述を報告する。
    """
    errors: list[str] = []
    for files, patterns in DOC_VERSION_RULES:
        for rel in files:
            path = root / rel
            if not path.is_file():
                errors.append(f"[{rel}] file not found while checking documented versions")
                continue
            text = path.read_text(encoding="utf-8")
            for pattern in patterns:
                matches = list(re.finditer(pattern, text, re.MULTILINE))
                if not matches:
                    errors.append(f"[{rel}] no version statement matches {pattern!r}; update DOC_VERSION_RULES")
                for match in matches:
                    stale = {v for v in match.groups() if v != expected_version}
                    if stale:
                        line = text.count("\n", 0, match.start()) + 1
                        errors.append(f"[{rel}:{line}] documents version {sorted(stale)}, expected {expected_version!r}")
    return errors


def main() -> int:
    """
    EN: Main entrypoint to inspect SSOT synchronization across all dependent files.
    JA: すべての依存ファイルにわたるSSOT同期状態を検査するメインエントリーポイント。
    """
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")

    errors: list[str] = []

    # EN: 0. Load Single Source of Truth file.
    # JA: 0. SSOT正本ファイルの読み込み。
    if not APP_INFO_PATH.exists():
        print(f"ERROR: SSOT file not found: {APP_INFO_PATH}", file=sys.stderr)
        return 1

    try:
        app_info = _read_json(APP_INFO_PATH)
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: Failed to parse SSOT file {APP_INFO_PATH}: {e}", file=sys.stderr)
        return 1

    expected_name: str = app_info["name"]
    expected_version: str = app_info["version"]
    expected_spdx: str = app_info["license"]["spdx"]
    expected_holder: str = app_info["copyright"]["holder"]
    expected_year: str = str(app_info["copyright"]["year"])

    # EN: 1. Verify frontend/public/manifest.json.
    # JA: 1. frontend/public/manifest.json の検証。
    manifest_path = ROOT / "frontend" / "public" / "manifest.json"
    try:
        manifest = _read_json(manifest_path)
        if manifest.get("name") != expected_name:
            errors.append(f"[manifest.json] 'name' mismatch: got {manifest.get('name')!r}, expected {expected_name!r}")
        if manifest.get("short_name") != expected_name:
            errors.append(
                f"[manifest.json] 'short_name' mismatch: got {manifest.get('short_name')!r}, expected {expected_name!r}"
            )
    except Exception as e:  # noqa: BLE001
        errors.append(f"[manifest.json] check failed: {e}")

    # EN: 2. Verify frontend/package.json and frontend/package-lock.json.
    # JA: 2. frontend/package.json および frontend/package-lock.json の検証。
    pkg_path = ROOT / "frontend" / "package.json"
    try:
        pkg = _read_json(pkg_path)
        if pkg.get("version") != expected_version:
            errors.append(
                f"[package.json] 'version' mismatch: got {pkg.get('version')!r}, expected {expected_version!r}"
            )
        if pkg.get("license") != expected_spdx:
            errors.append(f"[package.json] 'license' mismatch: got {pkg.get('license')!r}, expected {expected_spdx!r}")
    except Exception as e:  # noqa: BLE001
        errors.append(f"[package.json] check failed: {e}")

    pkg_lock_path = ROOT / "frontend" / "package-lock.json"
    if pkg_lock_path.exists():
        try:
            pkg_lock = _read_json(pkg_lock_path)
            if pkg_lock.get("version") != expected_version:
                errors.append(
                    f"[package-lock.json] 'version' mismatch: got {pkg_lock.get('version')!r}, expected {expected_version!r}"
                )
            root_pkg = (pkg_lock.get("packages") or {}).get("", {})
            if isinstance(root_pkg, dict) and root_pkg.get("version") != expected_version:
                errors.append(
                    f"[package-lock.json] 'packages[\"\"].version' mismatch: got {root_pkg.get('version')!r}, expected {expected_version!r}"
                )
        except Exception as e:  # noqa: BLE001
            errors.append(f"[package-lock.json] check failed: {e}")

    # EN: 3. Verify frontend/src/lib/appInfo.generated.json.
    # JA: 3. frontend/src/lib/appInfo.generated.json の検証。
    generated_path = ROOT / "frontend" / "src" / "lib" / "appInfo.generated.json"
    try:
        generated = _read_json(generated_path)
        if generated != app_info:
            errors.append(
                f"[appInfo.generated.json] content mismatch: does not deep equal {APP_INFO_PATH.relative_to(ROOT)}"
            )
    except Exception as e:  # noqa: BLE001
        errors.append(f"[appInfo.generated.json] check failed: {e}")

    # EN: 4. Verify pyproject.toml.
    # JA: 4. pyproject.toml の検証。
    pyproject_path = ROOT / "pyproject.toml"
    try:
        raw_toml = pyproject_path.read_text(encoding="utf-8")
        toml_data = tomllib.loads(raw_toml)
        proj = toml_data.get("project", {})
        if proj.get("version") != expected_version:
            errors.append(
                f"[pyproject.toml] 'project.version' mismatch: got {proj.get('version')!r}, expected {expected_version!r}"
            )
        lic = proj.get("license", {})
        if isinstance(lic, dict) and lic.get("file") != "LICENSE":
            errors.append(
                f"[pyproject.toml] 'project.license.file' mismatch: got {lic.get('file')!r}, expected 'LICENSE'"
            )
    except Exception as e:  # noqa: BLE001
        errors.append(f"[pyproject.toml] check failed: {e}")

    # EN: 5. Verify data/lang/ja_JP.json.
    # JA: 5. data/lang/ja_JP.json の検証。
    expected_footer = f"© {expected_year} {expected_holder}"
    ja_path = ROOT / "data" / "lang" / "ja_JP.json"
    try:
        ja_lang = _read_json(ja_path)
        pwa_ja = ja_lang.get("pwa", {})
        if pwa_ja.get("manifest_name") != expected_name:
            errors.append(
                f"[ja_JP.json] 'pwa.manifest_name' mismatch: got {pwa_ja.get('manifest_name')!r}, expected {expected_name!r}"
            )
        if pwa_ja.get("manifest_short_name") != expected_name:
            errors.append(
                f"[ja_JP.json] 'pwa.manifest_short_name' mismatch: got {pwa_ja.get('manifest_short_name')!r}, expected {expected_name!r}"
            )
        if ja_lang.get("footer") != expected_footer:
            errors.append(
                f"[ja_JP.json] 'footer' mismatch: got {ja_lang.get('footer')!r}, expected {expected_footer!r}"
            )
    except Exception as e:  # noqa: BLE001
        errors.append(f"[ja_JP.json] check failed: {e}")

    # EN: 6. Verify data/lang/en_US.json.
    # JA: 6. data/lang/en_US.json の検証。
    en_path = ROOT / "data" / "lang" / "en_US.json"
    try:
        en_lang = _read_json(en_path)
        pwa_en = en_lang.get("pwa", {})
        if pwa_en.get("manifest_name") != expected_name:
            errors.append(
                f"[en_US.json] 'pwa.manifest_name' mismatch: got {pwa_en.get('manifest_name')!r}, expected {expected_name!r}"
            )
        if pwa_en.get("manifest_short_name") != expected_name:
            errors.append(
                f"[en_US.json] 'pwa.manifest_short_name' mismatch: got {pwa_en.get('manifest_short_name')!r}, expected {expected_name!r}"
            )
        if en_lang.get("footer") != expected_footer:
            errors.append(
                f"[en_US.json] 'footer' mismatch: got {en_lang.get('footer')!r}, expected {expected_footer!r}"
            )
    except Exception as e:  # noqa: BLE001
        errors.append(f"[en_US.json] check failed: {e}")

    # EN: 7. Verify frontend/src/contexts/i18nFallbacks.ts footer copyright.
    # JA: 7. frontend/src/contexts/i18nFallbacks.ts のフッター著作権表示を検証。
    fallbacks_path = ROOT / "frontend" / "src" / "contexts" / "i18nFallbacks.ts"
    try:
        fb_text = fallbacks_path.read_text(encoding="utf-8")
        if fb_text.count(f"footer: '{expected_footer}'") < 2:
            errors.append(
                f"[i18nFallbacks.ts] expected at least 2 occurrences of \"footer: '{expected_footer}'\""
            )
        if "Shimarisu" in fb_text:
            errors.append("[i18nFallbacks.ts] stale copyright holder 'Shimarisu' still present")
    except Exception as e:  # noqa: BLE001
        errors.append(f"[i18nFallbacks.ts] check failed: {e}")

    # EN: 8. Verify README.md and README.ja.md copyright notices.
    # JA: 8. README.md および README.ja.md の著作権表示を検証。
    for readme_name in ("README.md", "README.ja.md"):
        readme_path = ROOT / readme_name
        try:
            readme_text = readme_path.read_text(encoding="utf-8")
            if expected_holder not in readme_text:
                errors.append(
                    f"[{readme_name}] copyright holder mismatch: {expected_holder!r} not found in {readme_name}"
                )
            if expected_year not in readme_text:
                errors.append(
                    f"[{readme_name}] copyright year mismatch: {expected_year!r} not found in {readme_name}"
                )
        except Exception as e:  # noqa: BLE001
            errors.append(f"[{readme_name}] check failed: {e}")

    # EN: 9. Verify version strings and latest-release links in the documentation.
    # JA: 9. 文書内のバージョン表記と最新リリースへのリンクを検証。
    errors.extend(check_doc_versions(ROOT, expected_version))

    if errors:
        print(f"FAILED: {len(errors)} SSOT synchronization violation(s) found:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(
        f"[check_app_info_sync] OK: All {len(METADATA_TARGETS)} metadata targets and documented versions are synchronized with {APP_INFO_PATH.relative_to(ROOT)} "
        f"(name={expected_name}, version={expected_version}, license={expected_spdx})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
