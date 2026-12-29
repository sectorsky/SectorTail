# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Minecraft server world save control coordinator pausing and resuming disk flush during backups.
JA: バックアップ中にディスク書き込みの一時停止および再開を制御するワールドセーブコントローラー。
"""

from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager
from typing import Any

logger = logging.getLogger(__name__)


# Minecraft (Java Edition) が flush 完了時に出力する代表的なメッセージ。
# バニラ/Paper/Forge/Fabric いずれもいずれかを出すので or 判定する。
_FLUSH_DONE_PATTERNS: tuple[str, ...] = (
    "Saved the game",
    "Saved the world",
    "ChunkTaskScheduler is now empty",
)

# save-off 直後にしばしば出力される確認メッセージ。
# (検出できなくてもバックアップ自体は続行するため、ベストエフォート扱い。)
_SAVE_OFF_PATTERNS: tuple[str, ...] = (
    "Automatic saving is now disabled",
    "Turned off world auto-saving",
)

# ワールドデータを持たないプロキシおよびネットワーク補助サーバー種別
_PROXY_OR_AUX_TYPES: tuple[str, ...] = (
    "velocity",
    "bungeecord",
    "waterdogpe",
    "geyser_standalone",
    "bedrock_connect",
    "mc_xbox_broadcast",
    "viaproxy",
)


def is_bedrock(proc: Any) -> bool:
    """
    EN: Determine whether process instance represents a Bedrock Dedicated Server.
    JA: プロセスインスタンスが Bedrock Dedicated Server であるかを判定する。
    """
    return type(proc).__name__ == "BedrockProcess"


def has_pausable_world(proc: Any) -> bool:
    """
    EN: Check whether server process is running and receptive to save-off console commands.
    JA: サーバープロセスが稼働中かつ save-off コンソールコマンドを受理可能であるか判定する。
    """
    if proc is None:
        return False
    if is_bedrock(proc):
        return False
    stype = (getattr(proc, "server_type", None) or "").strip().lower()
    if stype in _PROXY_OR_AUX_TYPES:
        return False
    if getattr(proc, "status", None) != "running":
        return False
    if getattr(proc, "process", None) is None:
        return False
    return True


async def _wait_for_log(
    proc: Any,
    patterns: tuple[str, ...],
    timeout: float,
    start_index: int,
) -> bool:
    """
    EN: Poll process log buffer awaiting confirmation of world save flush completion.
    JA: ワールドセーブ書き込み完了のログ出力が確認されるまでログバッファを待機監視する。
    """
    deadline = time.monotonic() + max(0.5, float(timeout))
    while time.monotonic() < deadline:
        buf = getattr(proc, "log_buffer", None) or []
        # 末尾から走査するほうが「直近の追加」を早く見つけられる
        for line in buf[start_index:]:
            for pat in patterns:
                if pat in line:
                    return True
        await asyncio.sleep(0.2)
    return False


async def _send(proc: Any, command: str) -> bool:
    """
    EN: Send console command to server process returning boolean indicating transmission success.
    JA: サーバープロセスへコンソールコマンドを送信し、成否を真偽値で返す。
    """
    try:
        ok = await proc.send_command(command)
        return bool(ok)
    except Exception as exc:  # noqa: BLE001
        logger.warning("save-control: send_command(%r) failed: %s", command, exc)
        return False


class WorldFreezeError(ValueError):
    """
    EN: World saving could not be paused reliably, although the caller depends on it.
    JA: ワールドの保存を確実に止められなかった。呼び出し側がそれを前提としている場合に送出する。
    """


@asynccontextmanager
async def freeze_world_writes(
    proc: Any,
    flush_timeout: float = 30.0,
    save_off_settle: float = 1.5,
    *,
    strict: bool = False,
):
    """
    EN: Pause world saving of a running server while the caller copies its files. Stopped servers, Bedrock, and proxies
        pass through unchanged. The yielded state offers "release", which resumes saving early; leaving the block
        always resumes it, also after an error. With strict, a pause that is refused or not confirmed raises
        WorldFreezeError instead of continuing.
    JA: 呼び出し側がファイルを写す間、稼働中のサーバーのワールド保存を止める。停止中のサーバー・Bedrock・プロキシでは
        何もしない。渡す状態の "release" で途中から保存を再開でき、ブロックを抜けるときはエラーの後でも必ず再開する。
        strict の場合、停止を断られたか確認できないときは、続行せずに WorldFreezeError を送出する。
    """
    released = asyncio.Event()

    async def _release() -> None:
        if released.is_set():
            return
        released.set()
        if not await _send(proc, "save-on"):
            logger.error("save-control: world saving could not be resumed")

    if not has_pausable_world(proc):
        released.set()
        yield {"frozen": False, "reason": "process-not-runnable", "release": _release}
        return

    # EN: Remember the position so that older log lines are not mistaken for the confirmation.
    # JA: 過去のログを確認の応答と取り違えないよう、現在の位置を控えておく。
    start_index = len(getattr(proc, "log_buffer", []) or [])
    if not await _send(proc, "save-off"):
        released.set()
        if strict:
            raise WorldFreezeError("i18n:backup.error_world_freeze_failed")
        logger.warning("save-control: save-off was not accepted; skipping live freeze")
        yield {"frozen": False, "reason": "save-off-rejected", "release": _release}
        return
    try:
        # EN: The reply to save-off is only a courtesy; the flush below is what matters.
        # JA: save-off への応答は参考程度でよく、重要なのは次の書き出しの完了である。
        await _wait_for_log(proc, _SAVE_OFF_PATTERNS, save_off_settle, start_index)
        flush_index = len(getattr(proc, "log_buffer", []) or [])
        flushed = await _send(proc, "save-all flush") and await _wait_for_log(
            proc, _FLUSH_DONE_PATTERNS, flush_timeout, flush_index
        )
        if not flushed:
            if strict:
                raise WorldFreezeError("i18n:backup.error_world_freeze_failed")
            logger.warning("save-control: 'save-all flush' did not report completion within %.1fs", flush_timeout)
        yield {"frozen": True, "reason": "ok", "release": _release}
    finally:
        await _release()


__all__ = ["WorldFreezeError", "freeze_world_writes", "has_pausable_world", "is_bedrock"]
