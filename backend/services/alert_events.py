# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Event recording service correlating server lifecycle and operational events with metric graphs.
JA: サーバーライフサイクルおよび運用イベントを記録し、メトリクス時系列グラフと相関付けるイベント記録サービス。
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

# EN: Event type constants corresponding to analytics.ev_<type> i18n keys.
# JA: analytics.ev_<type> 多言語キーに対応するイベント種別定数。
EVT_SERVER_START = "server.start"
EVT_SERVER_STOP = "server.stop"
EVT_SERVER_RESTART = "server.restart"
EVT_SERVER_CRASH = "server.crash"
EVT_BACKUP_START = "backup.start"
EVT_BACKUP_SUCCESS = "backup.success"
EVT_BACKUP_FAILED = "backup.failed"
EVT_RESTORE_START = "restore.start"
EVT_RESTORE_SUCCESS = "restore.success"
EVT_RESTORE_FAILED = "restore.failed"
EVT_AUTOMATION_EXECUTE = "automation.execute"
EVT_AUDIT = "audit"
# EN: Configuration change and operational maintenance event types for graph markers.
# JA: グラフマーカー表示用の設定変更および保守運用イベント種別。
EVT_CONFIG_MC_VERSION = "config.mc_version"
EVT_CONFIG_MOD = "config.mod"
EVT_CONFIG_SETTINGS = "config.settings"
EVT_CONFIG_JVM_ARGS = "config.jvm_args"
EVT_MAINTENANCE = "maintenance"
EVT_NOTE = "note"

ALL_EVENT_TYPES = (
    EVT_SERVER_START,
    EVT_SERVER_STOP,
    EVT_SERVER_RESTART,
    EVT_SERVER_CRASH,
    EVT_BACKUP_START,
    EVT_BACKUP_SUCCESS,
    EVT_BACKUP_FAILED,
    EVT_RESTORE_START,
    EVT_RESTORE_SUCCESS,
    EVT_RESTORE_FAILED,
    EVT_AUTOMATION_EXECUTE,
    EVT_AUDIT,
    EVT_CONFIG_MC_VERSION,
    EVT_CONFIG_MOD,
    EVT_CONFIG_SETTINGS,
    EVT_CONFIG_JVM_ARGS,
    EVT_MAINTENANCE,
    EVT_NOTE,
)

# EN: Permitted event types for manual user-created marker events.
# JA: ユーザー手動登録が許可されるイベント種別一覧。
CHANGE_EVENT_TYPES = (
    EVT_CONFIG_MC_VERSION,
    EVT_CONFIG_MOD,
    EVT_CONFIG_SETTINGS,
    EVT_CONFIG_JVM_ARGS,
    EVT_MAINTENANCE,
    EVT_NOTE,
)

# EN: In-process short deduplication window in seconds to prevent duplicate event ingestion.
# JA: 重複イベントの多重記録を防ぐためのプロセス内短期デデュープ時間窓（秒）。
_DEDUP_WINDOW_SECONDS = 5.0
_last_emitted: Dict[str, float] = {}


def _dedup_key(
    server_id: Optional[str],
    event_type: str,
    label: str,
    occurred_at: Optional[datetime] = None,
) -> str:
    """
    EN: Generate cache key string for event deduplication including custom event timestamp.
    JA: カスタム発生時刻を含めたイベント重複判定用キャッシュキー文字列を生成する。
    """
    ts_part = occurred_at.isoformat() if occurred_at is not None else ""
    return f"{server_id or ''}|{event_type}|{label}|{ts_part}"


def _is_duplicate(
    server_id: Optional[str],
    event_type: str,
    label: str,
    occurred_at: Optional[datetime] = None,
) -> bool:
    """
    EN: Check whether identical event was recently emitted within deduplication window.
    JA: 同一イベントが直近のデデュープ時間窓内に記録済みか判定する。
    """
    key = _dedup_key(server_id, event_type, label, occurred_at=occurred_at)
    now = time.monotonic()
    last = _last_emitted.get(key)
    if last is not None and (now - last) < _DEDUP_WINDOW_SECONDS:
        return True
    _last_emitted[key] = now
    # 無限増殖を防ぐため古いキーを掃除 (10 分超は破棄)
    if len(_last_emitted) > 4096:
        cutoff = now - 600
        for k in [k for k, v in _last_emitted.items() if v < cutoff]:
            _last_emitted.pop(k, None)
    return False


