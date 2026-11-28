# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Server import service coordinating server instance discovery and local folder onboarding.
JA: サーバーインスタンス検出およびローカルフォルダ登録を調整するサーバーインポートサービス。
"""

from __future__ import annotations

from services.import_engine.archives import _normalize_member_name

__all__ = ["_normalize_member_name"]
