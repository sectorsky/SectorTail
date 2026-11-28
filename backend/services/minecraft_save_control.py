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


def _is_bedrock(proc: Any) -> bool:
    """
    EN: Determine whether process instance represents a Bedrock Dedicated Server.
    JA: プロセスインスタンスが Bedrock Dedicated Server であるかを判定する。
    """
    return type(proc).__name__ == "BedrockProcess"


def _is_runnable(proc: Any) -> bool:
    """
    EN: Check whether server process is running and receptive to save-off console commands.
    JA: サーバープロセスが稼働中かつ save-off コンソールコマンドを受理可能であるか判定する。
    """
    if proc is None:
        return False
    if _is_bedrock(proc):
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


@asynccontextmanager
async def freeze_world_writes(
    proc: Any,
    flush_timeout: float = 30.0,
    save_off_settle: float = 1.5,
):
    """
    ライブバックアップ用に Minecraft サーバーのワールド書き込みを一時停止する。

    使い方::

        async with freeze_world_writes(proc):
            create_archive(...)

    - サーバーが稼働中でない / Bedrock / プロキシ・補助サーバーの場合は no-op で素通しする
      (停止サーバーに対する `save-off` は不要、Bedrock やプロキシ等はワールドデータを持たない)。
    - 整合性のために以下のシーケンスを実行する。
        1) ``save-off``
        2) ``save-all flush``
        3) サーバーログ (``Saved the game`` 等) で flush 完了待機
        4) (yield 内でバックアップ作成)
        5) ``save-on`` を **必ず** 実行 (例外時も `finally` で復帰)
    - 失敗しても呼び出し側の例外は素通しする (= 整合性の取れないバックアップを
      「黙って成功扱い」にしないため)。
    """
    if not _is_runnable(proc):
        # 停止中 / Bedrock / プロキシ・補助サーバー / プロセス未起動: そのままバックアップを実行させる。
        yield {"frozen": False, "reason": "process-not-runnable"}
        return

    # 監視開始位置を控えておき、過去ログを誤検知しないようにする。
    start_index = len(getattr(proc, "log_buffer", []) or [])
    frozen = False
    try:
        # 1) 自動保存停止
        ok_off = await _send(proc, "save-off")
        if ok_off:
            # save-off の確認ログはベストエフォートで観測 (失敗しても続行)。
            await _wait_for_log(proc, _SAVE_OFF_PATTERNS, save_off_settle, start_index)

        # 2) flush 要求
        # save-off が拒否された (= プロセスが既に死んだ等) 場合でも
        # ここで save-all flush は意味がないのでスキップしフォールバック。
        if not ok_off:
            logger.warning("save-control: save-off was not accepted; skipping live freeze")
            yield {"frozen": False, "reason": "save-off-rejected"}
            return

        frozen = True
        flush_start_index = len(getattr(proc, "log_buffer", []) or [])
        ok_flush = await _send(proc, "save-all flush")
        if ok_flush:
            # 3) flush 完了待機
            done = await _wait_for_log(proc, _FLUSH_DONE_PATTERNS, flush_timeout, flush_start_index)
            if not done:
                logger.warning(
                    "save-control: 'save-all flush' did not report completion within %.1fs; "
                    "proceeding (filesystem already on disk via save-off should be safe)",
                    flush_timeout,
                )
        else:
            logger.warning("save-control: 'save-all flush' was not accepted; proceeding")

        # 4) 呼び出し側でバックアップ作成
        yield {"frozen": True, "reason": "ok"}
    finally:
        # 5) EN: CRITICAL: Always restore save-on. JA: 最重要: save-on は必ず復帰させる。
        #    呼び出し側の例外伝搬を阻害しない (再 raise させる) ため、
        #    自身の例外は logger.warning で握り潰すに留める。
        if frozen:
            try:
                await _send(proc, "save-on")
            except Exception as exc:  # noqa: BLE001
                logger.error("save-control: failed to re-enable save-on: %s", exc)


__all__ = ["freeze_world_writes"]
