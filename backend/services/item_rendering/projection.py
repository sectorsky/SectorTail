# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: 3D orthographic projection mathematics, GUI camera transformations, and face sorting.
JA: 3D 平行投影計算、GUI カメラ変換、および面の深度ソートモジュール。
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Tuple

from services.item_assets.types import ModelElement, ModelFace

# GUI standard camera angles (30 degrees tilt on X, 225 degrees rotation on Y)
_RAD_Y = math.radians(225.0)
_COS_Y = math.cos(_RAD_Y)
_SIN_Y = math.sin(_RAD_Y)

_RAD_X = math.radians(30.0)
_COS_X = math.cos(_RAD_X)
_SIN_X = math.sin(_RAD_X)

_LIGHTING_FACTORS = {
    "up": 1.0,
    "north": 0.8,
    "south": 0.8,
    "east": 0.6,
    "west": 0.6,
    "down": 0.5,
}

_FACE_NORMALS = {
    "up": (0.0, 1.0, 0.0),
    "down": (0.0, -1.0, 0.0),
    "north": (0.0, 0.0, -1.0),
    "south": (0.0, 0.0, 1.0),
    "west": (-1.0, 0.0, 0.0),
    "east": (1.0, 0.0, 0.0),
}


@dataclass
class ProjectedFace:
    """
    EN: Projected polygon face with 2D screen coordinates, depth value, and lighting multiplier.
    JA: 2D 画面座標、深度値、および光量乗数を持つ投影済みポリゴン面。
    """

    face_name: str
    face_def: ModelFace
    element: ModelElement
    screen_pts: List[Tuple[float, float]]
    depth: float
    lighting: float


def project_3d_point(
    x: float,
    y: float,
    z: float,
    cx: float = 8.0,
    cy: float = 8.0,
    cz: float = 8.0,
    scale: float = 1.75,
    screen_w: float = 64.0,
    screen_h: float = 64.0,
) -> Tuple[float, float, float]:
    """
    EN: Transform 3D block coordinate into 2D isometric GUI screen coordinates with depth.
    JA: 3D ブロック座標を等角 GUI 画面座標と深度値に平行投影変換する。
    """
    # 1) Center translation
    dx = x - cx
    dy = y - cy
    dz = z - cz

    # 2) Rotation about Y axis (225 degrees)
    x1 = dx * _COS_Y + dz * _SIN_Y
    y1 = dy
    z1 = -dx * _SIN_Y + dz * _COS_Y

    # 3) Rotation about X axis (30 degrees tilt)
    x2 = x1
    y2 = y1 * _COS_X - z1 * _SIN_X
    z2 = y1 * _SIN_X + z1 * _COS_X

    # 4) Orthographic projection to screen canvas
    sx = (screen_w / 2.0) + x2 * scale
    sy = (screen_h / 2.0) - y2 * scale
    return sx, sy, z2


def rotate_normal(vx: float, vy: float, vz: float) -> Tuple[float, float, float]:
    """
    EN: Rotate a 3D surface normal vector by the standard GUI camera angles.
    JA: 3D 表面法線ベクトルを標準 GUI カメラ角度で回転させる。
    """
    x1 = vx * _COS_Y + vz * _SIN_Y
    y1 = vy
    z1 = -vx * _SIN_Y + vz * _COS_Y

    x2 = x1
    y2 = y1 * _COS_X - z1 * _SIN_X
    z2 = y1 * _SIN_X + z1 * _COS_X
    return x2, y2, z2


