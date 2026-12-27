# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Shared slowapi Limiter instance for API rate limiting across application routers.
JA: 各ルーターおよびアプリケーション全体で共有される slowapi Limiter レート制限インスタンス。
"""

import inspect
from types import SimpleNamespace

from slowapi import Limiter, extension
from slowapi.util import get_remote_address

# EN: slowapi only uses asyncio to call iscoroutinefunction, which Python 3.16 removes. Give it the lasting equivalent.
# JA: slowapi が asyncio を使うのは iscoroutinefunction の呼び出しだけで、この関数は Python 3.16 で削除される。
#     同じ働きをする、今後も使える関数を渡す。
extension.asyncio = SimpleNamespace(iscoroutinefunction=inspect.iscoroutinefunction)

limiter = Limiter(key_func=get_remote_address)
