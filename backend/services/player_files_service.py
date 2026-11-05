"""
EN: Player data file service managing whitelist, ops, banned players, and user cache JSON files.
JA: ホワイトリスト、OP、BAN プレイヤー、およびユーザーキャッシュ JSON ファイルを管理するプレイヤーファイルサービス。
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any, Optional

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
    #  Bedrock かつ XUID 未解決 ("") の場合のみ partial=True を返す。
    # Java 版は UUID 解決失敗でも uuid="" で登録するが BDS と違い起動時に
    # サーバーが名前解決して補完するため partial 扱いにしない。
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
    #  Java 版は Mojang API で UUID を解決して登録する (空 UUID だと
    # サーバー起動時の ops 適用に失敗するため)。Bedrock は XUID が未取得でも
    # name を残して警告側で partial として扱う。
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
