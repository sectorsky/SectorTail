# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Pydantic v2 schemas for Minecraft world datapack inspection, toggling, search, install, and live apply.
JA: Minecraft ワールドデータパック一覧・切替・検索・導入・ライブ適用向け Pydantic v2 スキーマ定義。
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class DatapackItemOut(BaseModel):
    """
    EN: Serialized metadata describing a single datapack archive or unpacked directory.
    JA: データパックアーカイブまたは展開済みディレクトリ 1 件のメタデータレスポンス。
    """

    name: str
    base_name: str
    kind: Literal["zip", "directory"]
    enabled: bool
    size_bytes: int
    modified_at: float
    pack_format: Optional[int] = None
    supported_formats: Optional[str] = None
    description: str = ""
    relative_path: str


class DatapackListOut(BaseModel):
    """
    EN: World datapack inventory overview paired with server supportability and live runtime status.
    JA: 対象ワールド名・対応可否・サーバー稼働状況を含むデータパック一覧レスポンス。
    """

    supported: bool
    unsupported_reason: str = ""
    level_name: str = "world"
    datapacks_dir: str = ""
    server_running: bool = False
    items: list[DatapackItemOut] = Field(default_factory=list)


class DatapackToggleRequest(BaseModel):
    """
    EN: Request payload enabling or disabling an installed datapack entry.
    JA: インストール済みデータパックの有効・無効状態を切り替えるリクエストペイロード。
    """

    name: str = Field(..., min_length=1, max_length=255)
    enable: bool


class DatapackInstallRequest(BaseModel):
    """
    EN: Request payload installing a verified Modrinth Data Pack archive into the world datapacks folder.
    JA: 検証済み Modrinth Data Pack アーカイブをワールドの datapacks フォルダへ導入するリクエストペイロード。
    """

    file_url: str = Field(..., min_length=8, max_length=2048)
    filename: str = Field(..., min_length=1, max_length=255)
    project_id: Optional[str] = Field(default=None, max_length=64)


class DatapackLiveApplyRequest(BaseModel):
    """
    EN: Request payload dispatching a safe live datapack command to a running Minecraft server console.
    JA: 稼働中の Minecraft サーバーコンソールへ安全なデータパック操作コマンドを送信するリクエストペイロード。
    """

    action: Literal["reload", "enable", "disable"]
    name: Optional[str] = Field(default=None, max_length=255)
