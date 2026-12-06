# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Minecraft world datapack discovery, server.properties level-name containment, ZIP validation,
    enable/disable toggling, deletion, and safe live console command construction.
JA: Minecraft ワールドのデータパック走査、level-name パス境界保護、ZIP 安全性検証、
    有効/無効切替、削除、および安全な稼働中コンソールコマンド構築サービス。
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import sys
import zipfile
from pathlib import Path
from typing import Any, Optional

from services.path_safety import (
    UnsafePathError,
    ensure_no_symlink_ancestors,
    resolve_within,
    validate_archive_members,
)

MAX_DATAPACK_UPLOAD_BYTES = 100 * 1024 * 1024  # 100 MiB
MAX_DATAPACK_UNCOMPRESSED_BYTES = 256 * 1024 * 1024  # 256 MiB
MAX_DATAPACK_ENTRIES = 10000
MAX_DATAPACK_COMPRESSION_RATIO = 100
_MAX_PACK_MCMETA_BYTES = 256 * 1024

DATAPACK_UNSUPPORTED_PROXY_TYPES: frozenset[str] = frozenset(
    {
        "velocity",
        "bungeecord",
        "waterdogpe",
        "viaproxy",
        "geyser_standalone",
        "bedrock_connect",
        "mc_xbox_broadcast",
    }
)

_SAFE_ENTRY_NAME_RE = re.compile(r"^[A-Za-z0-9_.+() -]{1,200}$")
_SAFE_LIVE_PACK_RE = re.compile(r"^[A-Za-z0-9_.+() -]{1,180}$")


def is_datapacks_supported(server_type: str) -> tuple[bool, str]:
    """
    EN: Return (supported, reason_code) indicating whether the server type manages Java world datapacks.
    JA: 指定サーバー種別が Java ワールドのデータパックを管理できるか判定し、(対応可否, 非対応理由) を返す。
    """
    st = (server_type or "").strip().lower()
    if st == "bedrock":
        return False, "bedrock"
    if st in DATAPACK_UNSUPPORTED_PROXY_TYPES:
        return False, "proxy"
    return True, ""


def resolve_level_name(server_dir: Path) -> str:
    """
    EN: Read and validate world level-name from server.properties, defaulting to 'world' cleanly.
    JA: server.properties から level-name を安全に読み取り検証する（未設定時は既定の 'world'）。
    """
    props_path = server_dir / "server.properties"
    level_name = "world"
    if props_path.is_file():
        try:
            for raw_line in props_path.read_text(encoding="utf-8", errors="replace").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or line.startswith("!") or "=" not in line:
                    continue
                k, _, v = line.partition("=")
                if k.strip() == "level-name":
                    candidate = v.strip()
                    if candidate:
                        level_name = candidate
                    break
        except OSError:
            pass

    if (
        not level_name
        or "\x00" in level_name
        or "/" in level_name
        or "\\" in level_name
        or ":" in level_name
        or level_name in {".", ".."}
        or ".." in level_name
        or any(ord(ch) < 32 for ch in level_name)
    ):
        raise ValueError("i18n:api.datapacks.invalid_level_name")

    return level_name


def resolve_datapacks_dir(server: Any) -> tuple[str, Path]:
    """
    EN: Resolve verified <server.directory>/<level-name>/datapacks directory path within server confinement.
    JA: server.directory 配下の検証済み <level-name>/datapacks ディレクトリパスを返す。
    """
    server_dir_raw = str(getattr(server, "directory", "") or "").strip()
    if not server_dir_raw:
        raise ValueError("i18n:api.files.not_found")
    server_dir = Path(server_dir_raw).resolve()
    level_name = resolve_level_name(server_dir)
    dp_dir = resolve_within(server_dir, f"{level_name}/datapacks")
    # EN: Inspect existing ancestor segments only so scanning an uninitialized world never creates spurious folders.
    # JA: 存在する親ディレクトリ群までを対象にシンボリックリンク検証を行い、閲覧時のみでの不要なディレクトリ作成を防ぐ。
    existing_check = dp_dir
    while existing_check != server_dir and not existing_check.exists():
        existing_check = existing_check.parent
    if existing_check != server_dir or dp_dir.exists():
        ensure_no_symlink_ancestors(server_dir, existing_check)
    return level_name, dp_dir


def _flatten_mc_text_component(raw: Any) -> str:
    if isinstance(raw, str):
        return raw
    if isinstance(raw, list):
        return "".join(_flatten_mc_text_component(part) for part in raw)
    if isinstance(raw, dict):
        text = str(raw.get("text") or "")
        extra = raw.get("extra")
        if extra is not None:
            text += _flatten_mc_text_component(extra)
        return text
    if raw is None:
        return ""
    return str(raw)