async def emit_event(
    event_type: str,
    *,
    server_id: Optional[str] = None,
    label: str = "",
    detail: Optional[Dict[str, Any]] = None,
    occurred_at: Optional[datetime] = None,
    created_by: Optional[str] = None,
    source: str = "auto",
) -> None:
    """
    EN: Asynchronously record a single metric timeline event with sanitized detail payload.
    JA: マスク処理済みの詳細情報を含め、単一のメトリクス時系列イベントを非同期に記録する。
    """
    try:
        if source != "manual" and _is_duplicate(server_id, event_type, label, occurred_at=occurred_at):
            return
        from database import AsyncSessionLocal
        from models import ServerMetricEvent
        from sqlalchemy.exc import IntegrityError  # 遅延 import (純粋関数の単体テストで依存を要求しない)

        from services.audit_service import sanitize_detail

        at = occurred_at or datetime.now(timezone.utc)
        if at.tzinfo is None:
            at = at.replace(tzinfo=timezone.utc)
        safe_detail = sanitize_detail(detail) if detail else "{}"
        if not safe_detail:
            safe_detail = "{}"

        row = ServerMetricEvent(
            id=str(uuid.uuid4()),
            server_id=server_id,
            event_type=event_type[:32],
            label=str(label or "")[:256],
            detail=safe_detail,
            occurred_at=at,
            # EN: Record creator identity and source origin for audit attribution.
            # JA: 監査証跡用に作成者識別子および発生元区分を記録。
            created_by=(created_by or "system")[:64],
            source=(source or "auto")[:16],
        )
        async with AsyncSessionLocal() as db:
            try:
                db.add(row)
                await db.commit()
                try:
                    from services.event_bus import event_bus

                    event_bus.publish_sync(
                        "dashboard_alerts",
                        "dashboard.summary",
                        server_id=server_id,
                        payload={"event_type": event_type[:32], "label": str(label or "")[:256]},
                    )
                except Exception:  # noqa: BLE001
                    pass
            except IntegrityError:
                # (server_id, event_type, occurred_at) 一意制約違反 = 重複イベント。
                await db.rollback()
            except Exception as exc:  # noqa: BLE001
                await db.rollback()
                logger.debug("event insert failed (%s): %s", event_type, str(exc))
    except Exception as exc:  # noqa: BLE001
        logger.debug("emit_event failed (%s): %s", event_type, str(exc))


def emit_event_bg(event_type: str, **kwargs: Any) -> None:
    """
    EN: Fire-and-forget helper dispatching emit_event from synchronous execution contexts.
    JA: 同期実行コンテキストから emit_event を安全に非同期タスクとして発火する。
    """
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(emit_event(event_type, **kwargs))
    except RuntimeError:
        try:
            asyncio.run(emit_event(event_type, **kwargs))
        except Exception:  # noqa: BLE001
            pass


def serialize_event(row: Any) -> Dict[str, Any]:
    """
    EN: Serialize ORM event record into API response dictionary with UTC ISO timestamp.
    JA: ORM イベントレコードを UTC ISO 時刻形式の API 応答辞書へシリアライズする。
    """
    at = row.occurred_at
    if at is not None:
        if at.tzinfo is None:
            at = at.replace(tzinfo=timezone.utc)
        else:
            at = at.astimezone(timezone.utc)
    try:
        detail = json.loads(row.detail) if row.detail else {}
        if not isinstance(detail, dict):
            detail = {}
    except (TypeError, json.JSONDecodeError):
        detail = {}
    return {
        "id": row.id,
        "server_id": row.server_id,
        "event_type": row.event_type,
        "label": row.label or "",
        "detail": detail,
        "occurred_at": at.isoformat() if at else None,
        "created_by": getattr(row, "created_by", "system") or "system",
        "source": getattr(row, "source", "auto") or "auto",
    }
