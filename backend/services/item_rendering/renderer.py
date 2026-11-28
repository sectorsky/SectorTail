# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Pure-Python software renderer synthesizing 64x64 item and block icons with Pillow.
JA: Pillow のみを用いて 64x64 のアイテムおよびブロックアイコンを合成する純粋 Python ソフトウェアレンダラー。
"""

from __future__ import annotations

import hashlib
import io
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from core.logging import get_logger
from PIL import Image, ImageChops, ImageDraw, ImageEnhance

from services.item_assets.types import ModelResolutionResult
from services.item_rendering.projection import get_affine_transform, project_cuboid_elements

logger = get_logger(__name__)

_HEX_COLOR_RE = re.compile(r"^#?([0-9a-fA-F]{6})$")


def _crop_animation_frame(img: Image.Image) -> Image.Image:
    """
    EN: Convert image to RGBA and extract the top square frame when given a vertical flipbook strip.
    JA: 画像を RGBA 化し、縦長アニメーションストリップの場合は先頭の正方形フレームのみを切り出す。
    """
    rgba = img.convert("RGBA") if img.mode != "RGBA" else img
    w, h = rgba.size
    if w > 0 and h > w and h % w == 0:
        return rgba.crop((0, 0, w, w))
    return rgba


def _pad_patch_edges(patch: Image.Image) -> Image.Image:
    """
    EN: Add a 1px edge-clamped border around a texture patch so NEAREST affine sampling never bleeds transparency at seams.
    JA: ニアレストネイバーのアフィン変換境界で透明抜けやギザつきが起きないよう、上下左右に 1px の端色パディングを付与する。
    """
    pw, ph = patch.size
    padded = Image.new("RGBA", (pw + 2, ph + 2), (0, 0, 0, 0))
    padded.paste(patch, (1, 1))
    padded.paste(patch.crop((0, 0, pw, 1)), (1, 0))
    padded.paste(patch.crop((0, ph - 1, pw, ph)), (1, ph + 1))
    padded.paste(padded.crop((1, 0, 2, ph + 2)), (0, 0))
    padded.paste(padded.crop((pw, 0, pw + 1, ph + 2)), (pw + 1, 0))
    return padded


def parse_tint_color(tint: Optional[str]) -> Optional[Tuple[int, int, int]]:
    """
    EN: Parse hexadecimal or integer color string into an RGB 3-tuple.
    JA: 16進数または整数文字列のカラー表現を RGB 3 値タプルに変換する。
    """
    if not tint:
        return None
    cleaned = str(tint).strip()
    match = _HEX_COLOR_RE.match(cleaned)
    if match:
        hex_val = match.group(1)
        return (int(hex_val[0:2], 16), int(hex_val[2:4], 16), int(hex_val[4:6], 16))
    if cleaned.isdigit():
        val = int(cleaned)
        return ((val >> 16) & 0xFF, (val >> 8) & 0xFF, val & 0xFF)
    return None


def canonical_icon_render_hash(namespace: str, item_name: str, tint: Optional[str] = None) -> str:
    """
    EN: Compute canonical deterministic 16-char hash from namespace, item name, and normalized tint RGB.
    JA: ネームスペース、アイテム名、および正規化された染色カラーから決定論的な 16 文字描画ハッシュを算出する。
    """
    rgb = parse_tint_color(tint)
    tint_norm = f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}" if rgb else ""
    raw = f"v2|{(namespace or '').strip().lower()}:{(item_name or '').strip().lower()}:{tint_norm}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def apply_lighting(img: Image.Image, factor: float) -> Image.Image:
    """
    EN: Multiply image RGB channels by directional lighting factor, preserving alpha.
    JA: アルファチャンネルを保持したまま画像の RGB チャンネルに光量乗数を乗算する。
    """
    if factor >= 0.999:
        return img
    r, g, b, a = img.split()
    rgb = Image.merge("RGB", (r, g, b))
    shaded_rgb = ImageEnhance.Brightness(rgb).enhance(factor)
    sr, sg, sb = shaded_rgb.split()
    return Image.merge("RGBA", (sr, sg, sb, a))


def apply_tint(img: Image.Image, tint_rgb: Tuple[int, int, int]) -> Image.Image:
    """
    EN: Multiply layer RGB channels by normalized tint color RGB.
    JA: レイヤーの RGB チャンネルに正規化された色合い RGB を乗算合成する。
    """
    r, g, b, a = img.split()
    tr, tg, tb = tint_rgb
    r = r.point(lambda p: (p * tr) // 255)
    g = g.point(lambda p: (p * tg) // 255)
    b = b.point(lambda p: (p * tb) // 255)
    return Image.merge("RGBA", (r, g, b, a))


class ItemIconRenderer:
    """
    EN: Lightweight software projection and layer renderer generating 64x64 PNG icons.
    JA: 64x64 PNG アイコンを生成する軽量ソフトウェア投影およびレイヤーレンダラー。
    """

    @classmethod
    def render_2d_layers(
        cls,
        layers: List[Image.Image],
        tint_rgb: Optional[Tuple[int, int, int]] = None,
        tint_layer_index: int = 0,
        layer_tints: Optional[Dict[int, Tuple[int, int, int]]] = None,
    ) -> Image.Image:
        """
        EN: Combine 2D item texture layers scaled with nearest-neighbor to 64x64 with optional per-layer tinting.
        JA: ニアレストネイバーで 64x64 に拡大した 2D テクスチャレイヤー群をレイヤー別ティント適用付きで重ね合わせ合成する。
        """
        canvas = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        effective_tints: Dict[int, Tuple[int, int, int]] = dict(layer_tints) if layer_tints else {}
        if tint_rgb is not None:
            effective_tints[tint_layer_index] = tint_rgb

        for idx, layer in enumerate(layers):
            rgba_layer = _crop_animation_frame(layer)
            layer_tint = effective_tints.get(idx)
            if layer_tint is not None:
                rgba_layer = apply_tint(rgba_layer, layer_tint)
            scaled = rgba_layer.resize((64, 64), resample=Image.Resampling.NEAREST)
            canvas.alpha_composite(scaled)
        return canvas

    @classmethod
    def render_3d_cuboids(
        cls,
        model_res: ModelResolutionResult,
        texture_loader: Callable[[str], Optional[Image.Image]],
        tint_rgb: Optional[Tuple[int, int, int]] = None,
    ) -> Image.Image:
        """
        EN: Project and render 3D cuboid elements onto 64x64 canvas with GUI lighting, tints, and clean seam alpha compositing.
        JA: GUI ライティング、ティント、および境界シーム対策付きアルファ合成を適用して 3D 直方体要素を 64x64 に描画する。
        """
        visible_faces = project_cuboid_elements(model_res.elements, scale=1.75)

        resolved_tints: Dict[int, Tuple[int, int, int]] = {}
        for t_idx, hex_val in (model_res.layer_tints or {}).items():
            parsed = parse_tint_color(hex_val)
            if parsed is not None:
                resolved_tints[int(t_idx)] = parsed
        if tint_rgb is not None:
            resolved_tints[0] = tint_rgb

        texture_cache: Dict[str, Optional[Image.Image]] = {}

        def _get_face_tex(face_tex_ref: str) -> Optional[Image.Image]:
            clean_ref = face_tex_ref.lstrip("#")
            actual_tex_name = model_res.textures.get(clean_ref, face_tex_ref)
            if actual_tex_name not in texture_cache:
                loaded = texture_loader(actual_tex_name)
                texture_cache[actual_tex_name] = _crop_animation_frame(loaded) if loaded else None
            tex_img = texture_cache[actual_tex_name]
            if not tex_img and model_res.primary_texture:
                pt_key = model_res.primary_texture.texture_path
                if pt_key not in texture_cache:
                    loaded_pt = texture_loader(pt_key)
                    texture_cache[pt_key] = _crop_animation_frame(loaded_pt) if loaded_pt else None
                tex_img = texture_cache[pt_key]
            return tex_img

        def _build_patch(tex_img: Image.Image, face_def: Any) -> Image.Image:
            tw, th = tex_img.size
            uv = face_def.uv or [0.0, 0.0, 16.0, 16.0]
            u0, v0, u1, v1 = uv

            px0 = int(round((min(u0, u1) / 16.0) * tw))
            py0 = int(round((min(v0, v1) / 16.0) * th))
            px1 = int(round((max(u0, u1) / 16.0) * tw))
            py1 = int(round((max(v0, v1) / 16.0) * th))

            px0 = max(0, min(tw - 1, px0))
            py0 = max(0, min(th - 1, py0))
            px1 = max(px0 + 1, min(tw, px1))
            py1 = max(py0 + 1, min(th, py1))

            patch = tex_img.crop((px0, py0, px1, py1))
            if u0 > u1:
                patch = patch.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            if v0 > v1:
                patch = patch.transpose(Image.Transpose.FLIP_TOP_BOTTOM)

            rot = int(getattr(face_def, "rotation", 0) or 0) % 360
            if rot == 90:
                patch = patch.transpose(Image.Transpose.ROTATE_270)
            elif rot == 180:
                patch = patch.transpose(Image.Transpose.ROTATE_180)
            elif rot == 270:
                patch = patch.transpose(Image.Transpose.ROTATE_90)
            return patch

        # EN: Re-project with backfaces when simple translucent/cutout blocks (glass, leaves, ice, lantern) show internal faces.
        # JA: ガラス・氷・葉・ランタン等の半透明/透過ブロックで内部背面が見える場合、背面を含めて再投影する。
        if model_res.model_type in ("json_standard", "composite") and len(model_res.elements) <= 6:
            needs_backfaces = False
            for face in visible_faces:
                t_img = _get_face_tex(face.face_def.texture)
                if not t_img:
                    continue
                p_check = _build_patch(t_img, face.face_def)
                a_min, a_max = p_check.getchannel("A").getextrema()
                if a_min < 255 and a_max > 0:
                    needs_backfaces = True
                    break
            if needs_backfaces:
                visible_faces = project_cuboid_elements(model_res.elements, scale=1.75, include_backfaces=True)

        canvas = Image.new("RGBA", (64, 64), (0, 0, 0, 0))

        for face in visible_faces:
            tex_img = _get_face_tex(face.face_def.texture)
            if not tex_img:
                continue

            uv_points = getattr(face.face_def, "uv_points", None)
            if uv_points and len(uv_points) >= 3 and len(face.screen_pts) >= 3:
                full_patch = apply_lighting(tex_img, face.lighting)
                tint_idx = face.face_def.tintindex
                if tint_idx is not None and tint_idx >= 0 and tint_idx in resolved_tints:
                    full_patch = apply_tint(full_patch, resolved_tints[tint_idx])
                tw, th = full_patch.size
                padded = _pad_patch_edges(full_patch)
                src_pts = []
                for uv_pt in uv_points[:3]:
                    u_val = max(0.0, min(1.0, float(uv_pt[0])))
                    v_val = max(0.0, min(1.0, float(uv_pt[1])))
                    src_pts.append((1.0 + u_val * tw, 1.0 + (1.0 - v_val) * th))
            else:
                patch = _build_patch(tex_img, face.face_def)
                patch = apply_lighting(patch, face.lighting)

                tint_idx = face.face_def.tintindex
                if tint_idx is not None and tint_idx >= 0 and tint_idx in resolved_tints:
                    patch = apply_tint(patch, resolved_tints[tint_idx])

                pw, ph = patch.size
                padded = _pad_patch_edges(patch)
                src_pts = [(1.0, 1.0), (1.0 + float(pw), 1.0), (1.0 + float(pw), 1.0 + float(ph))]

            matrix = get_affine_transform(face.screen_pts, src_pts)
            if not matrix:
                continue

            transformed = padded.transform(
                (64, 64),
                Image.Transform.AFFINE,
                matrix,
                resample=Image.Resampling.NEAREST,
            )

            mask = Image.new("L", (64, 64), 0)
            ImageDraw.Draw(mask).polygon(face.screen_pts, fill=255, outline=255)

            tr_alpha = ImageChops.multiply(transformed.getchannel("A"), mask)
            transformed.putalpha(tr_alpha)
            canvas = Image.alpha_composite(canvas, transformed)

        return canvas

    @classmethod
    def render_to_png_bytes(
        cls,
        server_dir: str,
        server_id: str,
        namespace: str,
        item_id: str,
        tint: Optional[str] = None,
    ) -> bytes:
        """
        EN: High-level rendering method synthesizing 64x64 PNG bytes from local server archives.
        JA: ローカルサーバーアーカイブから 64x64 PNG バイナリを合成する上位レンダリングメソッド。
        """
        from services.item_asset_service import ItemAssetService

        model_res = ItemAssetService.resolve_item_model(server_dir, server_id, namespace, item_id)
        tint_rgb = parse_tint_color(tint)

        def _load_texture(tex_ref: str) -> Optional[Image.Image]:
            resolved_ref = tex_ref
            seen_vars = set()
            while isinstance(resolved_ref, str) and resolved_ref.startswith("#"):
                var_name = resolved_ref[1:]
                if var_name in seen_vars or var_name not in model_res.textures:
                    break
                seen_vars.add(var_name)
                resolved_ref = model_res.textures[var_name]

            if not resolved_ref or str(resolved_ref).startswith("#"):
                return None

            raw = ItemAssetService.get_texture_bytes_by_ref(
                server_dir, server_id, str(resolved_ref), default_ns=namespace
            )
            if raw:
                try:
                    return _crop_animation_frame(Image.open(io.BytesIO(raw)))
                except Exception:  # noqa: BLE001
                    return None
            return None

        # Determine 2D vs 3D
        has_elements = len(model_res.elements) > 0

        if has_elements:
            result_img = cls.render_3d_cuboids(model_res, _load_texture, tint_rgb)
            if not result_img.getbbox() and model_res.resolution_stage == 4:
                from services.item_rendering.procedural import generate_procedural_texture

                result_img = cls.render_3d_cuboids(
                    model_res, lambda _ref: generate_procedural_texture(item_id), tint_rgb
                )
            # If 3D render ended up empty, fallback to 2D
            if not result_img.getbbox() and model_res.primary_texture:
                pt_img = _load_texture(model_res.primary_texture.texture_path)
                if pt_img:
                    result_img = cls.render_2d_layers([pt_img], tint_rgb)
        else:
            # 2D layer stacking preserving exact tintindex alignment
            layer_images: List[Image.Image] = []
            mapped_tints: Dict[int, Tuple[int, int, int]] = {}
            for layer_idx in range(16):
                lk = f"layer{layer_idx}"
                if lk not in model_res.textures:
                    if layer_idx == 0:
                        continue
                    break
                img = _load_texture(model_res.textures[lk])
                if img:
                    pos_idx = len(layer_images)
                    layer_images.append(img)
                    if layer_idx in model_res.layer_tints:
                        parsed_t = parse_tint_color(model_res.layer_tints[layer_idx])
                        if parsed_t is not None:
                            mapped_tints[pos_idx] = parsed_t
                    if tint_rgb is not None and layer_idx == 0:
                        mapped_tints[pos_idx] = tint_rgb

            if not layer_images and model_res.primary_texture:
                pt_img = _load_texture(model_res.primary_texture.texture_path)
                if pt_img:
                    layer_images.append(pt_img)
                    if tint_rgb is not None:
                        mapped_tints[0] = tint_rgb

            if layer_images:
                result_img = cls.render_2d_layers(layer_images, layer_tints=mapped_tints)
            else:
                result_img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))

        # EN: Guarantee non-empty icon output via procedural pixel-art synthesis
        # JA: プロシージャルピクセルアート合成により非空アイコン出力を保証する
        if not result_img.getbbox():
            from services.item_rendering.procedural import generate_procedural_sprite

            sprite_16 = generate_procedural_sprite(item_id, tint_rgb)
            result_img = sprite_16.resize((64, 64), resample=Image.Resampling.NEAREST)

        out_io = io.BytesIO()
        result_img.save(out_io, format="PNG")
        return out_io.getvalue()