def compute_cuboid_face_corners(
    from_pos: List[float], to_pos: List[float], face_name: str
) -> List[Tuple[float, float, float]]:
    """
    EN: Calculate 4 vertex coordinates for a given cuboid face in standard Minecraft orientation.
    JA: 直方体の指定面に対して Minecraft 標準の頂点順序で 4 つの 3D 座標を算出する。
    """
    x0, y0, z0 = from_pos
    x1, y1, z1 = to_pos

    if face_name == "up":
        # Top face (Y = y1): NW, NE, SE, SW
        return [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)]
    if face_name == "down":
        # Bottom face (Y = y0): SW, SE, NE, NW
        return [(x0, y0, z1), (x1, y0, z1), (x1, y0, z0), (x0, y0, z0)]
    if face_name == "north":
        # North face (Z = z0): NE, NW, SW, SE
        return [(x1, y1, z0), (x0, y1, z0), (x0, y0, z0), (x1, y0, z0)]
    if face_name == "south":
        # South face (Z = z1): NW, NE, SE, SW
        return [(x0, y1, z1), (x1, y1, z1), (x1, y0, z1), (x0, y0, z1)]
    if face_name == "west":
        # West face (X = x0): NW, SW, SW_down, NW_down
        return [(x0, y1, z0), (x0, y1, z1), (x0, y0, z1), (x0, y0, z0)]
    if face_name == "east":
        # East face (X = x1): SE, NE, NE_down, SE_down
        return [(x1, y1, z1), (x1, y1, z0), (x1, y0, z0), (x1, y0, z1)]

    # Fallback to generic front face
    return [(x0, y1, z1), (x1, y1, z1), (x1, y0, z1), (x0, y0, z1)]


def get_affine_transform(
    dst_pts: List[Tuple[float, float]], src_pts: List[Tuple[float, float]]
) -> Optional[Tuple[float, float, float, float, float, float]]:
    """
    EN: Compute 6-parameter affine transformation matrix from destination parallelogram to source quad.
    JA: 描画先平行四辺形から元テクスチャ矩形への 6 パラメータアフィン変換行列を算出する。
    """
    (x0, y0), (x1, y1), (x2, y2) = dst_pts[:3]
    (u0, v0), (u1, v1), (u2, v2) = src_pts[:3]

    det = x0 * (y1 - y2) + x1 * (y2 - y0) + x2 * (y0 - y1)
    if abs(det) < 1e-6:
        return None

    a00 = (y1 - y2) / det
    a01 = (y2 - y0) / det
    a02 = (y0 - y1) / det
    a10 = (x2 - x1) / det
    a11 = (x0 - x2) / det
    a12 = (x1 - x0) / det
    a20 = (x1 * y2 - x2 * y1) / det
    a21 = (x2 * y0 - x0 * y2) / det
    a22 = (x0 * y1 - x1 * y0) / det

    a = a00 * u0 + a01 * u1 + a02 * u2
    b = a10 * u0 + a11 * u1 + a12 * u2
    c = a20 * u0 + a21 * u1 + a22 * u2
    d = a00 * v0 + a01 * v1 + a02 * v2
    e = a10 * v0 + a11 * v1 + a12 * v2
    f = a20 * v0 + a21 * v1 + a22 * v2
    return (a, b, c, d, e, f)


def _apply_element_rotation_point(
    pt: Tuple[float, float, float],
    rotation_spec: Optional[dict],
) -> Tuple[float, float, float]:
    """
    EN: Rotate a 3D point around a Minecraft element rotation pivot, axis, angle, and optional rescale.
    JA: Minecraft モデル要素の rotation（中心点、回転軸、角度、および rescale）に従って 3D 頂点を変換する。
    """
    if not rotation_spec or not isinstance(rotation_spec, dict):
        return pt
    try:
        angle_deg = float(rotation_spec.get("angle", 0.0))
    except (TypeError, ValueError):
        return pt
    if abs(angle_deg) < 1e-6:
        return pt

    axis = str(rotation_spec.get("axis", "")).lower()
    if axis not in ("x", "y", "z"):
        return pt

    raw_origin = rotation_spec.get("origin", [8.0, 8.0, 8.0])
    if not isinstance(raw_origin, (list, tuple)) or len(raw_origin) < 3:
        ox, oy, oz = 8.0, 8.0, 8.0
    else:
        ox, oy, oz = float(raw_origin[0]), float(raw_origin[1]), float(raw_origin[2])

    dx = pt[0] - ox
    dy = pt[1] - oy
    dz = pt[2] - oz

    rad = math.radians(angle_deg)
    c = math.cos(rad)
    s = math.sin(rad)

    rescale = bool(rotation_spec.get("rescale", False))
    scale_factor = (1.0 / abs(c)) if (rescale and abs(c) > 1e-3) else 1.0

    if axis == "x":
        dy *= scale_factor
        dz *= scale_factor
        rx = dx
        ry = dy * c - dz * s
        rz = dy * s + dz * c
    elif axis == "y":
        dx *= scale_factor
        dz *= scale_factor
        rx = dx * c + dz * s
        ry = dy
        rz = -dx * s + dz * c
    else:
        dx *= scale_factor
        dy *= scale_factor
        rx = dx * c - dy * s
        ry = dx * s + dy * c
        rz = dz

    return (ox + rx, oy + ry, oz + rz)


