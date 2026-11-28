# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Privacy-preserving player activity and retention analysis service using hashed identities.
JA: ハッシュ化識別子を用いてアクティビティおよびリテンションを算出するプライバシー保護型分析サービス。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence, Set

from sqlalchemy import distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from services.metrics_analysis import _attr, _ts


def compute_player_analysis(
    samples: Sequence[Any],
    nominal_interval_seconds: float,
) -> Dict[str, Any]:
    """プレイヤー分析を返す。

    戻り値:
      avg_concurrent / max_concurrent / latest_concurrent / measured_count
      peak_concurrent, peak_at (ISO) — 最大同時接続とその時刻 (最初の到達)
      peak_hour (0-23) / peak_hour_avg — 時間帯別平均が最大の時間帯 (UTC)
      session_count — 0 → 正への遷移回数
      avg_session_seconds — セッション区間の平均時間 (代表幅積算)
      unavailable_reason — 実測 0 件なら 'no_data'
    """
    pts = [s for s in samples if isinstance(_attr(s, "sampled_at"), datetime)]
    pts.sort(key=lambda s: _attr(s, "sampled_at"))
    interval = max(1.0, float(nominal_interval_seconds))

    vals: List[int] = []
    peak = -1
    peak_at: Optional[datetime] = None
    hour_sum: Dict[int, float] = {}
    hour_n: Dict[int, int] = {}
    session_count = 0
    session_total = 0.0
    cur_session = 0.0
    in_session = False
    prev: Optional[int] = None

    for i, s in enumerate(pts):
        v = _attr(s, "player_count")
        t0 = _ts(_attr(s, "sampled_at"))
        if i + 1 < len(pts):
            t1 = _ts(_attr(pts[i + 1], "sampled_at"))
        else:
            t1 = t0 + interval
        width = max(0.0, t1 - t0)

        if v is None:
            continue
        iv = int(v)
        vals.append(iv)
        if iv > peak:
            peak = iv
            peak_at = _attr(s, "sampled_at")
        hh = _attr(s, "sampled_at").hour
        hour_sum[hh] = hour_sum.get(hh, 0.0) + iv
        hour_n[hh] = hour_n.get(hh, 0) + 1

        if prev is not None:
            if prev == 0 and iv > 0:
                session_count += 1
                cur_session = 0.0
                in_session = True
            if in_session:
                if iv > 0:
                    cur_session += width
                else:
                    session_total += cur_session
                    cur_session = 0.0
                    in_session = False
        prev = iv
    if in_session:
        session_total += cur_session

    peak_hour: Optional[int] = None
    peak_hour_avg: Optional[float] = None
    if hour_n:
        best = max(hour_sum, key=lambda h: (hour_sum[h] / hour_n[h], -h))
        peak_hour = best
        peak_hour_avg = round(hour_sum[best] / hour_n[best], 2)

    if not vals:
        return {
            "avg_concurrent": None,
            "max_concurrent": None,
            "latest_concurrent": None,
            "measured_count": 0,
            "peak_concurrent": None,
            "peak_at": None,
            "peak_hour": None,
            "peak_hour_avg": None,
            "session_count": 0,
            "avg_session_seconds": None,
            "unavailable_reason": "no_data",
        }
    return {
        "avg_concurrent": round(sum(vals) / len(vals), 2),
        "max_concurrent": max(vals),
        "latest_concurrent": vals[-1],
        "measured_count": len(vals),
        "peak_concurrent": peak if peak >= 0 else None,
        "peak_at": peak_at.isoformat() if peak_at else None,
        "peak_hour": peak_hour,
        "peak_hour_avg": peak_hour_avg,
        "session_count": session_count,
        "avg_session_seconds": round(session_total / session_count, 1) if session_count else None,
        "unavailable_reason": None,
    }