def _format_supported_formats(raw: Any) -> Optional[str]:
    if isinstance(raw, int) and not isinstance(raw, bool):
        return str(raw)
    if isinstance(raw, list) and len(raw) == 2:
        return f"{raw[0]}..{raw[1]}"
    if isinstance(raw, dict):
        min_inc = raw.get("min_inclusive")
        max_inc = raw.get("max_inclusive")
        if min_inc is not None and max_inc is not None:
            return f"{min_inc}..{max_inc}"
    return None


def parse_pack_mcmeta_bytes(raw: bytes) -> dict[str, Any]:
    """
    EN: Parse pack.mcmeta JSON metadata extracting pack_format, supported_formats, and description text.
    JA: pack.mcmeta の JSON メタデータを解析し、pack_format・対応範囲・説明文を抽出する。
    """
    try:
        parsed = json.loads(raw.decode("utf-8-sig"))
    except Exception as exc:  # noqa: BLE001
        raise ValueError("i18n:api.datapacks.invalid_pack_mcmeta") from exc

    if not isinstance(parsed, dict) or not isinstance(parsed.get("pack"), dict):
        raise ValueError("i18n:api.datapacks.invalid_pack_mcmeta")

    pack = parsed["pack"]
    raw_fmt = pack.get("pack_format")
    pack_format = raw_fmt if isinstance(raw_fmt, int) and not isinstance(raw_fmt, bool) else None
    supported_formats = _format_supported_formats(pack.get("supported_formats"))
    if pack_format is None and supported_formats is None:
        raise ValueError("i18n:api.datapacks.invalid_pack_mcmeta")

    description = _flatten_mc_text_component(pack.get("description")).strip()
    return {
        "pack_format": pack_format,
        "supported_formats": supported_formats,
        "description": description[:512],
    }


def validate_datapack_zip(zip_path: Path) -> dict[str, Any]:
    """
    EN: Validate a datapack ZIP archive for ZipSlip, symlinks, decompression bombs, and pack.mcmeta validity.
    JA: データパック ZIP の ZipSlip・シンボリックリンク・展開爆弾・pack.mcmeta 妥当性を包括検証する。
    """
    if not zip_path.is_file():
        raise ValueError("i18n:api.datapacks.invalid_zip")
    compressed_size = zip_path.stat().st_size

    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            infos = zf.infolist()
            if len(infos) > MAX_DATAPACK_ENTRIES:
                raise ValueError("i18n:api.datapacks.archive_unsafe")

            try:
                validate_archive_members(zip_path.parent, [info.filename for info in infos])
            except UnsafePathError as exc:
                raise ValueError("i18n:api.datapacks.archive_unsafe") from exc

            total_uncompressed = 0
            pack_info: zipfile.ZipInfo | None = None
            for info in infos:
                # EN: Reject Unix symbolic link entries embedded in ZIP external attributes.
                # JA: ZIP 外部属性に埋め込まれたシンボリックリンクエントリを拒否する。
                mode = (info.external_attr >> 16) & 0o170000
                if mode == stat.S_IFLNK:
                    raise ValueError("i18n:api.datapacks.archive_unsafe")
                total_uncompressed += max(0, int(info.file_size or 0))
                if total_uncompressed > MAX_DATAPACK_UNCOMPRESSED_BYTES:
                    raise ValueError("i18n:api.datapacks.archive_too_large")
                norm_name = info.filename.replace("\\", "/").lstrip("./")
                if norm_name == "pack.mcmeta":
                    pack_info = info

            max_ratio_bytes = max(1024 * 1024, compressed_size * MAX_DATAPACK_COMPRESSION_RATIO)
            if total_uncompressed > max_ratio_bytes:
                raise ValueError("i18n:api.datapacks.archive_too_large")

            if pack_info is None or pack_info.file_size > _MAX_PACK_MCMETA_BYTES:
                raise ValueError("i18n:api.datapacks.invalid_pack_mcmeta")
            raw_mcmeta = zf.read(pack_info.filename)
    except zipfile.BadZipFile as exc:
        raise ValueError("i18n:api.datapacks.invalid_zip") from exc

    return parse_pack_mcmeta_bytes(raw_mcmeta)


