# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Error type shared by every world reset stage, carrying a translatable code.
JA: ワールドリセットの全段階で共用する、翻訳可能なコードを持つ例外。
"""

from __future__ import annotations


class WorldResetError(ValueError):
    """
    EN: A reset that stopped safely. world_intact is False only when the original files could not be put back.
    JA: 安全に中止されたリセット。元のファイルへ戻せなかった場合に限り world_intact が False になる。
    """

    def __init__(self, code: str, detail: str = "", *, world_intact: bool = True) -> None:
        self.code = code
        self.detail = detail
        self.world_intact = world_intact
        super().__init__(f"i18n:api.world_reset.{code}")