def _apply_element_rotation_normal(
    norm: Tuple[float, float, float],
    rotation_spec: Optional[dict],
) -> Tuple[float, float, float]:
    """
    EN: Rotate and renormalize a 3D face normal vector using the element's axis and angle.
    JA: モデル要素の回転軸・角度で 3D 面法線ベクトルを回転し単位ベクトルへ正規化する。
    """
    if not rotation_spec or not isinstance(rotation_spec, dict):
        return norm
    try:
        angle_deg = float(rotation_spec.get("angle", 0.0))
    except (TypeError, ValueError):
        return norm
    if abs(angle_deg) < 1e-6:
        return norm

    axis = str(rotation_spec.get("axis", "")).lower()
    if axis not in ("x", "y", "z"):
        return norm

    nx, ny, nz = norm
    rad = math.radians(angle_deg)
    c = math.cos(rad)
    s = math.sin(rad)

    if axis == "x":
        rx, ry, rz = nx, ny * c - nz * s, ny * s + nz * c
    elif axis == "y":
        rx, ry, rz = nx * c + nz * s, ny, -nx * s + nz * c
    else:
        rx, ry, rz = nx * c - ny * s, nx * s + ny * c, nz

    length = math.sqrt(rx * rx + ry * ry + rz * rz)
    if length < 1e-9:
        return norm
    return (rx / length, ry / length, rz / length)


def _directional_lighting_for_normal(nx: float, ny: float, nz: float) -> float:
    """
    EN: Compute Minecraft-style directional shading multiplier smoothly from a world-space normal vector.
    JA: ワールド空間の法線ベクトルから Minecraft 準拠の滑らかな指向性光量乗数を算出する。
    """
    y_factor = 1.0 if ny >= 0.0 else 0.5
    return 0.8 * (nz * nz) + 0.6 * (nx * nx) + y_factor * (ny * ny)


def _compute_auto_camera(
    elements: List[ModelElement],
    default_center: Tuple[float, float, float],
    base_scale: float,
) -> Tuple[Tuple[float, float, float], float]:
    """
    EN: Re-center and fit scale only when geometry extends beyond standard 0..16 block space (e.g. beds, shields, banners).
    JA: ジオメトリが標準の 0..16 ブロック領域を超える場合（ベッド・盾・旗など）のみカメラ中心と倍率を自動フィットする。
    """
    if not elements:
        return default_center, base_scale

    all_pts: List[Tuple[float, float, float]] = []
    for e in elements:
        has_custom = False
        for f in e.faces.values():
            if getattr(f, "vertices", None):
                has_custom = True
                for v in f.vertices or []:
                    if len(v) >= 3:
                        all_pts.append(_apply_element_rotation_point((float(v[0]), float(v[1]), float(v[2])), e.rotation))
        if not has_custom:
            for cx_p in (e.from_pos[0], e.to_pos[0]):
                for cy_p in (e.from_pos[1], e.to_pos[1]):
                    for cz_p in (e.from_pos[2], e.to_pos[2]):
                        all_pts.append(_apply_element_rotation_point((cx_p, cy_p, cz_p), e.rotation))

    if not all_pts:
        return default_center, base_scale

    xs = [p[0] for p in all_pts]
    ys = [p[1] for p in all_pts]
    zs = [p[2] for p in all_pts]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    min_z, max_z = min(zs), max(zs)

    if min_x >= -0.5 and max_x <= 16.5 and min_y >= -0.5 and max_y <= 16.5 and min_z >= -0.5 and max_z <= 16.5:
        return default_center, base_scale

    cx = (min_x + max_x) / 2.0
    cy = (min_y + max_y) / 2.0
    cz = (min_z + max_z) / 2.0
    corners = [(x, y, z) for x in (min_x, max_x) for y in (min_y, max_y) for z in (min_z, max_z)]
    pts_at_unit = [
        project_3d_point(x, y, z, cx=cx, cy=cy, cz=cz, scale=1.0, screen_w=0.0, screen_h=0.0) for x, y, z in corners
    ]
    span_x = max(p[0] for p in pts_at_unit) - min(p[0] for p in pts_at_unit)
    span_y = max(p[1] for p in pts_at_unit) - min(p[1] for p in pts_at_unit)
    fit_scale = min(base_scale, 52.0 / max(span_x, span_y, 1e-6))
    return (cx, cy, cz), fit_scale


