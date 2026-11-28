# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Minecraft item asset indexing, 3D model resolution, and localization subsystem.
JA: Minecraft アイテムアセット目次、3Dモデル解決、および多言語ローカライズ基盤サブシステム。
"""

from __future__ import annotations

from services.item_assets.mesh_generator import generate_builtin_entity_mesh
from services.item_assets.model_resolver import ModelResolver
from services.item_assets.types import ModelElement, ModelResolutionResult, TextureSource

__all__ = [
    "ModelElement",
    "ModelResolutionResult",
    "ModelResolver",
    "TextureSource",
    "generate_builtin_entity_mesh",
]
