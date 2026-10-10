"""[第6回追加: 指示5 / 収集・出力負荷の検証と上限] エクスポート同時実行数の制限。

大量行のエクスポート (CSV/JSON ストリーミング) を複数クライアントが同時に
実行すると、DB 読み取り・メモリ・イベントループへの負荷が重なり、
メトリクス収集 (本業) を圧迫する。本モジュールは同時実行数に上限を設け、
超過分は 429 (i18n:metrics.export_busy) で即時拒否するバックプレッシャーを提供する。

設計:
  - 単一プロセス・単一イベントループ前提のため、asyncio.Semaphore ではなく
    単純な整数カウンタで実装する (await を挟まない try_acquire は原子的)。
  - 上限は app_settings.metrics_export_max_concurrent (既定 2) を
    リクエストごとに読むため、再起動なしで変更できる。
    (Semaphore だと生成後に上限を変えられないためカウンタ方式を選んだ。)
  - スロットはストリーミング完了まで保持し、レスポンス終了時に
    Starlette の BackgroundTask で必ず解放する (例外時もリークしない)。
  - Termux (低リソース) では 1、デスクトップ OS では 2 程度を推奨とし、
    既定値は安全側の 2 とする (ドキュメント docs/ANALYTICS_OPERATIONS.md 参照)。

OS 依存処理なし (Windows / Ubuntu / Termux 共通)。
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

DEFAULT_MAX_CONCURRENT = 2  # metrics_export_max_concurrent の既定値


class ExportConcurrencyLimiter:
    """エクスポート同時実行数のカウンタ (バックプレッシャー)。"""

    def __init__(self) -> None:
        self._active = 0

    @property
    def active(self) -> int:
        return self._active

    def try_acquire(self, limit: int) -> bool:
        """上限未満ならスロットを確保して True。超過時は False (呼び出し側が 429)。"""
        limit = max(1, int(limit))
        if self._active >= limit:
            return False
        self._active += 1
        return True

    def release(self) -> None:
        """スロットを解放する (冪等に近い: 0 未満にはしない)。"""
        if self._active > 0:
            self._active -= 1
        else:  # 二重解放の検知 (バグ防止のための観測ログ)
            logger.warning("export limiter release called with no active slot")


# プロセス共有インスタンス (routers/metrics_export.py から利用)
export_concurrency = ExportConcurrencyLimiter()
