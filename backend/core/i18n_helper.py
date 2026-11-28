# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Internationalization parameter encoding utilities for API error details.
JA: APIエラー詳細向けの国際化 (i18n) パラメータエスケープユーティリティ。
"""

from __future__ import annotations

from urllib.parse import quote


def _i18n_param(value) -> str:
    """
    EN: URL-encode a parameter value (safe='') for embedding in i18n key-value message strings.
    JA: i18nメッセージ文字列へ埋め込むため、パラメータ値をURLエンコード (safe='') してエスケープする。
    """
    return quote(str(value), safe="")
