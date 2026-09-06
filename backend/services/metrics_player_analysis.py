"""
[第3回追加: 改修1] プレイヤー分析の純粋関数。

server_metrics の player_count 時系列から、
  ・同時接続数 (avg / max / latest)
  ・ピーク同時接続数とピーク時刻
  ・ピーク時間帯 (上位時間帯)
  ・セッション数 (0→正への遷移数)
  ・平均セッション時間 (連続「>0」区間を代表幅で積算)
を算出する。

設計上の注意:
  - 欠測 (None) は 0 とみなさず、各統計から除外する。
  - サンプル間隔ベースの代表幅 (次サンプルまで) でセッション時間を積算し、
    サンプル数の比率に頼らない (metrics_analysis.compute_uptime と同じ方式)。
  - プレイヤー名・UUID 等の個人識別情報は一切保存しない。
    ユニークユーザー数・初回/再訪は本フェーズでは算出せず、
    識別子を保存する場合の同意・保持・匿名化方針 (改修レポート §2 改修1) を
    定義するに留める (第6回方針と矛盾しない最小限設計)。
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence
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
    """[第8回追加: 監査 F-17/F-42] プライバシー配慮型 UU・リピーター・滞在時間分析。

    - プレイヤー名平文は一切使用せず、ソルト付き SHA-256 ハッシュのみを対象に集計。
    - 管理者が同意・詳細収集を有効化していない場合は空の未同意スキーマを返す。
    - 日次 (直近24h)、週次 (直近7d)、月次 (直近30d)、期間 UU (DAU/WAU/MAU) を算出。
    - 初回 vs リピーター: 期間前履歴 (sampled_at < since) の有無で判定。
    - 平均滞在時間: 代表幅および連続サンプル積算で算出。
    - 日次 UU 推移: 日別の新規/リピーター/UU合計。
    """
    from models import PlayerSessionHash
    from services import player_presence

    enabled = await player_presence.is_detail_enabled(db, server_id)
    salt_rotated_at = await player_presence.get_salt_rotated_at(db, server_id)
    if not enabled:
        return {
            "detailed_analytics_enabled": False,
            "consent_required": True,
            "daily_uu": None,
            "weekly_uu": None,
            "monthly_uu": None,
            "period_uu": None,
            "new_players_count": 0,
            "returning_players_count": 0,
            "new_ratio": 0.0,
            "returning_ratio": 0.0,
            "avg_playtime_seconds": None,
            "daily_uu_trend": [],
            "salt_rotated_at": salt_rotated_at,
        }

    now = datetime.now(timezone.utc)
    t_24h = now - timedelta(hours=24)
    t_7d = now - timedelta(days=7)
    t_30d = now - timedelta(days=30)

    # 1. 日次/週次/月次 UU (DAU / WAU / MAU)
    res_24h = await db.execute(
        select(func.count(distinct(PlayerSessionHash.player_hash)))
        .where(PlayerSessionHash.server_id == server_id, PlayerSessionHash.sampled_at >= t_24h)
    )
    daily_uu = res_24h.scalar() or 0

    res_7d = await db.execute(
        select(func.count(distinct(PlayerSessionHash.player_hash)))
        .where(PlayerSessionHash.server_id == server_id, PlayerSessionHash.sampled_at >= t_7d)
    )
    weekly_uu = res_7d.scalar() or 0

    res_30d = await db.execute(
        select(func.count(distinct(PlayerSessionHash.player_hash)))
        .where(PlayerSessionHash.server_id == server_id, PlayerSessionHash.sampled_at >= t_30d)
    )
    monthly_uu = res_30d.scalar() or 0

    # 2. 対象期間内の全ハッシュとサンプル時刻を取得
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
    day_players: Dict[str, Set[str]] = {}
    for h, sa in rows:
        player_times.setdefault(h, []).append(sa)
        d_str = sa.strftime("%Y-%m-%d")
        day_players.setdefault(d_str, set()).add(h)

    period_hashes = set(player_times.keys())
    period_uu = len(period_hashes)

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

    # 3. 初回 vs リピーター判定 (期間開始以前のレコード有無)
    subq = (
        select(distinct(PlayerSessionHash.player_hash))
        .where(
            PlayerSessionHash.server_id == server_id,
            PlayerSessionHash.sampled_at < since,
            PlayerSessionHash.player_hash.in_(period_hashes),
        )
    )
    res_prior = await db.execute(subq)
    prior_hashes: Set[str] = set(res_prior.scalars().all())

    returning_count = len(prior_hashes)
    new_count = max(0, period_uu - returning_count)
    ret_ratio = round(returning_count / period_uu, 3)
    new_ratio = round(new_count / period_uu, 3)

    # 4. 平均滞在時間 (各プレイヤーのサンプル間隔積算)
    interval = max(1.0, float(nominal_interval_seconds))
    total_playtime_sec = 0.0
    for h, t_list in player_times.items():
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
        daily_uu_trend.append({
            "date": d_str,
            "uu": len(p_set),
            "new_count": d_new,
            "returning_count": d_ret,
        })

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
