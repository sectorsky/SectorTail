"""
EN: Player data file service managing whitelist, ops, banned players, and user cache JSON files.
JA: ホワイトリスト、OP、BAN プレイヤー、およびユーザーキャッシュ JSON ファイルを管理するプレイヤーファイルサービス。
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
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


async def add_to_whitelist(directory, is_bedrock, name):
    p = Path(directory) / ("allowlist.json" if is_bedrock else "whitelist.json")
    data = _read_json(p)
    if _find(data, name):
        return False
    entry = (
        {"name": name, "xuid": "", "ignoresPlayerLimit": False}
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
    _atomic_write_json(p, out)
    return len(out) != len(data)


async def add_ban(directory, is_bedrock, name, reason=""):
    if is_bedrock:
        return False
    p = Path(directory) / "banned-players.json"
    data = _read_json(p)
    if _find(data, name):
        return True
    data.append(
        {
            "uuid": await resolve_uuid(name) or "",
            "name": name,
            "reason": reason or "Banned by operator",
            "source": "SectorTail",
            "created": "",
            "expires": "forever",
        }
    )
    _atomic_write_json(p, data)
    return True


def remove_ban(directory, is_bedrock, name):
    if is_bedrock:
        return False
    p = Path(directory) / "banned-players.json"
    data = _read_json(p)
    out = [x for x in data if str(x.get("name", "")).lower() != name.lower()]
    _atomic_write_json(p, out)
    return True


async def add_op(directory, is_bedrock, name, level=4):
    p = Path(directory) / ("permissions.json" if is_bedrock else "ops.json")
    data = _read_json(p)
    if _find(data, name) or (
        is_bedrock and any(x.get("xuid") == "" and x.get("permission") == "operator" for x in data)
    ):
        return False
    # EN: Resolve UUID for Java via Mojang API; keep unresolved name for Bedrock.
    # JA: Java 版は Mojang API で UUID を解決して登録し、Bedrock は名前を保持する。
    if is_bedrock:
        entry = {"permission": "operator", "xuid": "", "name": name}
    else:
        entry = {"uuid": await resolve_uuid(name) or "", "name": name, "level": level, "bypassesPlayerLimit": False}
    data.append(entry)
    _atomic_write_json(p, data)
    return True


def remove_op(directory, is_bedrock, name):
    p = Path(directory) / ("permissions.json" if is_bedrock else "ops.json")
    data = _read_json(p)
    out = [x for x in data if str(x.get("name", "")).lower() != name.lower()]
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
