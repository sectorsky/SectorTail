# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Player data file service managing whitelist, ops, banned players, and user cache JSON files.
JA: ホワイトリスト、OP、BAN プレイヤー、およびユーザーキャッシュ JSON ファイルを管理するプレイヤーファイルサービス。
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import httpx


def _read_json(path: Path, default: list[Any] | None = None) -> list[Any]:
    default = [] if default is None else default
    if not path.exists():
        return list(default)
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, list) else list(default)
    except Exception:  # noqa: BLE001
        backup = path.with_name(path.name + f".corrupt-{os.getpid()}")
        try:
            shutil.copy2(path, backup)
        except OSError:
            pass
        return list(default)


def _atomic_write_json(path: Path, data: list[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


async def resolve_uuid(name: str) -> Optional[str]:
    try:
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.get(f"https://api.mojang.com/users/profiles/minecraft/{name}")
            if r.status_code == 200:
                return r.json().get("id")
    except httpx.HTTPError:
        pass
    return None


def _find(data, name):
    return next((x for x in data if str(x.get("name", "")).lower() == name.lower()), None)


def _bedrock_xuid_map(directory: str | Path) -> dict[str, str]:
    """
    EN: Build a lowercase player name to XUID lookup map from existing Bedrock JSON files.
    JA: 既存の Bedrock JSON ファイルから小文字プレイヤー名と XUID の対応マップを構築する。
    """
    mapping: dict[str, str] = {}
    base = Path(directory)
    for fname in ("allowlist.json", "whitelist.json", "permissions.json", "banned-players.json"):
        for entry in _read_json(base / fname):
            if not isinstance(entry, dict):
                continue
            name = str(entry.get("name") or "").strip()
            xuid = str(entry.get("xuid") or "").strip()
            if name and xuid and xuid != "0":
                mapping[name.lower()] = xuid
    return mapping


async def add_to_whitelist(directory, is_bedrock, name):
    p = Path(directory) / ("allowlist.json" if is_bedrock else "whitelist.json")
    data = _read_json(p)
    if _find(data, name):
        return False
    xuid = _bedrock_xuid_map(directory).get(name.lower(), "") if is_bedrock else ""
    entry = (
        {"name": name, "xuid": xuid, "ignoresPlayerLimit": False}
        if is_bedrock
        else {"name": name, "uuid": await resolve_uuid(name) or ""}
    )
    data.append(entry)
    _atomic_write_json(p, data)
    # EN: Return partial=True only for Bedrock when XUID cannot be resolved.
    # JA: Bedrock において XUID が未解決 ("") の場合のみ partial=True を返す。
    return bool(is_bedrock and not entry["xuid"])


def remove_from_whitelist(directory, is_bedrock, name):
    p = Path(directory) / ("allowlist.json" if is_bedrock else "whitelist.json")
    data = _read_json(p)
    out = [x for x in data if str(x.get("name", "")).lower() != name.lower()]
    if len(out) == len(data):
        return False
    _atomic_write_json(p, out)
    return True


async def add_ban(directory, is_bedrock, name, reason=""):
    p = Path(directory) / "banned-players.json"
    data = _read_json(p)
    if _find(data, name):
        return True
    if is_bedrock:
        xuid = _bedrock_xuid_map(directory).get(name.lower(), "")
        if xuid and any(str(x.get("xuid") or "").strip() == xuid for x in data if isinstance(x, dict)):
            return True
        entry = {
            "uuid": "",
            "xuid": xuid,
            "name": name,
            "reason": reason or "Banned by operator",
            "source": "SectorTail",
            "created": "",
            "expires": "forever",
        }
    else:
        resolved_uuid = await resolve_uuid(name) or ""
        if resolved_uuid and any(str(x.get("uuid") or "").strip() == resolved_uuid for x in data if isinstance(x, dict)):
            return True
        entry = {
            "uuid": resolved_uuid,
            "name": name,
            "reason": reason or "Banned by operator",
            "source": "SectorTail",
            "created": "",
            "expires": "forever",
        }
    data.append(entry)
    _atomic_write_json(p, data)
    return True


def remove_ban(directory, is_bedrock, name):
    p = Path(directory) / "banned-players.json"
    data = _read_json(p)
    target_lower = name.lower()
    xuid_match = _bedrock_xuid_map(directory).get(target_lower, "") if is_bedrock else ""
    out = [
        x
        for x in data
        if not (
            str(x.get("name", "")).lower() == target_lower
            or (xuid_match and str(x.get("xuid") or "").strip() == xuid_match)
        )
    ]
    _atomic_write_json(p, out)
    return len(out) != len(data)


def list_ops(directory, is_bedrock) -> list[dict[str, Any]]:
    """
    EN: List operator entries from ops.json (Java) or permissions.json (Bedrock), enriching names via XUID hints.
    JA: ops.json（Java）または permissions.json（Bedrock）から OP 一覧を取得し、XUID ヒントからプレイヤー名を補完する。
    """
    p = Path(directory) / ("permissions.json" if is_bedrock else "ops.json")
    data = _read_json(p)
    if not is_bedrock:
        return [entry for entry in data if isinstance(entry, dict)]

    # EN: Reverse-map known XUIDs from allowlist/permissions so native BDS entries without names remain readable.
    # JA: BDS 本体が名前なしで記録した permissions.json エントリも表示できるよう、XUID からプレイヤー名を逆引き補完する。
    reverse_xuid: dict[str, str] = {}
    for pname, pxuid in _bedrock_xuid_map(directory).items():
        if pxuid and pxuid not in reverse_xuid:
            reverse_xuid[pxuid] = pname
    base = Path(directory)
    for fname in ("allowlist.json", "whitelist.json", "permissions.json"):
        for raw in _read_json(base / fname):
            if isinstance(raw, dict):
                r_name = str(raw.get("name") or "").strip()
                r_xuid = str(raw.get("xuid") or "").strip()
                if r_name and r_xuid:
                    reverse_xuid[r_xuid] = r_name

    ops: list[dict[str, Any]] = []
    for entry in data:
        if not isinstance(entry, dict):
            continue
        if str(entry.get("permission") or "").lower() != "operator":
            continue
        xuid = str(entry.get("xuid") or "").strip()
        name = str(entry.get("name") or "").strip() or reverse_xuid.get(xuid, "")
        ops.append(
            {
                "name": name or xuid,
                "xuid": xuid,
                "permission": "operator",
                "level": 4,
            }
        )
    return ops


async def add_op(directory, is_bedrock, name, level=4, bypasses_player_limit=False):
    """
    EN: Grant persistent operator privileges to a player in ops.json (Java) or permissions.json (Bedrock).
    JA: ops.json（Java）または permissions.json（Bedrock）へ永続 OP 権限エントリを追加する。
    """
    resolved_level = max(1, min(4, int(level)))
    p = Path(directory) / ("permissions.json" if is_bedrock else "ops.json")
    data = _read_json(p)
    if is_bedrock:
        resolved_xuid = _bedrock_xuid_map(directory).get(name.lower(), "")
        for entry in data:
            if not isinstance(entry, dict):
                continue
            same_name = str(entry.get("name") or "").lower() == name.lower()
            same_xuid = bool(resolved_xuid and str(entry.get("xuid") or "").strip() == resolved_xuid)
            if same_name or same_xuid:
                if str(entry.get("permission") or "").lower() == "operator":
                    return False
                entry["permission"] = "operator"
                if name and not entry.get("name"):
                    entry["name"] = name
                if resolved_xuid and not entry.get("xuid"):
                    entry["xuid"] = resolved_xuid
                _atomic_write_json(p, data)
                return True
        # EN: Track offline operators by name when XUID is unavailable so multiple offline Bedrock OPs can coexist.
        # JA: XUID 未解決時は空文字重複ではなく名前ベースで一意管理し、複数人のオフライン Bedrock OP 登録を許容する。
        data.append({"permission": "operator", "xuid": resolved_xuid, "name": name})
        _atomic_write_json(p, data)
        return True

    if _find(data, name):
        return False
    resolved_uuid = await resolve_uuid(name) or ""
    if resolved_uuid and any(str(x.get("uuid") or "").strip() == resolved_uuid for x in data if isinstance(x, dict)):
        return False
    entry = {
        "uuid": resolved_uuid,
        "name": name,
        "level": resolved_level,
        "bypassesPlayerLimit": bool(bypasses_player_limit),
    }
    data.append(entry)
    _atomic_write_json(p, data)
    return True


def update_op_level(
    directory,
    is_bedrock: bool,
    name: str,
    level: int,
    bypasses_player_limit: Optional[bool] = None,
) -> bool:
    """
    EN: Update Java operator permission level (1-4) and player limit bypass flag in ops.json.
    JA: Java サーバーの ops.json における既存 OP の権限レベル（1-4）および人数上限バイパス設定を更新する。
    """
    if is_bedrock:
        return False
    resolved_level = int(level)
    if not 1 <= resolved_level <= 4:
        raise ValueError("OP level must be between 1 and 4")
    p = Path(directory) / "ops.json"
    data = _read_json(p)
    target_lower = name.strip().lower()
    updated = False
    for entry in data:
        if not isinstance(entry, dict):
            continue
        if str(entry.get("name") or "").strip().lower() == target_lower:
            entry["level"] = resolved_level
            if bypasses_player_limit is not None:
                entry["bypassesPlayerLimit"] = bool(bypasses_player_limit)
            updated = True
            break
    if not updated:
        return False
    _atomic_write_json(p, data)
    return True


def list_ip_bans(directory) -> list[dict[str, Any]]:
    """
    EN: Return persistent Java IP ban records from banned-ips.json.
    JA: banned-ips.json から永続化された Java サーバーの IP BAN 一覧を取得する。
    """
    p = Path(directory) / "banned-ips.json"
    return [entry for entry in _read_json(p) if isinstance(entry, dict)]


def add_ip_ban(directory, ip: str, reason: str = "") -> bool:
    """
    EN: Add a canonicalized IPv4/IPv6 ban entry to banned-ips.json if not already present.
    JA: 正規化した IPv4/IPv6 アドレスを banned-ips.json に追加する（既登録の場合は False）。
    """
    canonical = str(ipaddress.ip_address(ip.strip()))
    p = Path(directory) / "banned-ips.json"
    data = _read_json(p)
    if any(isinstance(entry, dict) and str(entry.get("ip") or "").strip() == canonical for entry in data):
        return False
    data.append(
        {
            "ip": canonical,
            "created": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S +0000"),
            "source": "SectorTail",
            "expires": "forever",
            "reason": reason.strip() or "Banned by an operator.",
        }
    )
    _atomic_write_json(p, data)
    return True


def remove_ip_ban(directory, ip: str) -> bool:
    """
    EN: Remove a canonicalized IPv4/IPv6 entry from banned-ips.json.
    JA: banned-ips.json から指定された IPv4/IPv6 エントリを削除する。
    """
    raw = ip.strip()
    try:
        canonical = str(ipaddress.ip_address(raw))
    except ValueError:
        canonical = raw
    p = Path(directory) / "banned-ips.json"
    data = _read_json(p)
    out = [
        entry
        for entry in data
        if not (
            isinstance(entry, dict)
            and str(entry.get("ip") or "").strip() in {canonical, raw}
        )
    ]
    if len(out) == len(data):
        return False
    _atomic_write_json(p, out)
    return True


def remove_op(directory, is_bedrock, name):
    p = Path(directory) / ("permissions.json" if is_bedrock else "ops.json")
    data = _read_json(p)
    target_lower = name.lower()
    if is_bedrock:
        resolved_xuid = _bedrock_xuid_map(directory).get(target_lower, "")
        out = []
        removed = False
        for x in data:
            if not isinstance(x, dict):
                out.append(x)
                continue
            x_name = str(x.get("name") or "").lower()
            x_xuid = str(x.get("xuid") or "").strip()
            is_op = str(x.get("permission") or "").lower() == "operator"
            matches = (x_name == target_lower) or (x_xuid == name) or (bool(resolved_xuid) and x_xuid == resolved_xuid)
            if matches and is_op:
                removed = True
                continue
            out.append(x)
        if not removed:
            return False
        _atomic_write_json(p, out)
        return True

    out = [x for x in data if not (isinstance(x, dict) and str(x.get("name", "")).lower() == target_lower)]
    if len(out) == len(data):
        return False
    _atomic_write_json(p, out)
    return True


def normalize_item_id(raw_id: Optional[str]) -> str:
    """
    EN: Normalize raw item identifier to canonical namespaced format (e.g., 'minecraft:diamond_sword').
    JA: 生のアイテム識別子を標準的な名前空間付き形式（例: 'minecraft:diamond_sword'）に正規化する。
    """
    if not raw_id:
        return "minecraft:air"
    cleaned = str(raw_id).strip().lower()
    if not cleaned:
        return "minecraft:air"
    if ":" in cleaned:
        return cleaned
    return f"minecraft:{cleaned}"


def format_item_display_name(item_id: str) -> str:
    """
    EN: Convert item ID into human-readable English title case display name.
    JA: アイテムIDから人間が読みやすいタイトルの英語表示名を生成する。
    """
    path_part = item_id.split(":", 1)[1] if ":" in item_id else item_id
    words = path_part.replace("_", " ").split()
    return " ".join(w.capitalize() for w in words)


def compute_item_render_hash(
    item_id: str,
    sub_type_key: Optional[str] = None,
    tint_color: Optional[str] = None,
    has_glint: bool = False,
    trim: Optional[Dict[str, Any]] = None,
) -> str:
    """
    EN: Compute deterministic hash representing visual appearance (model, tint, trim, glint).
    JA: 外見（モデル、染色、トリム装飾、輝き状態）を一意かつ決定論的に識別するハッシュを算出する。
    """
    trim_pattern = ""
    trim_material = ""
    if isinstance(trim, dict):
        trim_pattern = str(trim.get("pattern", ""))
        trim_material = str(trim.get("material", ""))

    payload = "|".join(
        [
            "v2",
            item_id.lower(),
            str(sub_type_key or "").lower(),
            str(tint_color or "").lower(),
            "glint" if has_glint else "plain",
            trim_pattern.lower(),
            trim_material.lower(),
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def build_item_icon_url(item_id: str) -> str:
    """
    EN: Build standard asset URL endpoint path for the item icon texture.
    JA: アイテムアイコンのテクスチャを取得するための標準アセットURLパスを生成する。
    """
    clean_id = normalize_item_id(item_id)
    if ":" in clean_id:
        ns, name = clean_id.split(":", 1)
        return f"/api/assets/items/{ns}/{name}.png"
    return f"/api/assets/items/minecraft/{clean_id}.png"


def enrich_item_metadata(item_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    EN: Enrich parsed item summary with resolved display name, icon URL, and render hash.
    JA: 解析済みアイテム要約に表示名補完、アイコンURL、レンダリングハッシュを付与して拡張する。
    """
    raw_id = str(item_data.get("raw_id") or item_data.get("id") or item_data.get("item_id") or "minecraft:air")
    item_id = normalize_item_id(raw_id)
    item_data["item_id"] = item_id
    item_data["raw_id"] = raw_id
    if not item_data.get("id"):
        item_data["id"] = item_id

    custom_name = item_data.get("custom_name")
    if not item_data.get("display_name"):
        item_data["display_name"] = custom_name if custom_name else format_item_display_name(item_id)

    if not item_data.get("icon_url"):
        item_data["icon_url"] = build_item_icon_url(item_id)

    if not item_data.get("render_hash"):
        item_data["render_hash"] = compute_item_render_hash(
            item_id=item_id,
            sub_type_key=item_data.get("sub_type_key"),
            tint_color=item_data.get("tint_color"),
            has_glint=bool(item_data.get("has_glint")),
            trim=item_data.get("trim") if isinstance(item_data.get("trim"), dict) else None,
        )

    return item_data
