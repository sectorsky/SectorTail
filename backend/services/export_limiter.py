# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Concurrency limiter service preventing resource exhaustion during large file and telemetry exports.
JA: 大容量ファイルおよびテレメトリエクスポート時のリソース枯渇を防止する同時実行制御サービス。
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

DEFAULT_MAX_CONCURRENT = 2  # metrics_export_max_concurrent の既定値


class ExportConcurrencyLimiter:
    """
    EN: In-memory concurrency limiter applying backpressure to parallel export requests.
    JA: 並列エクスポート要求にバックプレッシャーを適用するインメモリ同時実行リミッター。
    """

    def __init__(self) -> None:
        self._active = 0

    @property
    def active(self) -> int:
        return self._active

    def try_acquire(self, limit: int) -> bool:
        """
        EN: Try acquiring export execution slot, returning True if within concurrency limit.
        JA: 同時実行数上限未満であればスロットを確保して True を返す（超過時は False）。
        """
        limit = max(1, int(limit))
        if self._active >= limit:
            return False
        self._active += 1
        return True

    def release(self) -> None:
        """
        EN: Release acquired export execution slot decremented without dropping below zero.
        JA: 確保したエクスポート実行スロットを解放する（0 未満には減算しない）。
        """
        if self._active > 0:
            self._active -= 1
        else:  # 二重解放の検知 (バグ防止のための観測ログ)
            logger.warning("export limiter release called with no active slot")


# プロセス共有インスタンス (routers/metrics_export.py から利用)
export_concurrency = ExportConcurrencyLimiter()