def project_cuboid_elements(
    elements: List[ModelElement],
    scale: float = 1.75,
    center: Tuple[float, float, float] = (8.0, 8.0, 8.0),
    include_backfaces: bool = False,
    auto_fit: bool = True,
) -> List[ProjectedFace]:
    """
    EN: Project all cuboid and polygon elements (including element rotations), cull backfaces, and sort by depth.
    JA: 要素回転を含む全直方体・ポリゴン要素を投影し、背面カリングおよび深度順ソートを実行する。
    """
    cam_center, cam_scale = _compute_auto_camera(elements, center, scale) if auto_fit else (center, scale)
    cx, cy, cz = cam_center
    sortable_faces: List[Tuple[Tuple[float, int, int], ProjectedFace]] = []

    for elem_idx, elem in enumerate(elements):
        for face_name, face_def in elem.faces.items():
            fname = face_name.lower()
            custom_verts = getattr(face_def, "vertices", None)
            if custom_verts and len(custom_verts) >= 3:
                raw_corners = [(float(p[0]), float(p[1]), float(p[2])) for p in custom_verts]
                raw_norm = getattr(face_def, "normal", None)
                if raw_norm and len(raw_norm) >= 3:
                    nlen = math.sqrt(raw_norm[0] ** 2 + raw_norm[1] ** 2 + raw_norm[2] ** 2)
                    norm = (
                        (raw_norm[0] / nlen, raw_norm[1] / nlen, raw_norm[2] / nlen)
                        if nlen > 1e-9
                        else (0.0, 1.0, 0.0)
                    )
                else:
                    p0, p1, p2 = raw_corners[0], raw_corners[1], raw_corners[2]
                    ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
                    vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
                    nx = uy * vz - uz * vy
                    ny = uz * vx - ux * vz
                    nz = ux * vy - uy * vx
                    nlen = math.sqrt(nx * nx + ny * ny + nz * nz)
                    norm = (nx / nlen, ny / nlen, nz / nlen) if nlen > 1e-9 else (0.0, 1.0, 0.0)
            else:
                norm = _FACE_NORMALS.get(fname)
                if not norm:
                    continue
                raw_corners = compute_cuboid_face_corners(elem.from_pos, elem.to_pos, fname)

            world_norm = _apply_element_rotation_normal(norm, elem.rotation)
            rot_norm = rotate_normal(*world_norm)
            is_front = rot_norm[2] > 0.0
            if not is_front and not include_backfaces:
                continue

            corners_3d = [_apply_element_rotation_point(pt, elem.rotation) for pt in raw_corners]
            proj_corners = [project_3d_point(x, y, z, cx=cx, cy=cy, cz=cz, scale=cam_scale) for x, y, z in corners_3d]

            screen_pts = [(p[0], p[1]) for p in proj_corners]
            avg_depth = sum(p[2] for p in proj_corners) / len(proj_corners)
            if elem.rotation or custom_verts:
                base_light = _directional_lighting_for_normal(*world_norm)
            else:
                base_light = _LIGHTING_FACTORS.get(fname, 0.8)
            lighting = base_light if is_front else base_light * 0.85

            proj_face = ProjectedFace(
                face_name=fname,
                face_def=face_def,
                element=elem,
                screen_pts=screen_pts,
                depth=avg_depth,
                lighting=lighting,
            )
            sort_key = (round(avg_depth, 5), 1 if is_front else 0, elem_idx)
            sortable_faces.append((sort_key, proj_face))

    # Sort faces from back to front (smaller depth is farther away)
    sortable_faces.sort(key=lambda item: item[0])
    return [item[1] for item in sortable_faces]
