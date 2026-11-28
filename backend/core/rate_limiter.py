# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Shared slowapi Limiter instance for API rate limiting across application routers.
JA: 各ルーターおよびアプリケーション全体で共有される slowapi Limiter レート制限インスタンス。
"""

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
