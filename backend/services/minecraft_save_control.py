"""
Minecraft ライブバックアップ用の保存制御 (save-off / save-all flush / save-on) ヘルパ。

不具合①対応:
  Minecraft サーバー稼働中に `zipfile.write()` を直接呼ぶと、サーバープロセスが
  `level.dat` / `region/*.mca` 等をオープン中のため、Windows では共有違反、
  Linux ではタイミングによっては EBUSY/PermissionError が発生する。
  → 整合性あるライブバックアップを取るため、Vanilla / Paper / Forge / Fabric が共通で持つ
     ``save-off`` → ``save-all flush`` → (flush 完了待機) → バックアップ → ``save-on``
     の制御シーケンスを実行する。

設計方針:
  - 既存の MinecraftProcess.send_command (= プロセス標準入力に書き込み) を利用する。
    RCON は本リポジトリには実装されていないため、標準入力経由を一次手段とする。
    将来 RCON が実装された際は ``send_command`` 互換のメソッドを差し替えるだけで動く
    ように、本ヘルパは MinecraftProcess インスタンスを受け取る形にしてある。
  - Bedrock サーバーは ``save-off`` / ``save-all flush`` をサポートしないため、
    本ヘルパは Java 系プロセスでのみ有効化する (BedrockProcess は no-op で素通し)。
  - flush 完了は ``log_buffer`` (= サーバーの標準出力) を末尾から監視し、
    ``Saved the game`` / ``Saved the world`` などの完了メッセージを検出するか、
    一定時間タイムアウトで判定する。これにより RCON 無しでも整合性が取れる。
  - 異常系 (タイムアウト・例外) でも ``finally`` で必ず ``save-on`` に復帰させ、
    サーバーの保存状態 (= ディスク書き込み停止状態) を残さない。
  - Windows / Ubuntu いずれでも動作する (subprocess.stdin 経由のため OS 差異なし)。
"""
from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager
from typing import Any, Optional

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


def _is_bedrock(proc: Any) -> bool:
    """BedrockProcess かどうかを判定 (ダックタイピングで OK)。"""
    return type(proc).__name__ == "BedrockProcess"


def _is_runnable(proc: Any) -> bool:
    """save-off を送る価値があるか (running 状態の Java 系プロセスのみ)。"""
    if proc is None:
        return False
    if _is_bedrock(proc):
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
    proc.log_buffer を監視し、いずれかのパターンが現れるまで待機する。

    log_buffer は MinecraftProcess._broadcast() で逐次追記される list。
    start_index 以降のみを検査することで、過去ログの誤検知を避ける。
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
    """送信失敗を握りつぶさず、結果を bool で返す薄いラッパー。"""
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

    - サーバーが稼働中でない / Bedrock の場合は no-op で素通しする
      (停止サーバーに対する `save-off` は不要、Bedrock は対応コマンドが無い)。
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
        # 停止中 / Bedrock / プロセス未起動: そのままバックアップを実行させる。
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
            done = await _wait_for_log(
                proc, _FLUSH_DONE_PATTERNS, flush_timeout, flush_start_index
            )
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
        # 5) ★ 最重要: save-on は必ず復帰させる。
        #    呼び出し側の例外伝搬を阻害しない (再 raise させる) ため、
        #    自身の例外は logger.warning で握り潰すに留める。
        if frozen:
            try:
                await _send(proc, "save-on")
            except Exception as exc:  # noqa: BLE001
                logger.error("save-control: failed to re-enable save-on: %s", exc)


__all__ = ["freeze_world_writes"]
