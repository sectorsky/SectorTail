# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Alert evaluation engine daemon managing evaluation loops, incident lifecycles, and automated actions.
JA: 評価ループ、インシデントライフサイクル、および自動アクションを統括するアラート常駐エンジンサービス。
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# 評価間隔の設定キーと既定値 (app_settings で上書き可能、最低 10 秒)
EVAL_INTERVAL_KEY = "alert_eval_interval_seconds"
DEFAULT_EVAL_INTERVAL_SECONDS = 30
MIN_EVAL_INTERVAL_SECONDS = 10

# 1 回の評価で読み込むサンプル上限 (長期 duration でもメモリを保護)
SAMPLE_FETCH_LIMIT = 4000
# 違反判定に必要な最小遡り幅 (秒)。duration + 10 サンプル分か 10 分の大きい方。
MIN_LOOKBACK_SECONDS = 600
# 手動再起動実行のクールダウン (秒)。監査ログで永続的に判定する。
RESTART_EXECUTE_COOLDOWN_SECONDS = 300

OPEN_STATUSES = ("open", "acknowledged", "in_progress")
DERIVED_METRICS = ("uptime_percent", "missing_rate_percent")

# EN: Permitted incident lifecycle status transitions (resolved/suppressed are terminal states).
# JA: インシデント状態遷移の許可マップ（resolved / suppressed は終端状態）。
STATUS_TRANSITIONS: Dict[str, set] = {
    "open": {"acknowledged", "in_progress", "resolved", "suppressed"},
    "acknowledged": {"in_progress", "resolved", "suppressed"},
    "in_progress": {"resolved", "suppressed"},
    "resolved": set(),
    "suppressed": set(),
}


def is_valid_transition(current: str, new: str) -> bool:
    """
    EN: Check whether incident status transition from current to new status is valid.
    JA: 現在のステータスから新しいステータスへの遷移が有効か判定する。
    """
    return new in STATUS_TRANSITIONS.get(current, set())


# プロセス内補助状態: (rule_id, server_id) -> 派生指標の違反開始 epoch。
# 再起動で失われても open インシデントが DB に残るため安全性に影響しない。
_derived_breach_since: Dict[tuple, float] = {}
# イベントウォッチャー用の前回ステータス (server_id -> status)
_prev_server_status: Dict[str, str] = {}

_engine_task: Optional[asyncio.Task] = None


