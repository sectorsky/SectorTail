#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_app_info_sync.py — Single Source of Truth (data/app-info.json) 同期検証リンター

正本 (data/app-info.json) の変更時に、関連設定ファイル・メタデータ・生成物が
自動的に同期されているかを検証する。
チェッカー自身に値はハードコードせず、実行時に data/app-info.json から動的に期待値をロードする。

検証対象:
  1. frontend/public/manifest.json: name, short_name == appInfo["name"]
  2. frontend/package.json: version == appInfo["version"], license == appInfo["license"]["spdx"]
  3. frontend/src/lib/appInfo.generated.json: data/app-info.json と完全一致 (ディープイコール)
  4. pyproject.toml: project.version == appInfo["version"], project.license.file == "LICENSE"
  5. data/lang/ja_JP.json: pwa.manifest_name, pwa.manifest_short_name == appInfo["name"]
  6. data/lang/en_US.json: pwa.manifest_name, pwa.manifest_short_name == appInfo["name"]
  7. README.md: 著作権表示に appInfo["copyright"]["holder"] と year が含まれること
"""
from __future__ import annotations

import json
import sys
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
APP_INFO_PATH = ROOT / "data" / "app-info.json"


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    raw = path.read_text(encoding="utf-8-sig")
    return json.loads(raw)


def main() -> int:
    errors: list[str] = []

    # 0. SSOT ロード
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

    # 1. frontend/public/manifest.json
    manifest_path = ROOT / "frontend" / "public" / "manifest.json"
    try:
        manifest = _read_json(manifest_path)
        if manifest.get("name") != expected_name:
            errors.append(
                f"[manifest.json] 'name' mismatch: got {manifest.get('name')!r}, expected {expected_name!r}"
            )
        if manifest.get("short_name") != expected_name:
            errors.append(
                f"[manifest.json] 'short_name' mismatch: got {manifest.get('short_name')!r}, expected {expected_name!r}"
            )
    except Exception as e:  # noqa: BLE001
        errors.append(f"[manifest.json] check failed: {e}")

    # 2. frontend/package.json
    pkg_path = ROOT / "frontend" / "package.json"
    try:
        pkg = _read_json(pkg_path)
        if pkg.get("version") != expected_version:
            errors.append(
                f"[package.json] 'version' mismatch: got {pkg.get('version')!r}, expected {expected_version!r}"
            )
        if pkg.get("license") != expected_spdx:
            errors.append(
                f"[package.json] 'license' mismatch: got {pkg.get('license')!r}, expected {expected_spdx!r}"
            )
    except Exception as e:  # noqa: BLE001
        errors.append(f"[package.json] check failed: {e}")

    # 3. frontend/src/lib/appInfo.generated.json
    generated_path = ROOT / "frontend" / "src" / "lib" / "appInfo.generated.json"
    try:
        generated = _read_json(generated_path)
        if generated != app_info:
            errors.append(
                f"[appInfo.generated.json] content mismatch: does not deep equal {APP_INFO_PATH.relative_to(ROOT)}"
            )
    except Exception as e:  # noqa: BLE001
        errors.append(f"[appInfo.generated.json] check failed: {e}")

    # 4. pyproject.toml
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

    # 5. data/lang/ja_JP.json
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
    except Exception as e:  # noqa: BLE001
        errors.append(f"[ja_JP.json] check failed: {e}")

    # 6. data/lang/en_US.json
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
    except Exception as e:  # noqa: BLE001
        errors.append(f"[en_US.json] check failed: {e}")

    # 7. README.md
    readme_path = ROOT / "README.md"
    try:
        readme_text = readme_path.read_text(encoding="utf-8")
        if expected_holder not in readme_text:
            errors.append(
                f"[README.md] copyright holder mismatch: {expected_holder!r} not found in README.md"
            )
        if expected_year not in readme_text:
            errors.append(
                f"[README.md] copyright year mismatch: {expected_year!r} not found in README.md"
            )
    except Exception as e:  # noqa: BLE001
        errors.append(f"[README.md] check failed: {e}")

    if errors:
        print(f"FAILED: {len(errors)} SSOT synchronization violation(s) found:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(
        f"[check_app_info_sync] OK: All 7 target files are perfectly synchronized with {APP_INFO_PATH.relative_to(ROOT)} "
        f"(name={expected_name}, version={expected_version}, license={expected_spdx})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
