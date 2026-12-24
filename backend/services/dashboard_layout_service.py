# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Service managing dashboard widget catalog definitions, presets, validation, and per-user DB persistence.
JA: ダッシュボードウィジェット一覧、プリセット定義、レイアウト検証、およびユーザー別 DB 保存を管理するサービス。
"""

from __future__ import annotations

import json
from typing import Any, Iterable, Optional

from fastapi import HTTPException
from models import User
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

VALID_WIDGET_WIDTHS: tuple[str, ...] = ("full", "half")

# EN: Ordered canonical widget catalog defining default visibility and responsive grid span.
# JA: 各ウィジェットの識別子・初期表示状態・既定幅を定義する正規カタログ。
WIDGET_CATALOG: tuple[dict[str, Any], ...] = (
    {"id": "triage", "default_enabled": True, "default_width": "full"},
    {"id": "live_servers", "default_enabled": True, "default_width": "full"},
    {"id": "away_digest", "default_enabled": True, "default_width": "half"},
    {"id": "next_steps", "default_enabled": True, "default_width": "half"},
    {"id": "kpi_host", "default_enabled": False, "default_width": "full"},
    {"id": "backup_schedule", "default_enabled": False, "default_width": "half"},
    {"id": "activity_timeline", "default_enabled": False, "default_width": "half"},
    {"id": "quick_actions", "default_enabled": False, "default_width": "full"},
    {"id": "online_players", "default_enabled": False, "default_width": "half"},
    {"id": "storage_breakdown", "default_enabled": False, "default_width": "half"},
    {"id": "services_host", "default_enabled": False, "default_width": "half"},
    {"id": "port_map", "default_enabled": False, "default_width": "half"},
)

WIDGET_BY_ID: dict[str, dict[str, Any]] = {item["id"]: item for item in WIDGET_CATALOG}
VALID_WIDGET_IDS: frozenset[str] = frozenset(WIDGET_BY_ID.keys())

# EN: Curated preset configurations selectable in dashboard edit mode.
# JA: 編集モードからワンクリック適用できる用途別プリセット構成。
DASHBOARD_PRESETS: dict[str, dict[str, Any]] = {
    "home": {"order": [(item["id"], item["default_width"]) for item in WIDGET_CATALOG if item["default_enabled"]]},
    "cockpit": {
        "order": [
            ("triage", "full"),
            ("kpi_host", "full"),
            ("live_servers", "full"),
            ("backup_schedule", "half"),
            ("activity_timeline", "half"),
            ("quick_actions", "full"),
        ]
    },
    "monitoring": {
        "order": [
            ("triage", "full"),
            ("kpi_host", "full"),
            ("live_servers", "full"),
            ("online_players", "half"),
            ("storage_breakdown", "half"),
            ("port_map", "half"),
        ]
    },
    "minimal": {
        "order": [
            ("triage", "full"),
            ("kpi_host", "full"),
            ("live_servers", "full"),
        ]
    },
    "all": {
        "order": [(item["id"], item["default_width"]) for item in WIDGET_CATALOG],
    },
}


def default_dashboard_layout() -> list[dict[str, Any]]:
    """
    EN: Return the layout for accounts that never customized theirs: the essentials shown, everything else available.
    JA: 配置を変更したことのないアカウント向けのレイアウト。基本の項目だけを表示し、ほかは追加できる状態にする。
    """
    return [
        {
            "id": item["id"],
            "enabled": bool(item["default_enabled"]),
            "width": item["default_width"],
        }
        for item in WIDGET_CATALOG
    ]


def preset_dashboard_layout(preset_id: str) -> list[dict[str, Any]]:
    """
    EN: Build a normalized full widget layout matching a named dashboard preset.
    JA: 指定されたプリセット名に対応する正規化済みウィジェットレイアウトを生成する。
    """
    spec = DASHBOARD_PRESETS.get(preset_id)
    if spec is None:
        raise HTTPException(400, detail="i18n:dashboard.error_invalid_preset")

    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for wid, width in spec["order"]:
        if wid in WIDGET_BY_ID and wid not in seen:
            out.append({"id": wid, "enabled": True, "width": width})
            seen.add(wid)

    for item in WIDGET_CATALOG:
        wid = item["id"]
        if wid not in seen:
            out.append({"id": wid, "enabled": False, "width": item["default_width"]})
    return out


def normalize_dashboard_layout(raw: Any) -> list[dict[str, Any]]:
    """
    EN: Sanitize persisted or user-submitted widget layout entries, falling back cleanly to defaults.
    JA: 保存済みまたは送信されたレイアウト配列を検証・重複排除し、未記載ウィジェットを末尾補完する。
    """
    if isinstance(raw, str):
        stripped = raw.strip()
        if not stripped:
            return default_dashboard_layout()
        try:
            raw = json.loads(stripped)
        except Exception:  # noqa: BLE001
            return default_dashboard_layout()

    if isinstance(raw, dict):
        raw = raw.get("items")

    if not isinstance(raw, list) or len(raw) == 0:
        return default_dashboard_layout()

    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        wid = str(entry.get("id") or "").strip()
        meta = WIDGET_BY_ID.get(wid)
        if meta is None or wid in seen:
            continue
        seen.add(wid)
        raw_width = str(entry.get("width") or meta["default_width"]).strip()
        width = raw_width if raw_width in VALID_WIDGET_WIDTHS else meta["default_width"]
        out.append(
            {
                "id": wid,
                "enabled": bool(entry.get("enabled", False)),
                "width": width,
            }
        )

    if not out:
        return default_dashboard_layout()

    for item in WIDGET_CATALOG:
        wid = item["id"]
        if wid not in seen:
            out.append({"id": wid, "enabled": False, "width": item["default_width"]})
    return out


def get_catalog_items() -> list[dict[str, Any]]:
    """
    EN: Return catalog metadata for every available dashboard widget.
    JA: 利用可能な全ダッシュボードウィジェットの定義メタデータを返す。
    """
    return [dict(item) for item in WIDGET_CATALOG]


def get_preset_ids() -> list[str]:
    """
    EN: Return ordered list of supported preset identifiers.
    JA: 利用可能なダッシュボードプリセット識別子一覧を返す。
    """
    return list(DASHBOARD_PRESETS.keys())


def get_user_dashboard_layout(user: User) -> list[dict[str, Any]]:
    """
    EN: Read and normalize the persisted dashboard layout for a user account.
    JA: 指定ユーザーに保存されているダッシュボードレイアウトを読み込み正規化して返す。
    """
    raw = getattr(user, "dashboard_layout_json", "") or ""
    return normalize_dashboard_layout(raw)


async def save_user_dashboard_layout(
    db: AsyncSession,
    user: User,
    *,
    items: Optional[Iterable[Any]] = None,
    preset: Optional[str] = None,
) -> list[dict[str, Any]]:
    """
    EN: Validate and persist a custom dashboard layout or preset for the active user.
    JA: ログイン中ユーザーのカスタム配置またはプリセット適用結果を検証し DB へ保存する。
    """
    if preset is not None:
        normalized = preset_dashboard_layout(preset.strip())
    elif items is not None:
        item_dicts = [
            entry.model_dump() if hasattr(entry, "model_dump") else dict(entry)
            for entry in items
        ]
        # EN: Reject payloads containing zero recognized widget identifiers.
        # JA: 有効なウィジェット ID が 1 件も含まれない不正ペイロードを拒否する。
        if not any(str(e.get("id") or "").strip() in VALID_WIDGET_IDS for e in item_dicts if isinstance(e, dict)):
            raise HTTPException(400, detail="i18n:dashboard.error_invalid_layout")
        normalized = normalize_dashboard_layout(item_dicts)
    else:
        raise HTTPException(400, detail="i18n:dashboard.error_invalid_layout")

    db_user = (await db.execute(select(User).where(User.id == user.id))).scalar_one_or_none()
    if db_user is None:
        raise HTTPException(404, detail="i18n:users.error_not_found")

    db_user.dashboard_layout_json = json.dumps(normalized, ensure_ascii=False)
    await db.commit()
    await db.refresh(db_user)
    if user is not db_user and hasattr(user, "dashboard_layout_json"):
        user.dashboard_layout_json = db_user.dashboard_layout_json
    return normalized
