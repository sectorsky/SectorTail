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


class UiPreferences(BaseModel):
    """
    EN: Stored preferences. Unknown keys are ignored so that a downgrade keeps the account usable.
    JA: 保存済みの表示設定。旧版へ戻した場合もアカウントを使えるよう、未知のキーは無視する。
    """

    model_config = ConfigDict(extra="ignore")

    advanced_open: bool = False
    dismissed_guides: list[GuideId] = Field(default_factory=list, max_length=MAX_DISMISSED_GUIDES)
    home_seen_at: Optional[datetime] = None


class UiPreferencesUpdate(BaseModel):
    """
    EN: Partial update. Fields left out keep their stored value.
    JA: 部分更新のリクエスト。省略した項目は保存済みの値を維持する。
    """

    model_config = ConfigDict(extra="forbid")

    advanced_open: Optional[bool] = None
    dismissed_guides: Optional[list[GuideId]] = Field(default=None, max_length=MAX_DISMISSED_GUIDES)
    home_seen_at: Optional[datetime] = None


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
    changes: dict[str, Any] = update.model_dump(exclude_unset=True, exclude_none=True)
    if "dismissed_guides" in changes:
        changes["dismissed_guides"] = list(dict.fromkeys(changes["dismissed_guides"]))
    return load_ui_preferences(raw).model_copy(update=changes)
