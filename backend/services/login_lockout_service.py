# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Persistent DB-backed login failure lockout tracker keyed by (username, ip_address).
JA: (username, ip_address) 単位でログイン失敗回数と段階的ロック状態を永続管理する共通ロックアウトサービス。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from models import LoginLockout
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

# EN: Progressive DB-backed lockout keyed on (username, ip_address) to isolate attackers without site-wide DoS.
# JA: ユーザー名とクライアントIP単位の永続段階ロックアウト設定（他接続へのDoSを防止しつつ連続失敗を遮断）。
LOGIN_FAIL_THRESHOLD = 5
LOGIN_FAIL_ESCALATION_THRESHOLD = 10
LOGIN_FAIL_WINDOW_SECONDS = 1800
LOGIN_LOCK_STAGE1_SECONDS = 900
LOGIN_LOCK_STAGE2_SECONDS = 1800


def as_utc(dt: datetime | None) -> datetime | None:
    """
    EN: Attach UTC tzinfo to naive timestamps returned by SQLite before comparisons.
    JA: SQLite が返すタイムゾーン無し日時へ比較前に UTC 情報を補完する。
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


async def is_login_locked(db: AsyncSession, username: str, ip_address: str) -> bool:
    """
    EN: Check whether the (username, ip_address) pair currently has an active login lockout.
    JA: 指定された (username, ip_address) の組が現在ログインロック中かどうかを DB から確認する。
    """
    ip_key = (ip_address or "")[:64]
    row = (
        await db.execute(
            select(LoginLockout).where(LoginLockout.username == username, LoginLockout.ip_address == ip_key)
        )
    ).scalar_one_or_none()
    if row is None:
        return False
    now = datetime.now(timezone.utc)
    locked_until = as_utc(row.locked_until)
    if locked_until is not None and locked_until > now:
        return True
    first_failed = as_utc(row.first_failed_at)
    if first_failed is not None and (now - first_failed).total_seconds() > LOGIN_FAIL_WINDOW_SECONDS:
        await db.execute(delete(LoginLockout).where(LoginLockout.id == row.id))
        await db.commit()
    return False


async def record_login_failure_db(db: AsyncSession, username: str, ip_address: str) -> int:
    """
    EN: Persist a failed login attempt for (username, ip_address) and apply progressive backoff lockouts.
    JA: (username, ip_address) 単位のログイン失敗を DB に記録し、段階的な一時ロックを設定する。
    """
    ip_key = (ip_address or "")[:64]
    now = datetime.now(timezone.utc)
    row = (
        await db.execute(
            select(LoginLockout).where(LoginLockout.username == username, LoginLockout.ip_address == ip_key)
        )
    ).scalar_one_or_none()
    if row is None:
        row = LoginLockout(
            username=username,
            ip_address=ip_key,
            failed_count=1,
            first_failed_at=now,
            locked_until=None,
            updated_at=now,
        )
        db.add(row)
    else:
        first_failed = as_utc(row.first_failed_at)
        locked_until = as_utc(row.locked_until)
        window_expired = first_failed is not None and (now - first_failed).total_seconds() > LOGIN_FAIL_WINDOW_SECONDS
        lock_expired = locked_until is None or locked_until <= now
        if window_expired and lock_expired:
            row.failed_count = 1
            row.first_failed_at = now
            row.locked_until = None
        else:
            row.failed_count += 1
        if row.failed_count >= LOGIN_FAIL_ESCALATION_THRESHOLD:
            row.locked_until = now + timedelta(seconds=LOGIN_LOCK_STAGE2_SECONDS)
        elif row.failed_count >= LOGIN_FAIL_THRESHOLD:
            row.locked_until = now + timedelta(seconds=LOGIN_LOCK_STAGE1_SECONDS)
        row.updated_at = now
    await db.commit()
    return row.failed_count


async def clear_login_failures_db(db: AsyncSession, username: str, ip_address: str) -> None:
    """
    EN: Clear persistent failure tracking for (username, ip_address) after valid password verification.
    JA: パスワード検証成功後に (username, ip_address) の失敗カウンタをクリアする。
    """
    ip_key = (ip_address or "")[:64]
    await db.execute(delete(LoginLockout).where(LoginLockout.username == username, LoginLockout.ip_address == ip_key))
