# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Unit and integration tests for 64x64 software renderer, CPU adaptive queue, and icon cache API.
JA: 64x64 ソフトウェアレンダラー、CPU 負荷適応型キュー、およびアイコンキャッシュ API の単体・統合テスト。
"""

from __future__ import annotations

import base64
import io
import json
import zipfile

import pytest
from PIL import Image
from services.item_assets.types import ModelElement, ModelFace, ModelResolutionResult
from services.item_icon_queue import ItemIconQueue
from services.item_rendering.projection import (
    compute_cuboid_face_corners,
    project_3d_point,
    rotate_normal,
)
from services.item_rendering.renderer import ItemIconRenderer, apply_lighting, apply_tint, parse_tint_color


def test_projection_math_and_culling() -> None:
    """
    EN: Verify standard GUI camera angles project 3D points and cull back-facing normals.
    JA: 標準 GUI カメラ角度が 3D 座標を投影し、背面法線をカリングすることを検証する。
    """
    sx, sy, sz = project_3d_point(8.0, 16.0, 8.0, scale=1.75)
    assert sx == 32.0
    assert sz > 0

    # Top face (+Y) normal should be visible (facing camera in eye space)
    up_norm = rotate_normal(0.0, 1.0, 0.0)
    assert up_norm[2] > 0

    # Bottom face (-Y) normal should be culled
    down_norm = rotate_normal(0.0, -1.0, 0.0)
    assert down_norm[2] < 0

    corners = compute_cuboid_face_corners([0.0, 0.0, 0.0], [16.0, 16.0, 16.0], "up")
    assert len(corners) == 4
    assert corners[0] == (0.0, 16.0, 0.0)


def test_lighting_and_tint_application() -> None:
    """
    EN: Verify directional lighting multipliers and RGB color tint multiplication.
    JA: 指向性光量乗数および RGB カラー色合い乗算が正しく適用されることを検証する。
    """
    im = Image.new("RGBA", (2, 2), (200, 100, 50, 255))

    # Test lighting 0.8 (north/south)
    lit = apply_lighting(im, 0.8)
    r, g, b, a = lit.getpixel((0, 0))
    assert r == 160 and g == 80 and b == 40 and a == 255

    # Test tint parsing and multiplication
    tint_rgb = parse_tint_color("#ff8000")
    assert tint_rgb == (255, 128, 0)

    white_im = Image.new("RGBA", (2, 2), (255, 255, 255, 255))
    tinted = apply_tint(white_im, tint_rgb)
    tr, tg, tb, ta = tinted.getpixel((0, 0))
    assert tr == 255 and tg == 128 and tb == 0 and ta == 255


def test_2d_layer_rendering() -> None:
    """
    EN: Verify 2D item layer stacking with nearest neighbor scaling to 64x64.
    JA: ニアレストネイバー拡大による 64x64 への 2D アイテムレイヤー重ね合わせを検証する。
    """
    layer0 = Image.new("RGBA", (16, 16), (255, 0, 0, 255))
    layer1 = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    layer1.putpixel((8, 8), (0, 255, 0, 255))

    result = ItemIconRenderer.render_2d_layers([layer0, layer1])
    assert result.size == (64, 64)
    assert result.mode == "RGBA"
    # Layer 1 pixel should be composited over Layer 0
    assert result.getpixel((32, 32)) == (0, 255, 0, 255)


def test_3d_cuboid_rendering() -> None:
    """
    EN: Verify 3D cuboid projection and lighting onto 64x64 canvas.
    JA: 64x64 キャンバスへの 3D 直方体投影およびライティング処理を検証する。
    """
    elem = ModelElement(
        from_pos=[0.0, 0.0, 0.0],
        to_pos=[16.0, 16.0, 16.0],
        faces={
            "up": ModelFace(texture="#texture", uv=[0.0, 0.0, 16.0, 16.0]),
            "north": ModelFace(texture="#texture", uv=[0.0, 0.0, 16.0, 16.0]),
            "east": ModelFace(texture="#texture", uv=[0.0, 0.0, 16.0, 16.0]),
        },
    )
    model = ModelResolutionResult(
        namespace="minecraft",
        item_id="stone",
        resolution_stage=1,
        model_type="json_standard",
        textures={"texture": "minecraft:block/stone"},
        elements=[elem],
    )

    tex = Image.new("RGBA", (16, 16), (120, 120, 120, 255))

    def _loader(tex_ref: str) -> Image.Image:
        return tex

    rendered = ItemIconRenderer.render_3d_cuboids(model, _loader)
    assert rendered.size == (64, 64)
    # Check that non-empty pixels exist
    bbox = rendered.getbbox()
    assert bbox is not None


def test_item_icon_queue_caching_and_paths(tmp_path) -> None:
    """
    EN: Verify icon disk caching checks and deduplicated enqueueing behavior.
    JA: アイコンのディスクキャッシュ確認および重複排除キュー登録の挙動を検証する。
    """
    server_id = "test-queue-srv"
    render_hash = "abcdef0123456789"

    # Initially not cached
    assert not ItemIconQueue.is_cached(server_id, render_hash)

    # Enqueue task
    queued = ItemIconQueue.enqueue(
        server_dir=str(tmp_path),
        server_id=server_id,
        namespace="minecraft",
        item_id="diamond_sword",
        render_hash=render_hash,
    )
    assert queued is True

    # Duplicate enqueue should be rejected
    queued_again = ItemIconQueue.enqueue(
        server_dir=str(tmp_path),
        server_id=server_id,
        namespace="minecraft",
        item_id="diamond_sword",
        render_hash=render_hash,
    )
    assert queued_again is False


@pytest.mark.asyncio
async def test_player_item_icon_api_flow(async_client, db_session, admin_user, admin_token, tmp_path) -> None:
    """
    EN: Integration test verifying icon streaming, 3D render spec, and client Write-Back cache endpoint.
    JA: アイコン配信、3D レンダースペック取得、およびクライアント Write-Back キャッシュ API の統合テスト。
    """
    from models import MinecraftServer

    server_dir = tmp_path / "server_icon_test"
    server_dir.mkdir()
    mods_dir = server_dir / "mods"
    mods_dir.mkdir()

    jar_path = mods_dir / "test_item.jar"
    model_json = {
        "parent": "minecraft:item/generated",
        "textures": {"layer0": "test_gear:item/ruby_dagger"},
    }

    raw_png = io.BytesIO()
    Image.new("RGBA", (16, 16), (220, 40, 40, 255)).save(raw_png, format="PNG")
    png_bytes = raw_png.getvalue()

    with zipfile.ZipFile(str(jar_path), "w") as zf:
        zf.writestr(
            "assets/test_gear/models/item/ruby_dagger.json",
            json.dumps(model_json).encode("utf-8"),
        )
        zf.writestr(
            "assets/test_gear/textures/item/ruby_dagger.png",
            png_bytes,
        )

    server_id = "test-icon-srv-001"
    server = MinecraftServer(
        id=server_id,
        name="Icon Test Server",
        directory=str(server_dir),
        server_type="paper",
    )
    db_session.add(server)
    await db_session.commit()

    headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. GET item-icon (2D on-demand synthesis)
    icon_resp = await async_client.get(
        f"/api/servers/{server_id}/players/item-icon/test_gear/ruby_dagger?hash=test12345",
        headers=headers,
    )
    assert icon_resp.status_code == 200
    assert icon_resp.headers["content-type"] == "image/png"
    assert icon_resp.content.startswith(b"\x89PNG\r\n\x1a\n")

    # Second fetch should hit disk cache
    cached_resp = await async_client.get(
        f"/api/servers/{server_id}/players/item-icon/test_gear/ruby_dagger?hash=test12345",
        headers=headers,
    )
    assert cached_resp.status_code == 200
    assert "private, max-age=86400" in cached_resp.headers.get("cache-control", "")

    # Unauthenticated fetch must fail cleanly with HTTP 401 when no user override is active
    from core.security import get_current_user
    from main import app

    saved_override = app.dependency_overrides.pop(get_current_user, None)
    try:
        unauth_resp = await async_client.get(
            f"/api/servers/{server_id}/players/item-icon/test_gear/ruby_dagger?hash=test12345"
        )
        assert unauth_resp.status_code == 401
    finally:
        if saved_override is not None:
            app.dependency_overrides[get_current_user] = saved_override

    # 2. GET item-render-spec
    spec_resp = await async_client.get(
        f"/api/servers/{server_id}/players/item-render-spec/test_gear/ruby_dagger",
        headers=headers,
    )
    assert spec_resp.status_code == 200
    spec_data = spec_resp.json()
    assert spec_data["namespace"] == "test_gear"
    assert spec_data["item_name"] == "ruby_dagger"
    assert "layer0" in spec_data["textures"]
    assert spec_data["textures"]["layer0"].startswith("data:image/png;base64,")

    # 3. POST item-icon-cache (Write-Back)
    client_canvas = Image.new("RGBA", (64, 64), (10, 200, 50, 255))
    c_buf = io.BytesIO()
    client_canvas.save(c_buf, format="PNG")
    valid_b64 = base64.b64encode(c_buf.getvalue()).decode("ascii")

    # Valid write-back batch
    wb_resp = await async_client.post(
        f"/api/servers/{server_id}/players/item-icon-cache",
        json={
            "icons": [
                {"render_hash": "wb_hash_001", "png_base64": f"data:image/png;base64,{valid_b64}"},
                {"render_hash": "invalid_too_big", "png_base64": base64.b64encode(b"A" * 60000).decode("ascii")},
            ]
        },
        headers=headers,
    )
    assert wb_resp.status_code == 200
    res_json = wb_resp.json()
    assert res_json["saved"] == 1
    assert res_json["rejected"] == 1

    # Verify that the written back icon is now directly cached on disk
    assert ItemIconQueue.is_cached(server_id, "wb_hash_001")


def test_renderer_transparency_backfaces_and_animated_strips() -> None:
    """
    EN: Verify glass center alpha preservation, translucent backfaces, flipbook top-frame cropping, and layer tints.
    JA: ガラス中央の透過保持、半透明背面投影、縦長アニメーションストリップ先頭切出し、およびレイヤーティントを検証する。
    """
    # 1) Glass-like texture with transparent center containing hidden gray RGB
    glass_tex = Image.new("RGBA", (16, 16), (128, 128, 128, 0))
    for i in range(16):
        glass_tex.putpixel((i, 0), (190, 220, 230, 255))
        glass_tex.putpixel((i, 15), (190, 220, 230, 255))
        glass_tex.putpixel((0, i), (190, 220, 230, 255))
        glass_tex.putpixel((15, i), (190, 220, 230, 255))

    cube = ModelElement(
        from_pos=[0.0, 0.0, 0.0],
        to_pos=[16.0, 16.0, 16.0],
        faces={
            fname: ModelFace(texture="#all", uv=[0.0, 0.0, 16.0, 16.0])
            for fname in ("up", "down", "north", "south", "east", "west")
        },
    )
    glass_model = ModelResolutionResult(
        namespace="minecraft",
        item_id="glass",
        resolution_stage=1,
        model_type="json_standard",
        textures={"all": "minecraft:block/glass"},
        elements=[cube],
    )
    rendered_glass = ItemIconRenderer.render_3d_cuboids(glass_model, lambda _k: glass_tex)
    # Interior face panes (off-center from isometric frame pillars) remain transparent; corner edge stays opaque
    assert rendered_glass.getpixel((26, 20))[3] == 0
    assert rendered_glass.getpixel((40, 34))[3] == 0
    assert rendered_glass.getpixel((32, 32))[3] == 255
    assert rendered_glass.getbbox() is not None

    # 2) Vertical flipbook strip (16x48): top frame red, lower frames blue -> crops top frame only
    strip = Image.new("RGBA", (16, 48), (0, 0, 255, 255))
    top_frame = Image.new("RGBA", (16, 16), (255, 0, 0, 255))
    strip.paste(top_frame, (0, 0))
    rendered_2d = ItemIconRenderer.render_2d_layers(
        [strip, Image.new("RGBA", (16, 16), (0, 255, 0, 0))],
        layer_tints={0: (255, 255, 255)},
    )
    assert rendered_2d.getpixel((32, 32)) == (255, 0, 0, 255)

    # 3) Per-face tintindex isolation on 3D cuboid (tintindex 0 gets layer_tints[0], untinted faces stay white)
    tinted_tex = Image.new("RGBA", (16, 16), (255, 255, 255, 255))
    mixed_cube = ModelElement(
        from_pos=[0.0, 0.0, 0.0],
        to_pos=[16.0, 16.0, 16.0],
        faces={
            "up": ModelFace(texture="#tex", uv=[0.0, 0.0, 16.0, 16.0], tintindex=0),
            "north": ModelFace(texture="#tex", uv=[0.0, 0.0, 16.0, 16.0], tintindex=None),
        },
    )
    tinted_model = ModelResolutionResult(
        namespace="minecraft",
        item_id="grass_block",
        resolution_stage=1,
        model_type="json_standard",
        textures={"tex": "minecraft:block/grass_top"},
        elements=[mixed_cube],
        layer_tints={0: "#00ff00"},
    )
    rendered_tinted = ItemIconRenderer.render_3d_cuboids(tinted_model, lambda _k: tinted_tex)
    assert rendered_tinted.getpixel((32, 22))[:3] == (0, 255, 0)
    assert rendered_tinted.getpixel((38, 42))[0] == rendered_tinted.getpixel((38, 42))[2]
