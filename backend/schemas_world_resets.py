# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Pydantic v2 response schemas for world reset targets, reservations, and history.
JA: ワールドリセットの対象・予約・履歴を返す Pydantic v2 レスポンススキーマ。
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class WorldResetTargetOut(BaseModel):
    """
    EN: One selectable dimension or additional world.
    JA: 選択できる次元または追加ワールド 1 件。
    """

    id: str
    label: str
    kind: str
    ambiguous: bool = False


class WorldResetTargetsOut(BaseModel):
    """
    EN: Selectable targets, or the reason they could not be determined.
    JA: 選択できる対象の一覧。判別できない場合はその理由。
    """

    supported: bool
    is_bedrock: bool = False
    level_name: str = ""
    targets: List[WorldResetTargetOut] = Field(default_factory=list)
    error: str = ""


class WorldResetJobOut(BaseModel):
    """
    EN: One reservation, running reset, or past result.
    JA: 予約、実行中のリセット、または過去の結果 1 件。
    """

    id: str
    status: str
    timing: str
    mode: str
    automation_id: Optional[str] = None
    automation_name: str = ""
    error: str = ""
    backup_filename: str = ""
    created_at: datetime
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None


class WorldResetPlannedOut(BaseModel):
    """
    EN: An enabled automation that will reset the server.
    JA: 対象サーバーをリセットする有効なオートメーション。
    """

    automation_id: str
    automation_name: str
    is_global: bool = False
    timing: str
    mode: str
    next_run: Optional[datetime] = None


class WorldResetOverviewOut(BaseModel):
    """
    EN: Everything the world management card shows about automated resets.
    JA: ワールド管理カードに表示する自動リセットの情報一式。
    """

    active: Optional[WorldResetJobOut] = None
    planned: List[WorldResetPlannedOut] = Field(default_factory=list)
    history: List[WorldResetJobOut] = Field(default_factory=list)