async def compute_player_detail_analytics(
    db: AsyncSession,
    server_id: str,
    since: datetime,
    until: datetime,
    nominal_interval_seconds: float = 10.0,
) -> Dict[str, Any]:
    """
    EN: Compute privacy-preserving player analytics including unique users (DAU/WAU/MAU), new vs returning ratios, and average session durations using salted SHA-256 hashes.
    JA: ソルト付きSHA-256ハッシュを用いてプライバシーに配慮したユニークユーザー（DAU/WAU/MAU）、新規・リピーター比率、および平均滞在時間を算出する。
    """
    from models import PlayerSessionHash

    from services import player_presence

    # 常時有効化。DB 参照は不要のため引数の db は集計クエリのみに使用する。
    salt_rotated_at = await player_presence.get_salt_rotated_at(db, server_id)

    now = datetime.now(timezone.utc)
    t_24h = now - timedelta(hours=24)
    t_7d = now - timedelta(days=7)
    t_30d = now - timedelta(days=30)

    # 1. 日次/週次/月次 UU (DAU / WAU / MAU)
    res_24h = await db.execute(
        select(func.count(distinct(PlayerSessionHash.player_hash))).where(
            PlayerSessionHash.server_id == server_id, PlayerSessionHash.sampled_at >= t_24h
        )
    )
    daily_uu = res_24h.scalar() or 0

    res_7d = await db.execute(
        select(func.count(distinct(PlayerSessionHash.player_hash))).where(
            PlayerSessionHash.server_id == server_id, PlayerSessionHash.sampled_at >= t_7d
        )
    )
    weekly_uu = res_7d.scalar() or 0

    res_30d = await db.execute(
        select(func.count(distinct(PlayerSessionHash.player_hash))).where(
            PlayerSessionHash.server_id == server_id, PlayerSessionHash.sampled_at >= t_30d
        )
    )
    monthly_uu = res_30d.scalar() or 0

    # 2. 期間 UU は DB 側の count(distinct) で算出 (全行転送を回避)
    res_period_uu = await db.execute(
        select(func.count(distinct(PlayerSessionHash.player_hash))).where(
            PlayerSessionHash.server_id == server_id,
            PlayerSessionHash.sampled_at >= since,
            PlayerSessionHash.sampled_at <= until,
        )
    )
    period_uu = int(res_period_uu.scalar() or 0)

    # 新規 vs リピーター判定と日次推移の分岐に必要な最小限の行のみ取得:
    #   (a) 期間内ハッシュごとの全期間最小 sampled_at (初回出現時刻)
    #   (b) 期間内の日別 distinct ハッシュ (日次 UU / 新規・リピーター分岐用)
    res_min_seen = await db.execute(
        select(
            PlayerSessionHash.player_hash,
            func.min(PlayerSessionHash.sampled_at),
        )
        .where(
            PlayerSessionHash.server_id == server_id,
            PlayerSessionHash.sampled_at <= until,
        )
        .group_by(PlayerSessionHash.player_hash)
    )
    min_seen: Dict[str, datetime] = {}
    for h, first_seen in res_min_seen.all():
        if first_seen is None:
            continue
        if not isinstance(first_seen, datetime):
            try:
                first_seen = datetime.fromisoformat(str(first_seen))
            except ValueError:
                continue
        if first_seen.tzinfo is None:
            first_seen = first_seen.replace(tzinfo=timezone.utc)
        min_seen[h] = first_seen

    res_daily_rows = await db.execute(
        select(PlayerSessionHash.player_hash, PlayerSessionHash.sampled_at)
        .where(
            PlayerSessionHash.server_id == server_id,
            PlayerSessionHash.sampled_at >= since,
            PlayerSessionHash.sampled_at <= until,
        )
        .group_by(
            func.strftime("%Y-%m-%d", PlayerSessionHash.sampled_at),
            PlayerSessionHash.player_hash,
        )
        .order_by(func.strftime("%Y-%m-%d", PlayerSessionHash.sampled_at).asc())
    )
    day_players: Dict[str, Set[str]] = {}
    for h, sa in res_daily_rows.all():
        if not isinstance(sa, datetime):
            try:
                sa = datetime.fromisoformat(str(sa))
            except ValueError:
                continue
        day_players.setdefault(sa.strftime("%Y-%m-%d"), set()).add(h)

    # 平均滞在時間算出のための期間内全サンプル (時系列文脈が不可欠なため維持)
    res_period = await db.execute(
        select(PlayerSessionHash.player_hash, PlayerSessionHash.sampled_at)
        .where(
            PlayerSessionHash.server_id == server_id,
            PlayerSessionHash.sampled_at >= since,
            PlayerSessionHash.sampled_at <= until,
        )
        .order_by(PlayerSessionHash.sampled_at.asc())
    )
    rows = res_period.all()

    player_times: Dict[str, List[datetime]] = {}
    for h, sa in rows:
        if isinstance(sa, datetime):
            player_times.setdefault(h, []).append(sa)

    if period_uu == 0:
        return {
            "detailed_analytics_enabled": True,
            "consent_required": False,
            "daily_uu": daily_uu,
            "weekly_uu": weekly_uu,
            "monthly_uu": monthly_uu,
            "period_uu": 0,
            "new_players_count": 0,
            "returning_players_count": 0,
            "new_ratio": 0.0,
            "returning_ratio": 0.0,
            "avg_playtime_seconds": None,
            "daily_uu_trend": [],
            "salt_rotated_at": salt_rotated_at,
        }

    # 3. 初回 vs リピーター判定: 各ハッシュの全期間最小 sampled_at が
    #    期間開始 (since) 以前ならリピーター、そうでなければ新規。
    #    期間内ハッシュの初回出現時刻だけで判定できるため、期間前履歴の
    #    重複行を DB から転送する必要がない。
    prior_hashes: Set[str] = set()
    for d_set in day_players.values():
        for h in d_set:
            first_seen = min_seen.get(h)
            if first_seen is not None and first_seen <= since:
                prior_hashes.add(h)

    returning_count = len(prior_hashes)
    new_count = max(0, period_uu - returning_count)
    ret_ratio = round(returning_count / period_uu, 3)
    new_ratio = round(new_count / period_uu, 3)

    # 4. 平均滞在時間 (各プレイヤーのサンプル間隔積算)
    interval = max(1.0, float(nominal_interval_seconds))
    total_playtime_sec = 0.0
    for h, t_list in player_times.items():  # noqa: B007
        user_playtime = 0.0
        t_list.sort()
        prev_t: Optional[datetime] = None
        for t in t_list:
            if prev_t is None:
                user_playtime += interval
            else:
                gap = (t - prev_t).total_seconds()
                if 0.0 < gap <= max(300.0, interval * 3):
                    user_playtime += gap
                else:
                    user_playtime += interval
            prev_t = t
        total_playtime_sec += user_playtime

    avg_playtime_sec = round(total_playtime_sec / period_uu, 1)

    # 5. 日次 UU 推移 (daily_uu_trend)
    all_dates = sorted(day_players.keys())
    cumulative_seen = set(prior_hashes)
    daily_uu_trend = []
    for d_str in all_dates:
        p_set = day_players[d_str]
        d_new = 0
        d_ret = 0
        for p in p_set:
            if p in cumulative_seen:
                d_ret += 1
            else:
                d_new += 1
                cumulative_seen.add(p)
        daily_uu_trend.append(
            {
                "date": d_str,
                "uu": len(p_set),
                "new_count": d_new,
                "returning_count": d_ret,
            }
        )

    return {
        "detailed_analytics_enabled": True,
        "consent_required": False,
        "daily_uu": daily_uu,
        "weekly_uu": weekly_uu,
        "monthly_uu": monthly_uu,
        "period_uu": period_uu,
        "new_players_count": new_count,
        "returning_players_count": returning_count,
        "new_ratio": new_ratio,
        "returning_ratio": ret_ratio,
        "avg_playtime_seconds": avg_playtime_sec,
        "daily_uu_trend": daily_uu_trend,
        "salt_rotated_at": salt_rotated_at,
    }
