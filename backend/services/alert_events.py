"""[第4回追加: 監査 Phase2 / 改修6] メトリクス時系列と相関させるイベント記録サービス。

イベント種別 (event_type):
  server.start / server.stop / server.restart / server.crash /
  backup.start / backup.success / backup.failed /
  restore.start / restore.success / restore.failed /
  scheduler.execute / audit

設計:
  - 発生時刻は全て UTC (timezone-aware) で保存する (改修6)。
    表示タイムゾーンへの変換はフロントエンド側 (Intl) で行う。
  - (server_id, event_type, occurred_at) の複合一意制約で
    「同一イベントの重複記録」(改修10 テスト対象) を DB 層で防ぐ。
  - 追加でプロセス内の短期デデュープ窓 (既定5秒) を持ち、
    ルーター直接フックとウォッチャー (status 遷移検出) が
    同一事象を二重に記録するのを吸収する。
  - 記録に失敗しても本体処理 (起動 / 停止 / バックアップ等) を
    失敗させないよう、例外はログ出力のみに留める。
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

# イベント種別の定数 (i18n キー analytics.ev_<type> と対応)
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
EVT_SCHEDULER_EXECUTE = "scheduler.execute"
EVT_AUDIT = "audit"
# [第5回追加: 改修7] 変更イベント (グラフマーカー)。Minecraft 版変更 /
# MOD 変更 / 設定変更 / JVM 引数変更 / 保守作業 / メモ。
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
    EVT_SCHEDULER_EXECUTE,
    EVT_AUDIT,
    EVT_CONFIG_MC_VERSION,
    EVT_CONFIG_MOD,
    EVT_CONFIG_SETTINGS,
    EVT_CONFIG_JVM_ARGS,
    EVT_MAINTENANCE,
    EVT_NOTE,
)

# [改修7] 手動登録 (POST /api/metrics/{id}/events) で許可する種別。
# 自動系イベント (server.start 等) の偽装を防ぐため変更系のみ許可する。
CHANGE_EVENT_TYPES = (
    EVT_CONFIG_MC_VERSION,
    EVT_CONFIG_MOD,
    EVT_CONFIG_SETTINGS,
    EVT_CONFIG_JVM_ARGS,
    EVT_MAINTENANCE,
    EVT_NOTE,
)

# プロセス内デデュープ窓 (秒)。同一 (server, type) のイベントを
# この時間内に再度記録しようとした場合はスキップする。
_DEDUP_WINDOW_SECONDS = 5.0
_last_emitted: Dict[str, float] = {}


def _dedup_key(server_id: Optional[str], event_type: str, label: str) -> str:
    return f"{server_id or ''}|{event_type}|{label}"


def _is_duplicate(server_id: Optional[str], event_type: str, label: str) -> bool:
    key = _dedup_key(server_id, event_type, label)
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
    """イベントを 1 件記録する (独立セッション・非同期・例外安全)。

    detail に秘密情報 (トークン / パスワード等) を含めてはならない。
    呼び出し側は audit_service.sanitize_detail と同じ方針でマスク済みの
    値だけを渡すこと (本関数内でもキー名ベースの簡易マスクを行う)。
    """
    try:
        if _is_duplicate(server_id, event_type, label):
            return
        from sqlalchemy.exc import IntegrityError  # 遅延 import (純粋関数の単体テストで依存を要求しない)

        from database import AsyncSessionLocal
        from models import ServerMetricEvent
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
            # [改修7] 監査可能性: 作成者 (自動記録は system) と作成元を記録。
            created_by=(created_by or "system")[:64],
            source=(source or "auto")[:16],
        )
        async with AsyncSessionLocal() as db:
            try:
                db.add(row)
                await db.commit()
            except IntegrityError:
                # (server_id, event_type, occurred_at) 一意制約違反 = 重複イベント。
                await db.rollback()
            except Exception as exc:  # noqa: BLE001
                await db.rollback()
                logger.debug("event insert failed (%s): %s", event_type, exc)
    except Exception as exc:  # noqa: BLE001
        logger.debug("emit_event failed (%s): %s", event_type, exc)


def emit_event_bg(event_type: str, **kwargs: Any) -> None:
    """同期コンテキストからイベントを発火する (fire-and-forget)。

    実行中のイベントループがあればそこにタスクを積む。
    ループが無い (テスト等) 場合は新規ループで実行する。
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
    """ORM 行を API 応答用の dict へ変換する (UTC ISO 時刻)。"""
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