def _read_zip_metadata_best_effort(zip_path: Path) -> dict[str, Any]:
    # EN: Open and close ZipFile within one scope so Windows releases file handles immediately.
    # JA: Windows でのファイルロック競合を防ぐため、1 回の読み取りごとに ZipFile を即座にクローズする。
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            for name in zf.namelist():
                if name.replace("\\", "/").lstrip("./") == "pack.mcmeta":
                    info = zf.getinfo(name)
                    if info.file_size <= _MAX_PACK_MCMETA_BYTES:
                        return parse_pack_mcmeta_bytes(zf.read(name))
                    break
    except Exception:  # noqa: BLE001
        pass
    return {"pack_format": None, "supported_formats": None, "description": ""}


def _read_dir_metadata_best_effort(dir_path: Path) -> tuple[bool, dict[str, Any], int]:
    mcmeta = dir_path / "pack.mcmeta"
    if not mcmeta.is_file():
        return False, {"pack_format": None, "supported_formats": None, "description": ""}, 0
    try:
        meta = parse_pack_mcmeta_bytes(mcmeta.read_bytes()[:_MAX_PACK_MCMETA_BYTES])
    except Exception:  # noqa: BLE001
        meta = {"pack_format": None, "supported_formats": None, "description": ""}
    total_size = 0
    try:
        for root, _, files in os.walk(dir_path):
            for fname in files:
                try:
                    total_size += (Path(root) / fname).stat().st_size
                except OSError:
                    pass
    except OSError:
        pass
    return True, meta, total_size


def sanitize_datapack_entry_name(raw_name: str) -> str:
    """
    EN: Validate and normalize a single datapack filename or folder name without path separators.
    JA: パス区切り文字や危険な文字を含まない単一データパックファイル名またはディレクトリ名を検証・正規化する。
    """
    cleaned = str(raw_name or "").strip()
    if (
        not cleaned
        or cleaned in {".", ".."}
        or ".." in cleaned
        or "/" in cleaned
        or "\\" in cleaned
        or "\x00" in cleaned
        or not _SAFE_ENTRY_NAME_RE.match(cleaned)
    ):
        raise ValueError("i18n:api.datapacks.invalid_name")
    return cleaned


def list_datapacks(server: Any) -> dict[str, Any]:
    """
    EN: Inspect the server's datapacks folder and return parsed metadata for zip archives and directories.
    JA: サーバーの datapacks フォルダを走査し、ZIP および展開済みデータパックの一覧・メタデータを返す。
    """
    supported, reason = is_datapacks_supported(getattr(server, "server_type", ""))
    if not supported:
        return {
            "supported": False,
            "unsupported_reason": reason,
            "level_name": "",
            "datapacks_dir": "",
            "items": [],
        }

    level_name, dp_dir = resolve_datapacks_dir(server)
    server_dir = Path(str(server.directory)).resolve()
    rel_dir = dp_dir.relative_to(server_dir).as_posix()

    if not dp_dir.is_dir():
        return {
            "supported": True,
            "unsupported_reason": "",
            "level_name": level_name,
            "datapacks_dir": rel_dir,
            "items": [],
        }

    items: list[dict[str, Any]] = []
    for entry in sorted(os.scandir(dp_dir), key=lambda e: e.name.lower()):
        if entry.is_symlink():
            continue
        name = entry.name
        if entry.is_file() and (name.endswith(".zip") or name.endswith(".zip.disabled")):
            enabled = name.endswith(".zip")
            base_name = name if enabled else name[: -len(".disabled")]
            meta = _read_zip_metadata_best_effort(Path(entry.path))
            st = entry.stat()
            items.append(
                {
                    "name": name,
                    "base_name": base_name,
                    "kind": "zip",
                    "enabled": enabled,
                    "size_bytes": int(st.st_size),
                    "modified_at": float(st.st_mtime),
                    "pack_format": meta["pack_format"],
                    "supported_formats": meta["supported_formats"],
                    "description": meta["description"],
                    "relative_path": f"{rel_dir}/{name}",
                }
            )
        elif entry.is_dir():
            has_meta, meta, total_size = _read_dir_metadata_best_effort(Path(entry.path))
            if not has_meta:
                continue
            enabled = not name.endswith(".disabled")
            base_name = name if enabled else name[: -len(".disabled")]
            st = entry.stat()
            items.append(
                {
                    "name": name,
                    "base_name": base_name,
                    "kind": "directory",
                    "enabled": enabled,
                    "size_bytes": total_size,
                    "modified_at": float(st.st_mtime),
                    "pack_format": meta["pack_format"],
                    "supported_formats": meta["supported_formats"],
                    "description": meta["description"],
                    "relative_path": f"{rel_dir}/{name}",
                }
            )

    return {
        "supported": True,
        "unsupported_reason": "",
        "level_name": level_name,
        "datapacks_dir": rel_dir,
        "items": items,
    }


