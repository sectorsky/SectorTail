# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Validated options of the automated world reset action.
JA: 自動ワールドリセットのアクションで使う、検証済みの設定値。
"""

from __future__ import annotations

import re
from typing import Any, Literal, Mapping, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from services.world_reset.engine import SEED_PATTERN
from services.world_reset.errors import WorldResetError
from services.world_reset.layout import OVERWORLD, supports_worlds

TIMING_SCHEDULED = "scheduled"
TIMING_NEXT_START = "next_start"
ON_FAILURE_BLOCK = "block"
ON_FAILURE_START = "start"
MAX_BACKUP_KEEP = 50
MAX_ANNOUNCE_MINUTES = 60

_TARGET_PATTERN = re.compile(
    r"^(?:overworld|nether|the_end|dim:[a-z0-9_.-]+:[a-z0-9_./-]+|world:[^/\\:\x00-\x1f]{1,128})$"
)


class WorldResetOptions(BaseModel):
    """
    EN: Options of one automated reset. Defaults choose the least destructive behavior, and targets have none:
        an omitted selection must never be widened to every dimension.
    JA: 自動リセット 1 件の設定。既定値は影響が最も小さい動作とする。targets には既定値を設けず、
        指定漏れが全次元の消去に広がることを防ぐ。
    """

    model_config = ConfigDict(extra="ignore")

    timing: Literal["scheduled", "next_start"] = TIMING_SCHEDULED
    mode: Literal["terrain", "recreate"] = "terrain"
    targets: list[str] = Field(default_factory=list, max_length=64)
    seed_mode: Literal["random", "current", "fixed"] = "random"
    seed: str = Field(default="", max_length=64)
    keep_player_data: bool = True
    keep_packs: bool = True
    announce_minutes: int = Field(default=5, ge=0, le=MAX_ANNOUNCE_MINUTES)
    backup_enabled: bool = True
    backup_disabled_ack: bool = False
    backup_keep: int = Field(default=3, ge=1, le=MAX_BACKUP_KEEP)
    on_start_failure: Literal["block", "start"] = ON_FAILURE_BLOCK


def parse_options(params: Mapping[str, Any], server_type: Optional[str] = None) -> WorldResetOptions:
    """
    EN: Validate action parameters, including edition limits when the server type is known.
    JA: アクションの設定値を検証する。サーバー種別が分かる場合はエディションの制約も確認する。
    """
    values = {key: value for key, value in params.items() if value is not None and value != ""}
    is_bedrock = (server_type or "").strip().lower() == "bedrock"
    if is_bedrock:
        # EN: Bedrock stores all dimensions and players in one database, so neither can be selected separately.
        # JA: Bedrock は全次元とプレイヤーデータを 1 つの DB に保存するため、個別に選択できない。
        values.setdefault("targets", [OVERWORLD])
        values.setdefault("keep_player_data", False)
    try:
        options = WorldResetOptions.model_validate(values)
    except ValidationError as exc:
        raise WorldResetError("options_invalid", str(exc.errors()[0].get("loc"))) from exc

    if server_type is not None and not supports_worlds(server_type):
        raise WorldResetError("unsupported_server_type", server_type)
    if options.mode == "terrain":
        if not options.targets:
            raise WorldResetError("targets_required")
        if not all(_TARGET_PATTERN.match(item) and ".." not in item for item in options.targets):
            raise WorldResetError("options_invalid", "targets")
        if is_bedrock and options.targets != [OVERWORLD]:
            raise WorldResetError("bedrock_targets_unsupported")
    else:
        if is_bedrock and options.keep_player_data:
            raise WorldResetError("bedrock_player_data_unsupported")
        if options.seed_mode == "fixed" and (
            not SEED_PATTERN.match(options.seed) or options.seed != options.seed.strip()
        ):
            raise WorldResetError("seed_invalid")
    if not options.backup_enabled and not options.backup_disabled_ack:
        raise WorldResetError("backup_ack_required")
    return options
