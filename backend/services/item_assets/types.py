# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Data models and typing structures for Minecraft item assets, textures, and 3D geometries.
JA: Minecraft アイテムアセット、テクスチャ、および 3D ジオメトリ用のデータモデルと型定義。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class TextureSource:
    """
    EN: Represents resolved texture binary location within archive or filesystem.
    JA: アーカイブ内またはファイルシステム上で解決されたテクスチャバイナリの所在情報。
    """

    namespace: str
    texture_path: str
    archive_path: Optional[str] = None
    member_path: Optional[str] = None
    is_direct_file: bool = False


@dataclass
class ModelFace:
    """
    EN: Single face definition for a cuboid element or OBJ polygon with UV texture coordinates.
    JA: UV テクスチャ座標を持つ直方体エレメントまたは OBJ ポリゴンの単一ポリゴン面定義。
    """

    texture: str
    uv: List[float] = field(default_factory=lambda: [0.0, 0.0, 16.0, 16.0])
    cullface: Optional[str] = None
    rotation: int = 0
    tintindex: Optional[int] = None
    vertices: Optional[List[List[float]]] = None
    uv_points: Optional[List[List[float]]] = None
    normal: Optional[List[float]] = None


@dataclass
class ModelElement:
    """
    EN: Minecraft standard cuboid geometry element with boundary coordinates and faces.
    JA: 境界座標とポリゴン面定義を持つ Minecraft 標準の直方体ジオメトリ要素。
    """

    from_pos: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    to_pos: List[float] = field(default_factory=lambda: [16.0, 16.0, 16.0])
    faces: Dict[str, ModelFace] = field(default_factory=dict)
    rotation: Optional[Dict[str, Any]] = None
    shade: bool = True

    def to_dict(self) -> Dict[str, Any]:
        """
        EN: Serialize element to standard Minecraft model JSON format.
        JA: 標準の Minecraft モデル JSON 形式にエレメントをシリアライズする。
        """
        res: Dict[str, Any] = {
            "from": self.from_pos,
            "to": self.to_pos,
            "faces": {
                name: {
                    "texture": face.texture,
                    "uv": face.uv,
                    **(({"cullface": face.cullface}) if face.cullface else {}),
                    **(({"rotation": face.rotation}) if face.rotation else {}),
                    **(({"tintindex": face.tintindex}) if face.tintindex is not None else {}),
                    **(({"vertices": face.vertices}) if face.vertices is not None else {}),
                    **(({"uv_points": face.uv_points}) if face.uv_points is not None else {}),
                    **(({"normal": face.normal}) if face.normal is not None else {}),
                }
                for name, face in self.faces.items()
            },
            "shade": self.shade,
        }
        if self.rotation:
            res["rotation"] = self.rotation
        return res


@dataclass
class ModelResolutionResult:
    """
    EN: Comprehensive result of multi-stage item model and texture resolution.
    JA: 多段階モデルおよびテクスチャ解決の総合結果オブジェクト。
    """

    namespace: str
    item_id: str
    resolution_stage: int
    model_type: str  # 'json_standard', 'obj', 'geckolib', 'bedrock_geo', 'dynamic_mesh', 'inferred'
    textures: Dict[str, str] = field(default_factory=dict)
    primary_texture: Optional[TextureSource] = None
    elements: List[ModelElement] = field(default_factory=list)
    display: Dict[str, Any] = field(default_factory=dict)
    loader: Optional[str] = None
    raw_model_json: Optional[Dict[str, Any]] = None
    layer_tints: Dict[int, str] = field(default_factory=dict)

    @property
    def resolved(self) -> bool:
        """
        EN: Return whether model or texture resolution succeeded.
        JA: モデルまたはテクスチャの解決に成功したかどうかを判定する。
        """
        return self.primary_texture is not None or len(self.elements) > 0

    def to_dict(self) -> Dict[str, Any]:
        """
        EN: Convert resolution result to serializable dictionary representation.
        JA: 解決結果を JSON シリアライズ可能な辞書表現へ変換する。
        """
        return {
            "namespace": self.namespace,
            "item_id": self.item_id,
            "resolution_stage": self.resolution_stage,
            "model_type": self.model_type,
            "textures": self.textures,
            "layer_tints": self.layer_tints,
            "primary_texture": {
                "namespace": self.primary_texture.namespace,
                "texture_path": self.primary_texture.texture_path,
                "archive_path": self.primary_texture.archive_path,
                "member_path": self.primary_texture.member_path,
            }
            if self.primary_texture
            else None,
            "elements": [elem.to_dict() for elem in self.elements],
            "display": self.display,
            "loader": self.loader,
        }