def toggle_datapack(server: Any, name: str, enable: bool) -> dict[str, Any]:
    """
    EN: Enable or disable a datapack archive or directory by toggling its .disabled suffix cleanly.
    JA: データパック（ZIP またはディレクトリ）の .disabled 拡張子を安全に切り替える。
    """
    supported, _ = is_datapacks_supported(getattr(server, "server_type", ""))
    if not supported:
        raise ValueError("i18n:api.datapacks.unsupported_server_type")

    clean_name = sanitize_datapack_entry_name(name)
    _, dp_dir = resolve_datapacks_dir(server)
    server_dir = Path(str(server.directory)).resolve()
    src = resolve_within(dp_dir, clean_name)
    if not src.exists() or src.is_symlink():
        raise FileNotFoundError("i18n:api.datapacks.not_found")
    ensure_no_symlink_ancestors(server_dir, src)

    is_currently_disabled = clean_name.endswith(".disabled")
    if enable:
        target_name = clean_name[: -len(".disabled")] if is_currently_disabled else clean_name
    else:
        target_name = clean_name if is_currently_disabled else f"{clean_name}.disabled"

    if target_name == clean_name:
        base_name = clean_name[: -len(".disabled")] if clean_name.endswith(".disabled") else clean_name
        return {"name": target_name, "base_name": base_name, "enabled": enable}

    dst = resolve_within(dp_dir, target_name)
    if dst.exists():
        raise ValueError("i18n:api.datapacks.target_exists")

    os.replace(src, dst)
    base_name = target_name[: -len(".disabled")] if target_name.endswith(".disabled") else target_name
    return {"name": target_name, "base_name": base_name, "enabled": enable}


def _remove_tree_compat(target: Path) -> None:
    def _on_readonly(func, path, _exc_info):
        try:
            os.chmod(path, stat.S_IWRITE)
            func(path)
        except OSError:
            pass

    if sys.version_info >= (3, 12):
        shutil.rmtree(target, onexc=lambda f, p, e: _on_readonly(f, p, e))
    else:
        shutil.rmtree(target, onerror=_on_readonly)


def delete_datapack(server: Any, name: str) -> None:
    """
    EN: Delete a datapack file or directory strictly inside the world's datapacks folder.
    JA: ワールドの datapacks フォルダ境界内でデータパックファイルまたはディレクトリを安全に削除する。
    """
    supported, _ = is_datapacks_supported(getattr(server, "server_type", ""))
    if not supported:
        raise ValueError("i18n:api.datapacks.unsupported_server_type")

    clean_name = sanitize_datapack_entry_name(name)
    _, dp_dir = resolve_datapacks_dir(server)
    server_dir = Path(str(server.directory)).resolve()
    target = resolve_within(dp_dir, clean_name)
    if not target.exists() or target.is_symlink():
        raise FileNotFoundError("i18n:api.datapacks.not_found")
    ensure_no_symlink_ancestors(server_dir, target)

    if target.is_dir():
        _remove_tree_compat(target)
    else:
        target.unlink()


def build_live_datapack_command(server: Any, action: str, name: Optional[str] = None) -> str:
    """
    EN: Construct a validated console command ('reload', 'datapack enable', or 'datapack disable') blocking injection.
    JA: コンソールコマンドインジェクションを遮断し、実在確認済みデータパック向けの安全なコンソールコマンドを構築する。
    """
    supported, _ = is_datapacks_supported(getattr(server, "server_type", ""))
    if not supported:
        raise ValueError("i18n:api.datapacks.unsupported_server_type")

    if action == "reload":
        return "reload"
    if action not in {"enable", "disable"}:
        raise ValueError("i18n:api.datapacks.invalid_action")

    clean_name = sanitize_datapack_entry_name(name or "")
    base_name = clean_name[: -len(".disabled")] if clean_name.endswith(".disabled") else clean_name
    if not _SAFE_LIVE_PACK_RE.match(base_name):
        raise ValueError("i18n:api.datapacks.invalid_name")

    _, dp_dir = resolve_datapacks_dir(server)
    cand_enabled = resolve_within(dp_dir, base_name)
    cand_disabled = resolve_within(dp_dir, f"{base_name}.disabled")
    if not (cand_enabled.exists() or cand_disabled.exists()):
        raise FileNotFoundError("i18n:api.datapacks.not_found")

    return f'datapack {action} "file/{base_name}"'