def _utc(dt: Optional[datetime]) -> Optional[datetime]:
    """
    EN: Normalize datetime object to timezone-aware UTC.
    JA: 日時オブジェクトをタイムゾーン付き UTC に正規化する。
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _iso(dt: Optional[datetime]) -> str:
    dt = _utc(dt)
    return dt.isoformat() if dt else ""


def parse_rule_channels(rule: Any) -> List[str]:
    """
    EN: Return validated list of notification channels for rule, discarding unknown channels.
    JA: ルールの通知チャネルを検証済みリストとして返す（未知のチャネルは除外）。
    """
    from services.alert_notify import ALL_CHANNELS

    try:
        raw = json.loads(rule.channels) if rule.channels else []
        if not isinstance(raw, list):
            return ["web"]
        channels = [str(c) for c in raw if str(c) in ALL_CHANNELS]
        return channels or ["web"]
    except (TypeError, json.JSONDecodeError):
        return ["web"]


def parse_rule_action(rule: Any) -> str:
    try:
        cfg = json.loads(rule.action_config) if rule.action_config else {}
        if isinstance(cfg, dict):
            action = str(cfg.get("action", "none"))
            if action in ("none", "warning", "backup_proposal", "restart_proposal"):
                return action
    except (TypeError, json.JSONDecodeError):
        pass
    return "none"


def schedule_allows(rule: Any, now: datetime) -> bool:
    """ルールの評価スケジュール (UTC 基準) を評価する純粋関数的判定。

    schedule_config JSON:
      {"enabled": bool, "start_minute": int|null, "end_minute": int|null,
       "weekdays": [0..6] | null}
    - 時刻は UTC の「時刻帯」(分) で指定する。ローカル TZ に変換しないため
      DST の影響を受けない。
    - start > end の場合は日跨ぎ (例: 22:00-06:00) として評価する。
    """
    try:
        cfg = json.loads(rule.schedule_config) if rule.schedule_config else {}
    except (TypeError, json.JSONDecodeError):
        return True
    if not isinstance(cfg, dict) or not cfg.get("enabled"):
        return True
    now = _utc(now) or datetime.now(timezone.utc)
    weekdays = cfg.get("weekdays")
    if isinstance(weekdays, list) and weekdays:
        if now.weekday() not in [int(w) for w in weekdays if isinstance(w, (int, float)) or str(w).isdigit()]:
            return False
    start = cfg.get("start_minute")
    end = cfg.get("end_minute")
    if start is None or end is None:
        return True
    try:
        start = int(start) % 1440
        end = int(end) % 1440
    except (TypeError, ValueError):
        return True
    minute = now.hour * 60 + now.minute
    if start == end:
        return True
    if start < end:
        return start <= minute < end
    return minute >= start or minute < end  # 日跨ぎ


async def _fetch_window_samples(db, server_id: str, since: datetime) -> List[Any]:
    """
    EN: Fetch chronological server metric samples within evaluation window.
    JA: 評価時間枠内の時系列サーバーメトリクスサンプルを取得する。
    """
    from models import ServerMetric
    from sqlalchemy import select

    stmt = (
        select(ServerMetric)
        .where(ServerMetric.server_id == server_id)
        .where(ServerMetric.sampled_at >= since)
        .order_by(ServerMetric.sampled_at.desc())
        .limit(SAMPLE_FETCH_LIMIT)
    )
    rows = list((await db.execute(stmt)).scalars().all())
    rows.reverse()  # 昇順に戻す
    return rows


def _compute_derived_value(samples: List[Any], metric: str) -> Optional[float]:
    """
    EN: Compute aggregated window value for derived metrics such as uptime or missing rate.
    JA: 稼働率や欠測率などの派生指標をウィンドウ集計値として算出する。
    """
    if not samples:
        return None
    total = len(samples)
    if metric == "uptime_percent":
        running = sum(1 for s in samples if getattr(s, "server_state", "") == "running")
        return round(running / total * 100.0, 2)
    if metric == "missing_rate_percent":
        missing = sum(1 for s in samples if getattr(s, "collection_status", "ok") != "ok")
        return round(missing / total * 100.0, 2)
    return None


async def _notify(
    rule: Any,
    server_name: str,
    server_id: Optional[str],
    kind: str,
    value: Any,
    fired_at: datetime,
    resolved_at: Optional[datetime] = None,
    incident_id: Optional[str] = None,
) -> Dict[str, str]:
    """
    EN: Deliver notifications to designated channels without blocking evaluation loop on failure.
    JA: 指定されたチャネルへ通知を配信する（個別配送失敗時も評価ループは継続）。
    """
    from services import alert_notify
    from services.alert_engine import METRIC_DEFS

    unit = rule.unit or str(METRIC_DEFS.get(rule.metric, {}).get("unit", ""))
    link = f"/alerts/incidents/{incident_id}" if incident_id else (f"/analytics?server={server_id}" if server_id else "/analytics")
    try:
        return await alert_notify.deliver(
            parse_rule_channels(rule),
            kind=kind,
            severity=rule.severity,
            server_id=server_id,
            server_name=server_name,
            metric=rule.metric,
            value=value,
            unit=unit,
            operator=rule.operator,
            threshold=rule.threshold,
            fired_at=_iso(fired_at),
            resolved_at=_iso(resolved_at),
            link=link,
            incident_id=incident_id,
            rule_name=str(getattr(rule, "name", "") or ""),
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("alert notify failed (rule=%s): %s", rule.id, type(exc).__name__)
        return {"web": "delivery_error"}


async def _add_entry(
    db, incident_id: str, entry_type: str, body: str = "", detail: Optional[Dict[str, Any]] = None, actor: str = ""
):
    from models import AlertIncidentEntry

    db.add(
        AlertIncidentEntry(
            id=str(uuid.uuid4()),
            incident_id=incident_id,
            entry_type=entry_type,
            actor=actor,
            body=body[:2000],
            detail=json.dumps(detail or {}, ensure_ascii=False)[:2000],
        )
    )


async def _run_auto_action(db, rule: Any, incident: Any, server_name: str) -> None:
    """
    EN: Execute safe automatic response action or record approval proposal upon breach firing.
    JA: アラート発火時に安全な自動対応を実行するか、または手動承認要請プロポーザルを記録する。
    """
    from services.minecraft import MinecraftManager

    action = parse_rule_action(rule)
    if action == "none":
        return
    if action == "warning":
        proc = MinecraftManager.get(incident.server_id) if incident.server_id else None
        if proc is not None and getattr(proc, "status", "") == "running":
            try:
                from services.alert_notify import _fmt, _load_templates_with_lang, localize_alert_fields

                templates, lang = await _load_templates_with_lang()
                loc = localize_alert_fields(lang, rule.severity, rule.metric, rule.operator)
                msg = _fmt(
                    templates.get("action_warning", ""),
                    {
                        "severity": loc["severity"],
                        "server": server_name,
                        "metric": loc["metric"],
                        "value": incident.fire_value,
                        "unit": rule.unit or "",
                        "operator": loc["operator"],
                        "threshold": rule.threshold,
                        "fired_at": _iso(incident.fired_at),
                        "resolved_at": "",
                        "link": "",
                    },
                )
                # Minecraft say はプレーンテキスト。装飾記号を除去する。
                ok = await proc.send_command(f"say {msg[:180]}")
                await _add_entry(
                    db, incident.id, "action", detail={"action": "warning", "result": "ok" if ok else "failed"}
                )
            except Exception as exc:  # noqa: BLE001
                await _add_entry(
                    db,
                    incident.id,
                    "action",
                    detail={"action": "warning", "result": "error", "error": type(exc).__name__},
                )
        else:
            await _add_entry(db, incident.id, "action", detail={"action": "warning", "result": "skipped_not_running"})
        return
    # 提案型: 通知センターへ提案を記録する (実行は承認フロー経由)。
    try:
        from urllib.parse import quote

        from database import AsyncSessionLocal

        from services.alert_notify import _resolve_lang, localize_alert_fields
        from services.notification_service import NotificationService

        lang = await _resolve_lang()
        loc_metric = localize_alert_fields(lang, rule.severity, rule.metric, rule.operator)["metric"]

        async with AsyncSessionLocal() as session:
            notif = await NotificationService.create(
                session,
                type="alert",
                title=f"i18n:alerts.{action}.title",
                message=f"i18n:alerts.{action}.message?server={quote(str(server_name), safe='')}&metric={quote(str(loc_metric), safe='')}",
                detail=json.dumps(
                    {
                        "incident_id": incident.id,
                        "proposal_action": action,
                        "severity": rule.severity,
                        "kind": "alert_proposal",
                    },
                    ensure_ascii=False,
                ),
                server_id=incident.server_id,
            )
            await NotificationService.update(session, notif.id, status="success", progress=100)
        await _add_entry(
            db,
            incident.id,
            "action",
            detail={"action": action, "proposal_action": action, "result": "proposed"},
        )
    except Exception as exc:  # noqa: BLE001
        logger.debug("auto action proposal failed: %s", exc)


async def _evaluate_pair(db, rule: Any, server_id: str, server_name: str, interval: int, now: datetime) -> None:
    """
    EN: Evaluate single rule against single server telemetry pair with isolated exception handling.
    JA: 単一のルールとサーバーの組み合わせに対してテレメトリを評価する（例外は呼び出し側で隔離）。
    """
    from models import AlertIncident
    from sqlalchemy import select

    from services import alert_engine

    duration = max(0, int(rule.duration_seconds or 0))
    lookback = max(duration + 10 * interval, MIN_LOOKBACK_SECONDS)
    since = now - timedelta(seconds=lookback)
    samples = await _fetch_window_samples(db, server_id, since)

    recover_operator = None
    recover_threshold = rule.recover_threshold

    if rule.metric in DERIVED_METRICS:
        # 派生指標: ウィンドウ集計値で評価し、持続時間は評価サイクル跨ぎの
        # 連続違反時間 (プロセス内補助状態) で判定する。
        value = _compute_derived_value(samples, rule.metric)
        if value is None:
            eval_status = alert_engine.EVAL_NO_DATA
            breaching = False
            recovered = False
        else:
            eval_status = alert_engine.EVAL_OK
            breaching_now = alert_engine.compare(value, rule.operator, rule.threshold)
            key = (rule.id, server_id)
            if breaching_now:
                started = _derived_breach_since.get(key)
                if started is None:
                    started = now.timestamp()
                    _derived_breach_since[key] = started
                breaching = (now.timestamp() - started) >= duration
            else:
                _derived_breach_since.pop(key, None)
                breaching = False
            # 復旧判定 (ヒステリシス)
            op = recover_operator or (
                "le" if rule.operator in ("gt", "ge") else "ge" if rule.operator in ("lt", "le") else "ne"
            )
            th = recover_threshold
            if th is None:
                th = alert_engine.default_recover_threshold(rule.metric, rule.operator, rule.threshold)
            recovered = alert_engine.compare(value, op, th) and not breaching_now
        current_value = value
        eval_payload = {
            "eval_status": eval_status,
            "current_value": current_value,
            "sample_count": len(samples),
        }
    else:
        baseline_stats = None
        if rule.operator in ("anomaly_zscore", "anomaly_spike"):
            from models import MetricRollup

            from services import metrics_anomaly

            cutoff_30d = now - timedelta(days=30)
            roll_stmt = (
                select(MetricRollup)
                .where(MetricRollup.server_id == server_id)
                .where(MetricRollup.bucket_start >= cutoff_30d)
                .where(MetricRollup.granularity.in_(("1h", "1d")))
                .order_by(MetricRollup.bucket_start.desc())
                .limit(720)
            )
            rollups = list((await db.execute(roll_stmt)).scalars().all())
            if rollups:
                baseline_stats = metrics_anomaly.calculate_pooled_stats_from_rollups(rollups, rule.metric)

        res = alert_engine.evaluate_samples(
            samples,
            metric=rule.metric,
            operator=rule.operator,
            threshold=float(rule.threshold),
            duration_seconds=duration,
            nominal_interval_seconds=interval,
            recover_threshold=recover_threshold,
            recover_operator=recover_operator,
            baseline_stats=baseline_stats,
        )
        eval_status = res["eval_status"]
        breaching = bool(res["breach"])
        recovered = bool(res["recovered"])
        current_value = res["current_value"]
        eval_payload = {
            "eval_status": eval_status,
            "current_value": current_value,
            "sample_count": res.get("sample_count", 0),
            "missing_count": res.get("missing_count", 0),
            "breach_elapsed": res.get("breach_elapsed", 0),
            "reason": res.get("reason", ""),
            "z_score": res.get("z_score"),
            "deviation_str": res.get("deviation_str", ""),
            "anomaly_type": res.get("anomaly_type", ""),
        }

    open_incident = (
        (
            await db.execute(
                select(AlertIncident)
                .where(AlertIncident.rule_id == rule.id)
                .where(AlertIncident.server_id == server_id)
                .where(AlertIncident.status.in_(OPEN_STATUSES))
                .order_by(AlertIncident.fired_at.desc())
                .limit(1)
            )
        )
        .scalars()
        .first()
    )

    if open_incident is not None:
        # 発火中インシデントの更新 (再起動後もここから評価が再開される)。
        open_incident.detail = json.dumps(eval_payload, ensure_ascii=False)[:2000]
        if recovered and eval_status == alert_engine.EVAL_OK:
            # EN: Resolve incident when hysteresis recovery condition is satisfied.
            # JA: ヒステリシス復旧条件を満たした場合にインシデントを解決済みに遷移させる。
            prev_status = open_incident.status
            inc_id = open_incident.id
            inc_fired_at = open_incident.fired_at
            open_incident.status = "resolved"
            open_incident.resolved_at = now
            open_incident.resolved_by = "system"
            open_incident.resolve_value = current_value
            await _add_entry(
                db,
                inc_id,
                "status",
                detail={"from": prev_status, "to": "resolved", "value": current_value},
            )
            # EN: Commit before notification delivery so SQLite write locks are released before secondary sessions write.
            # JA: 別セッションで Web 通知を書き込む際に SQLite 書込ロック競合が起きないよう通知送信前にコミットする。
            await db.commit()
            results = await _notify(
                rule,
                server_name,
                server_id,
                "resolve",
                current_value,
                inc_fired_at,
                now,
                incident_id=inc_id,
            )
            await _add_entry(db, inc_id, "notify", detail={"kind": "resolve", "results": results})
            try:
                from services.event_bus import event_bus

                event_bus.publish_sync(
                    "dashboard_alerts",
                    "alert.incident",
                    server_id=server_id,
                    payload={
                        "incident_id": inc_id,
                        "status": "resolved",
                        "severity": rule.severity,
                        "metric": rule.metric,
                    },
                )
            except Exception:  # noqa: BLE001
                pass
        elif breaching:
            # 再通知 (通知嵐防止: 再通知間隔 + 最大通知数)。
            last = _utc(open_incident.last_notified_at)
            renotify = max(0, int(rule.renotify_interval_seconds or 0))
            max_notify = max(0, int(rule.max_notifications or 0))
            if (
                renotify > 0
                and last is not None
                and (now - last).total_seconds() >= renotify
                and (max_notify == 0 or open_incident.notify_count < max_notify)
            ):
                inc_id = open_incident.id
                inc_fired_at = open_incident.fired_at
                open_incident.notify_count += 1
                open_incident.last_notified_at = now
                # EN: Release write lock before outbound and Web notification sessions execute.
                # JA: 通知配送の別セッション書込によるロック競合を防ぐため先にトランザクションを確定する。
                await db.commit()
                results = await _notify(
                    rule,
                    server_name,
                    server_id,
                    "fire",
                    current_value,
                    inc_fired_at,
                    incident_id=inc_id,
                )
                await _add_entry(
                    db,
                    inc_id,
                    "notify",
                    detail={"kind": "renotify", "results": results, "count": open_incident.notify_count},
                )
        # ヒステリシス帯 (発火も復旧もしない) ・欠測・停止は状態維持。
        return

    if not breaching:
        return

    # クールダウン: 直近に解決/抑制された同一ルール・同一サーバーの
    # EN: Enforce cooldown period before refiring alerts for same rule and server.
    # JA: 同一ルール・サーバーの再発火まで cooldown_seconds 待機する。
    cooldown = max(0, int(rule.cooldown_seconds or 0))
    if cooldown > 0:
        last_closed = (
            (
                await db.execute(
                    select(AlertIncident)
                    .where(AlertIncident.rule_id == rule.id)
                    .where(AlertIncident.server_id == server_id)
                    .where(AlertIncident.status.in_(("resolved", "suppressed")))
                    .order_by(AlertIncident.resolved_at.desc())
                    .limit(1)
                )
            )
            .scalars()
            .first()
        )
        if last_closed is not None:
            closed_at = _utc(last_closed.resolved_at) or _utc(last_closed.updated_at)
            if closed_at is not None and (now - closed_at).total_seconds() < cooldown:
                return

    # 発火: インシデント作成 + 初回通知 + 安全な自動対応。
    incident = AlertIncident(
        id=str(uuid.uuid4()),
        rule_id=rule.id,
        server_id=server_id,
        metric=rule.metric,
        severity=rule.severity,
        status="open",
        fired_at=now,
        last_notified_at=now,
        notify_count=1,
        fire_value=current_value,
        detail=json.dumps(eval_payload, ensure_ascii=False)[:2000],
    )
    db.add(incident)
    await db.flush()  # id 確定
    status_detail = {"to": "open", "value": current_value}
    entry_body = ""
    if eval_payload.get("deviation_str"):
        status_detail["deviation"] = eval_payload["deviation_str"]
        if eval_payload.get("z_score") is not None:
            status_detail["z_score"] = eval_payload["z_score"]
            entry_body = (
                f"通常時の {eval_payload['deviation_str']} の統計的異常 (Z-score: {eval_payload['z_score']}) を検出"
            )
        else:
            entry_body = f"平常時からの急変 ({eval_payload['deviation_str']}) を検出"
    await _add_entry(db, incident.id, "status", body=entry_body, detail=status_detail)
    inc_id = incident.id
    # EN: Release write lock before secondary notification/action sessions write records.
    # JA: Web 通知および自動対応提案の別セッション書込とロック競合しないよう通知前にコミットする。
    await db.commit()
    results = await _notify(rule, server_name, server_id, "fire", current_value, now, incident_id=inc_id)
    await _add_entry(db, inc_id, "notify", detail={"kind": "fire", "results": results})
    await db.commit()
    try:
        from services.event_bus import event_bus

        event_bus.publish_sync(
            "dashboard_alerts",
            "alert.incident",
            server_id=server_id,
            payload={
                "incident_id": inc_id,
                "status": "open",
                "severity": rule.severity,
                "metric": rule.metric,
            },
        )
    except Exception:  # noqa: BLE001
        pass
    await _run_auto_action(db, rule, incident, server_name)


async def evaluate_rule_for_server(
    db,
    rule: Any,
    server_id: str,
    server_name: str,
    interval: int,
    now: datetime,
) -> Dict[str, Any]:
    """
    EN: Execute side-effect-free evaluation of a rule against a server returning diagnostic details.
    JA: DB 書込・通知送信・内部状態変更を一切行わずにルールを単一サーバーに対してドライラン評価する。
    """
    from services import alert_engine

    duration = max(0, int(getattr(rule, "duration_seconds", 0) or 0))
    lookback = max(duration + 10 * max(1, interval), MIN_LOOKBACK_SECONDS)
    since = now - timedelta(seconds=lookback)
    samples = await _fetch_window_samples(db, server_id, since)
    metric = getattr(rule, "metric", "")
    operator = getattr(rule, "operator", "gt")
    threshold = float(getattr(rule, "threshold", 0.0) or 0.0)
    recover_threshold = getattr(rule, "recover_threshold", None)

    if not schedule_allows(rule, now):
        return {
            "server_id": server_id,
            "server_name": server_name,
            "eval_status": "skipped_schedule",
            "would_fire": False,
            "current_value": None,
            "threshold": threshold,
            "operator": operator,
            "sample_count": len(samples),
            "reason": "outside_schedule",
            "detail": {},
        }

    if metric in DERIVED_METRICS:
        value = _compute_derived_value(samples, metric)
        if value is None:
            return {
                "server_id": server_id,
                "server_name": server_name,
                "eval_status": alert_engine.EVAL_NO_DATA,
                "would_fire": False,
                "current_value": None,
                "threshold": threshold,
                "operator": operator,
                "sample_count": len(samples),
                "reason": "no_samples",
                "detail": {},
            }
        would_fire = alert_engine.compare(value, operator, threshold)
        return {
            "server_id": server_id,
            "server_name": server_name,
            "eval_status": alert_engine.EVAL_OK,
            "would_fire": bool(would_fire),
            "current_value": value,
            "threshold": threshold,
            "operator": operator,
            "sample_count": len(samples),
            "reason": "derived_breach" if would_fire else "ok",
            "detail": {"derived": True},
        }

    baseline_stats = None
    if operator in ("anomaly_zscore", "anomaly_spike"):
        from models import MetricRollup
        from sqlalchemy import select

        from services import metrics_anomaly

        cutoff_30d = now - timedelta(days=30)
        roll_stmt = (
            select(MetricRollup)
            .where(MetricRollup.server_id == server_id)
            .where(MetricRollup.bucket_start >= cutoff_30d)
            .where(MetricRollup.granularity.in_(("1h", "1d")))
            .order_by(MetricRollup.bucket_start.desc())
            .limit(720)
        )
        rollups = list((await db.execute(roll_stmt)).scalars().all())
        if rollups:
            baseline_stats = metrics_anomaly.calculate_pooled_stats_from_rollups(rollups, metric)

    res = alert_engine.evaluate_samples(
        samples,
        metric=metric,
        operator=operator,
        threshold=threshold,
        duration_seconds=duration,
        nominal_interval_seconds=max(1, interval),
        recover_threshold=recover_threshold,
        recover_operator=None,
        baseline_stats=baseline_stats,
    )
    return {
        "server_id": server_id,
        "server_name": server_name,
        "eval_status": res["eval_status"],
        "would_fire": bool(res["breach"]),
        "current_value": res["current_value"],
        "threshold": threshold,
        "operator": operator,
        "sample_count": res.get("sample_count", 0),
        "reason": res.get("reason", ""),
        "detail": {
            "missing_count": res.get("missing_count", 0),
            "breach_elapsed": res.get("breach_elapsed", 0),
            "z_score": res.get("z_score"),
            "deviation_str": res.get("deviation_str", ""),
            "anomaly_type": res.get("anomaly_type", ""),
        },
    }


async def _watch_server_events(db, now: datetime) -> None:
    """
    EN: Detect server process state transitions and emit corresponding timeline events.
    JA: サーバープロセスの状態遷移を検知して対応するタイムラインイベントを記録する。

    ルーター側の直接フック (起動/停止/再起動) と 5 秒のデデュープ窓で
    重複排除されるため、二重記録されない。クラッシュ (ルーターを経由しない
    遷移) は本ウォッチャーが確実に捕捉する。
    """
    from models import MinecraftServer
    from sqlalchemy import select

    from services import alert_events
    from services.minecraft import MinecraftManager

    servers = (await db.execute(select(MinecraftServer))).scalars().all()
    for s in servers:
        proc = MinecraftManager.get(s.id)
        current = proc.status if proc is not None else (s.status or "stopped")
        prev = _prev_server_status.get(s.id)
        _prev_server_status[s.id] = current
        if prev is None or prev == current:
            continue
        if current == "running" and prev in ("stopped", "starting", "crashed"):
            await alert_events.emit_event(
                alert_events.EVT_SERVER_START,
                server_id=s.id,
                label=s.name,
            )
        elif current == "stopped" and prev in ("running", "stopping", "starting"):
            await alert_events.emit_event(
                alert_events.EVT_SERVER_STOP,
                server_id=s.id,
                label=s.name,
            )
        elif current == "crashed":
            await alert_events.emit_event(
                alert_events.EVT_SERVER_CRASH,
                server_id=s.id,
                label=s.name,
            )


async def run_evaluation_cycle() -> None:
    """
    EN: Execute single pass of alert rule evaluation cycle across active servers.
    JA: 稼働中サーバー群に対してアラートルール評価サイクルを1回実行する（テストから直接呼出可能）。
    """
    from database import AsyncSessionLocal
    from models import AlertRule, MinecraftServer
    from sqlalchemy import select

    from services.app_settings_helper import get_app_setting_int

    interval = max(1, await get_app_setting_int("metrics_interval_seconds", 10))
    now = datetime.now(timezone.utc)

    async with AsyncSessionLocal() as db:
        try:
            await _watch_server_events(db, now)
        except Exception as exc:  # noqa: BLE001
            logger.debug("event watcher failed: %s", exc)

        rules = (
            (
                await db.execute(select(AlertRule).where(AlertRule.is_enabled == True))  # noqa: E712
            )
            .scalars()
            .all()
        )
        if not rules:
            return
        servers = (await db.execute(select(MinecraftServer))).scalars().all()
        server_map = {s.id: s for s in servers}

        for rule in rules:
            silenced = _utc(getattr(rule, "silenced_until", None))
            if silenced is not None and silenced > now:
                continue
            if not schedule_allows(rule, now):
                continue
            targets = [rule.server_id] if rule.server_id else list(server_map.keys())
            for sid in targets:
                srv = server_map.get(sid)
                if srv is None:
                    continue
                # EN: Isolate evaluation errors per server/rule pair.
                # JA: 1 ペアの評価失敗が他を停止させないよう例外を隔離する。
                async with AsyncSessionLocal() as pair_db:
                    try:
                        await _evaluate_pair(
                            pair_db,
                            rule,
                            sid,
                            (srv.display_name or srv.name),
                            interval,
                            now,
                        )
                        await pair_db.commit()
                    except Exception as exc:  # noqa: BLE001
                        await pair_db.rollback()
                        logger.warning(
                            "alert evaluation failed (rule=%s server=%s): %s",
                            rule.id,
                            sid,
                            exc,
                        )


async def _engine_loop() -> None:
    from services.app_settings_helper import get_app_setting_int

    logger.info("Alert evaluation engine started")
    while True:
        interval = max(
            MIN_EVAL_INTERVAL_SECONDS,
            await get_app_setting_int(EVAL_INTERVAL_KEY, DEFAULT_EVAL_INTERVAL_SECONDS),
        )
        try:
            await run_evaluation_cycle()
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.warning("alert evaluation cycle failed: %s", exc)
        await asyncio.sleep(interval)


def start_alert_engine() -> asyncio.Task:
    """
    EN: Start alert evaluation engine as background asyncio task idempotently.
    JA: アラート評価エンジンをバックグラウンド asyncio タスクとして起動する（冪等）。
    """
    global _engine_task
    if _engine_task is not None and not _engine_task.done():
        return _engine_task
    _engine_task = asyncio.create_task(_engine_loop())
    return _engine_task


async def stop_alert_engine() -> None:
    """
    EN: Cancel and cleanly await alert evaluation engine daemon task.
    JA: アラート評価エンジン常駐タスクをキャンセルして正常終了を待機する。
    """
    global _engine_task
    if _engine_task is not None:
        _engine_task.cancel()
        try:
            await _engine_task
        except asyncio.CancelledError:
            pass
        _engine_task = None


async def _update_alert_server_status(server_id: str, status: str) -> None:
    """
    EN: Synchronize server status in DB after an alert remediation lifecycle transition.
    JA: アラート自動対応に伴うサーバー状態遷移後に DB のステータスを同期更新する。
    """
    if not server_id:
        return
    try:
        from database import AsyncSessionLocal
        from models import MinecraftServer
        from sqlalchemy import select

        async with AsyncSessionLocal() as session:
            srv = (
                await session.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
            ).scalar_one_or_none()
            if srv is not None:
                srv.status = status
                await session.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to update server status for %s: %s", server_id, exc)


async def execute_approved_action(
    incident: Any,
    server: Any,
    action: str,
    actor: str,
) -> Dict[str, Any]:
    """
    EN: Execute approved and reauthenticated remediation action (restart, backup, or console warning).
    JA: 承認・再認証済みの自動対応アクション（再起動、バックアップ、警告 say）を実行する。
    """
    from services.minecraft import MinecraftManager

    if action == "warning":
        proc = MinecraftManager.get(server.id) if server else None
        if proc is None or getattr(proc, "status", "") != "running":
            return {"result": "failed", "reason": "not_running"}
        ok = await proc.send_command(f"say [SectorTail] alert action by {actor}: {incident.metric}")
        return {"result": "ok" if ok else "failed"}

    if action == "restart":
        from services.server_lifecycle_service import get_server_listening_ports, wait_for_ports_released

        proc = MinecraftManager.get(server.id) if server else None
        if proc is None or getattr(proc, "status", "") != "running":
            return {"result": "failed", "reason": "not_running"}
        try:
            await proc.stop()
        except Exception as exc:  # noqa: BLE001
            return {"result": "failed", "reason": f"stop_{type(exc).__name__}"}

        busy_port = await wait_for_ports_released(get_server_listening_ports(server))
        if busy_port is not None:
            await _update_alert_server_status(server.id, "stopped")
            return {"result": "failed", "reason": "port_in_use"}

        success = await proc.start()
        if not success:
            await _update_alert_server_status(server.id, "stopped")
            return {"result": "failed", "reason": getattr(proc, "last_start_error", "") or "start_failed"}
        await _update_alert_server_status(server.id, "running")
        return {"result": "ok"}

    if action == "backup":
        try:
            from database import AsyncSessionLocal
            from models import BackupProfile
            from sqlalchemy import select

            from services import backup_service

            async with AsyncSessionLocal() as session:
                profile = (
                    (await session.execute(select(BackupProfile).where(BackupProfile.server_id == server.id).limit(1)))
                    .scalars()
                    .first()
                )
            if profile is None:
                return {"result": "failed", "reason": "no_profile"}
            # 既存のバックアップ実行経路 (routers/backup.py) と同じサービス
            # (backup_service.execute_profile_backup) へ委譲する。
            from services.notification_service import NotificationService

            async with AsyncSessionLocal() as session:
                notif = await NotificationService.create(
                    session,
                    type="backup",
                    title=f"i18n:backup.notif_title?profile={profile.name}",
                    message="i18n:backup.notif.starting",
                    server_id=server.id,
                )
                fresh_profile = (
                    await session.execute(select(BackupProfile).where(BackupProfile.id == profile.id))
                ).scalar_one_or_none()
                fresh_server = (
                    await session.execute(select(type(server)).where(type(server).id == server.id))
                ).scalar_one_or_none()
                if fresh_profile is None or fresh_server is None:
                    return {"result": "failed", "reason": "profile_or_server_missing"}
                if not await backup_service.execute_profile_backup(session, fresh_profile, fresh_server, notif.id):
                    return {"result": "failed", "reason": "backup_failed"}
            return {"result": "ok"}
        except Exception as exc:  # noqa: BLE001
            return {"result": "failed", "reason": type(exc).__name__}

    return {"result": "unsupported", "reason": "unknown_action"}
