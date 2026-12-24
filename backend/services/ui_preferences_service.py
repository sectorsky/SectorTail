# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Per-account display preferences that follow a user across devices.
JA: 端末をまたいで引き継ぐ、アカウント単位の表示設定。
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Annotated, Any, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError

GuideId = Annotated[str, Field(pattern=r"^[a-z0-9_.:-]{1,80}$")]
MAX_DISMISSED_GUIDES = 200
CardId = Annotated[str, Field(pattern=r"^[a-z_]{1,40}$")]
CardList = Annotated[list[CardId], Field(max_length=60)]


class OverviewLayout(BaseModel):
    """
    EN: Cards of the server overview, in order. The page decides which cards exist, so an unknown one is harmless.
    JA: サーバーの「概要」のカードと並び順。どのカードがあるかは画面側で決めるため、知らないカードがあっても支障はない。
    """

    model_config = ConfigDict(extra="forbid")

    top: CardList
    details: CardList


class UiPreferences(BaseModel):
    """
    EN: Stored preferences. Unknown keys are ignored so that a downgrade keeps the account usable.
    JA: 保存済みの表示設定。旧版へ戻した場合もアカウントを使えるよう、未知のキーは無視する。
    """

    model_config = ConfigDict(extra="ignore")

    advanced_open: bool = False
    dismissed_guides: list[GuideId] = Field(default_factory=list, max_length=MAX_DISMISSED_GUIDES)
    home_seen_at: Optional[datetime] = None
    overview_layout: Optional[OverviewLayout] = None


class UiPreferencesUpdate(BaseModel):
    """
    EN: Partial update. Fields left out keep their stored value; a null overview_layout returns to the initial one.
    JA: 部分更新のリクエスト。省略した項目は保存済みの値を維持する。overview_layout は null で初期の配置に戻る。
    """

    model_config = ConfigDict(extra="forbid")

    advanced_open: Optional[bool] = None
    dismissed_guides: Optional[list[GuideId]] = Field(default=None, max_length=MAX_DISMISSED_GUIDES)
    home_seen_at: Optional[datetime] = None
    overview_layout: Optional[OverviewLayout] = None


def load_ui_preferences(raw: Optional[str]) -> UiPreferences:
    """
    EN: Parse the stored JSON, falling back to the defaults when it is missing or damaged.
    JA: 保存済みの JSON を読み込む。未保存または破損している場合は既定値を返す。
    """
    if not raw:
        return UiPreferences()
    try:
        return UiPreferences.model_validate(json.loads(raw))
    except (ValueError, ValidationError):
        return UiPreferences()


def merge_ui_preferences(raw: Optional[str], update: UiPreferencesUpdate) -> UiPreferences:
    """
    EN: Apply a partial update to the stored preferences.
    JA: 保存済みの設定に部分更新を適用する。
    """
    changes: dict[str, Any] = {
        name: getattr(update, name)
        for name in update.model_fields_set
        if name == "overview_layout" or getattr(update, name) is not None
    }
    if "dismissed_guides" in changes:
        changes["dismissed_guides"] = list(dict.fromkeys(changes["dismissed_guides"]))
    return load_ui_preferences(raw).model_copy(update=changes)
