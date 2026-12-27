# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Integration tests for extraction engine core, background worker, and local directory imports.
JA: 展開エンジンコア、バックグラウンドワーカー、およびローカルインポートの統合テスト。
"""

import asyncio
import hashlib
import io
import json
import os
import stat
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

import models  # noqa: E402, F401  (メタデータ登録)
from core.config import settings  # noqa: E402
from database import Base, get_db  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from models import AuditLog, ImportSession, MinecraftServer, User  # noqa: E402
from routers import import_local, import_sessions  # noqa: E402
from services import import_session_service as svc  # noqa: E402
from services.import_engine import archives, flatten, minecraft_detect, os_fixups, safety  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402


def _make_user(user_id: str, role: str = "user") -> User:
    return User(id=user_id, username=f"user-{user_id}", hashed_password="x", role=role, is_active=True)


@pytest.fixture()
def app_ctx(tmp_path, monkeypatch):
    """
    EN: Fixture assembling temporary DB, server directory, and test FastAPI app.
    JA: 一時DB、サーバーディレクトリ、およびテスト用FastAPIアプリを構成するフィクスチャ。
    """
    db_path = tmp_path / "test_import_execution.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}", poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def _create():
        async with engine.begin() as conn:
            await conn.run_sync(
                Base.metadata.create_all,
                tables=[
                    User.__table__,
                    AuditLog.__table__,
                    models.MinecraftServer.__table__,
                    ImportSession.__table__,
                    models.ImportTask.__table__,
                ],
            )

    asyncio.run(_create())

    owner = _make_user("owner-1")

    async def _seed():
        async with session_factory() as db:
            db.add(owner)
            await db.commit()

    asyncio.run(_seed())

    # ディスク容量を決定的にし、ステージング/SERVERS_DIR を一時領域へ隔離する。
    monkeypatch.setattr(svc, "_free_disk_bytes", lambda: 100 * 1024**3)
    servers_dir = tmp_path / "servers"
    servers_dir.mkdir()
    monkeypatch.setattr(settings, "SERVERS_DIR", str(servers_dir))
    #  ワーカーの DB セッションをテスト用ファクトリへ差し替える。
    monkeypatch.setattr("database.AsyncSessionLocal", session_factory)
    # 許可リストのユーザー上書きを隔離 (実 data ディレクトリに依存させない)
    monkeypatch.setattr(settings, "DATA_DIR", str(tmp_path / "data"))

    async def _get_db():
        async with session_factory() as session:
            yield session

    app = FastAPI()
    app.include_router(import_sessions.router, prefix="/api/v1/import", tags=["import"])
    app.include_router(import_local.router, prefix="/api/v1/import", tags=["import"])
    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[import_sessions._REQUIRE_CREATE] = lambda: owner
    app.dependency_overrides[import_local._REQUIRE_CREATE] = lambda: owner

    try:
        yield {
            "app": app,
            "sf": session_factory,
            "engine": engine,
            "owner": owner,
            "tmp": tmp_path,
            "servers_dir": servers_dir,
        }
    finally:
        asyncio.run(engine.dispose())


def _client(app):
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


def _chunk_headers(index: int, data: bytes) -> dict:
    return {
        "X-Chunk-Index": str(index),
        "X-Chunk-SHA256": hashlib.sha256(data).hexdigest(),
        "X-Chunk-Size": str(len(data)),
    }


async def _wait_status(ctx, session_id: str, timeout: float = 20.0) -> ImportSession:
    """
    EN: Helper polling database until background import worker reaches terminal status.
    JA: バックグラウンドインポートワーカーが終端状態に達するまでDBをポーリングするヘルパー。
    """
    deadline = asyncio.get_event_loop().time() + timeout
    while True:
        async with ctx["sf"]() as db:
            session = await db.get(ImportSession, session_id)
            if session is not None and session.status in ("completed", "failed", "cancelled"):
                return session
        if asyncio.get_event_loop().time() > deadline:
            raise TimeoutError(f"Import worker did not finish within {timeout}s")
        await asyncio.sleep(0.05)


async def _run_archive_import(
    client, ctx, archive_bytes: bytes, file_name: str, target_name: str, eula: bool = True
) -> ImportSession:
    """
    EN: Helper executing complete archive import lifecycle from upload to completion.
    JA: アップロードから完了までのアーカイブインポートライフサイクル全体を実行するヘルパー。
    """
    resp = await client.post(
        "/api/v1/import/sessions",
        json={"import_type": "archive", "file_name": file_name, "total_bytes": len(archive_bytes)},
    )
    assert resp.status_code == 201, resp.text
    sid = resp.json()["id"]
    # §-1 の契約上、作成要求に target_server_name は含まれないため、
    # 名前の指定は PATCH () で行う。
    if target_name:
        resp = await client.patch(f"/api/v1/import/sessions/{sid}", json={"target_server_name": target_name})
        assert resp.status_code == 200, resp.text
    resp = await client.put(
        f"/api/v1/import/sessions/{sid}/chunks", content=archive_bytes, headers=_chunk_headers(0, archive_bytes)
    )
    assert resp.status_code == 200, resp.text
    async with ctx["sf"]() as db:
        session = await db.get(ImportSession, sid)
        config = json.loads(session.config_json)
        config["eula_accepted"] = eula
        session.config_json = json.dumps(config, ensure_ascii=False)
        session.commit_requested = True
        await db.commit()
    task_id = await svc.maybe_dispatch_phase4(sid)
    assert task_id is not None
    return await _wait_status(ctx, sid)


# ──────────────────────────────────────────────
# テスト用アーカイブの生成
# ──────────────────────────────────────────────


def _make_zip(files: dict, extra_entries=None) -> bytes:
    """
    EN: Helper generating test zip archive bytes with custom member names and modes.
    JA: カスタムエントリ名とパーミッションを持つテスト用zipアーカイブを生成するヘルパー。
    """
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, spec in files.items():
            data, mode = spec
            info = zipfile.ZipInfo(name)
            if mode is not None:
                info.external_attr = (stat.S_IFREG | mode) << 16
            zf.writestr(info, data)
        for info, data in extra_entries or []:
            zf.writestr(info, data)
    return buf.getvalue()


def _make_tar(files: dict, fmt: str = "tar", special: str = "", unsafe: bool = False) -> bytes:
    """
    EN: Helper generating test tar archive bytes with custom format, links, or unsafe paths.
    JA: カスタム形式やリンクを含むテスト用tarアーカイブを生成するヘルパー。
    """
    buf = io.BytesIO()
    mode = {"tar": "w:", "tar.gz": "w:gz", "tar.bz2": "w:bz2", "tar.xz": "w:xz"}[fmt]
    with tarfile.open(fileobj=buf, mode=mode) as tf:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
        if unsafe:
            # 危険エントリ (Slip / 絶対パス)
            for bad in ("../evil.txt", "/abs.txt"):
                info = tarfile.TarInfo(bad)
                info.size = 4
                tf.addfile(info, io.BytesIO(b"evil"))
        if special == "symlink":
            info = tarfile.TarInfo("link_out")
            info.type = tarfile.SYMTYPE
            info.linkname = "/etc/passwd"
            tf.addfile(info)
        elif special == "fifo":
            info = tarfile.TarInfo("pipe")
            info.type = tarfile.FIFOTYPE
            tf.addfile(info)
    return buf.getvalue()


def _make_7z(files: dict) -> bytes:
    py7zr = pytest.importorskip("py7zr")
    buf = io.BytesIO()
    with py7zr.SevenZipFile(buf, "w") as zf:
        for name, data in files.items():
            zf.writestr(data, name)
    return buf.getvalue()


_PROPS = b"#Minecraft server properties\nserver-port=26000\nmax-players=20\nmotd=hello\n"
_JAR = b"\x50\x4b\x03\x04dummy-jar"


# ──────────────────────────────────────────────
# 純粋部品のテスト (safety / flatten / os_fixups / props)
# ──────────────────────────────────────────────


def test_classify_member_skip_rules():
    assert (
        safety.classify_member("../evil", is_dir=False, is_link=False, link_target="", is_special=False, size=1)
        == "skip"
    )
    assert (
        safety.classify_member("/abs/file", is_dir=False, is_link=False, link_target="", is_special=False, size=1)
        == "skip"
    )
    assert (
        safety.classify_member("C:/win/file", is_dir=False, is_link=False, link_target="", is_special=False, size=1)
        == "skip"
    )
    assert (
        safety.classify_member("pipe", is_dir=False, is_link=False, link_target="", is_special=True, size=0) == "skip"
    )
    assert (
        safety.classify_member("link", is_dir=False, is_link=True, link_target="/etc/passwd", is_special=False, size=0)
        == "skip"
    )
    assert (
        safety.classify_member("a/link", is_dir=False, is_link=True, link_target="../../out", is_special=False, size=0)
        == "skip"
    )
    assert (
        safety.classify_member("a/link", is_dir=False, is_link=True, link_target="other.txt", is_special=False, size=0)
        == "skip"
    )
    assert (
        safety.classify_member("world/level.dat", is_dir=False, is_link=False, link_target="", is_special=False, size=1)
        == "ok"
    )
    assert safety.classify_member("dir", is_dir=True, is_link=False, link_target="", is_special=False, size=0) == "ok"


def test_sanitize_windows_name():
    assert safety.sanitize_windows_name("a<b>.txt") == ("a_b_.txt", True)
    assert safety.sanitize_windows_name("CON") == ("CON_", True)
    assert safety.sanitize_windows_name("con.txt") == ("con_.txt", True)
    assert safety.sanitize_windows_name("COM1") == ("COM1_", True)
    assert safety.sanitize_windows_name("name. ") == ("name", True)
    assert safety.sanitize_windows_name("normal.txt") == ("normal.txt", False)


def test_server_root_skips_one_enclosing_folder(tmp_path):
    wrapped = tmp_path / "wrapped"
    (wrapped / "srv").mkdir(parents=True)
    (wrapped / "srv" / "server.properties").write_bytes(_PROPS)
    assert flatten.server_root(wrapped) == wrapped / "srv"

    no_server = tmp_path / "no_server"
    (no_server / "srv").mkdir(parents=True)
    (no_server / "srv" / "readme.txt").write_bytes(b"x")
    assert flatten.server_root(no_server) == no_server

    direct = tmp_path / "direct"
    (direct / "world").mkdir(parents=True)
    (direct / "server.properties").write_bytes(_PROPS)
    assert flatten.server_root(direct) == direct


def test_apply_import_properties(tmp_path):
    from services import server_properties

    # 既存キーのみ更新。query.port は存在しないため追加されない (受入基準)。
    directory = tmp_path / "srv"
    directory.mkdir()
    (directory / "server.properties").write_bytes(_PROPS)
    result = server_properties.apply_import_properties(
        str(directory), server_type="vanilla", port=26000, port_secondary=26001
    )
    assert result["created"] is False
    assert "server-port" in result["updated"]
    content = (directory / "server.properties").read_text(encoding="utf-8")
    assert "server-port=26000" in content
    assert "query.port" not in content
    assert "max-players=20" in content  # 未知キー保持
    assert "#Minecraft server properties" in content  # コメント保持

    # 既存 query.port は更新される
    (directory / "server.properties").write_text("server-port=1\nquery.port=2\n", encoding="utf-8")
    result = server_properties.apply_import_properties(
        str(directory), server_type="java", port=26000, port_secondary=26002
    )
    content = (directory / "server.properties").read_text(encoding="utf-8")
    assert "server-port=26000" in content
    assert "query.port=26002" in content
    assert set(result["updated"]) == {"server-port", "query.port"}

    # Bedrock: server-portv6
    (directory / "server.properties").write_text("server-port=1\nserver-portv6=2\n", encoding="utf-8")
    server_properties.apply_import_properties(str(directory), server_type="bedrock", port=19132, port_secondary=19133)
    content = (directory / "server.properties").read_text(encoding="utf-8")
    assert "server-port=19132" in content
    assert "server-portv6=19133" in content

    # ファイル不在時は作成しない (受入基準)
    empty = tmp_path / "empty"
    empty.mkdir()
    result = server_properties.apply_import_properties(str(empty), server_type="vanilla", port=1, port_secondary=None)
    assert result == {"updated": [], "created": False}
    assert not (empty / "server.properties").exists()


def test_os_fixups_unix(tmp_path, monkeypatch):
    monkeypatch.setattr(os_fixups, "is_windows", lambda: False)
    monkeypatch.setattr(os_fixups, "load_executable_allowlist", lambda: {"bedrock_server"})
    root = tmp_path / "srv"
    root.mkdir()
    sh = root / "start.sh"
    sh.write_bytes(b"#!/bin/sh\n")
    bedrock = root / "bedrock_server"
    bedrock.write_bytes(b"bin")
    binary = root / "server.jar"
    binary.write_bytes(b"jar")
    if os.name != "nt":
        os.chmod(sh, 0o644)
        os.chmod(bedrock, 0o644)
        os.chmod(binary, 0o644)
        chmod_calls: list[tuple[str, int]] = []
    else:
        chmod_calls = []
        real_chmod = os.chmod

        def _spy_chmod(path, mode):
            chmod_calls.append((Path(path).name, mode))
            return real_chmod(path, mode)

        monkeypatch.setattr(os_fixups.os, "chmod", _spy_chmod)

    result = os_fixups.apply_os_fixups(root, server_type="vanilla")
    if os.name != "nt":
        assert (sh.stat().st_mode & 0o777) == 0o755
        assert (bedrock.stat().st_mode & 0o777) == 0o755
        # 一般バイナリは一律変更しない (アーカイブ属性維持)
        assert (binary.stat().st_mode & 0o777) == 0o644
    else:
        assert set(chmod_calls) == {("start.sh", 0o755), ("bedrock_server", 0o755)}
    assert set(result["chmod"]) == {"start.sh", "bedrock_server"}
    assert result["renamed"] == []


def test_os_fixups_windows(tmp_path, monkeypatch):
    assert safety.sanitize_windows_name("bad:name.txt") == ("bad_name.txt", True)
    assert safety.sanitize_windows_name("CON") == ("CON_", True)

    monkeypatch.setattr(os_fixups, "is_windows", lambda: True)
    if os.name != "nt":
        root = tmp_path / "srv"
        root.mkdir()
        (root / "bad:name.txt").write_bytes(b"x")
        (root / "CON").write_bytes(b"x")
        result = os_fixups.apply_os_fixups(root, server_type="vanilla")
        assert (root / "bad_name.txt").is_file()
        assert (root / "CON_").is_file()
        assert len(result["renamed"]) == 2
        assert result["chmod"] == []

    # EN: Verify archive extraction + Windows fixup path end-to-end including real Windows NTFS hosts.
    # JA: Windows NTFS 実環境を含む全環境でアーカイブ展開と Windows サニタイズの統合経路を検証する。
    monkeypatch.setattr(archives, "is_windows", lambda: True)
    zip_path = tmp_path / "win_names.zip"
    zip_path.write_bytes(_make_zip({"bad:name.txt": (b"x", None), "CON": (b"x", None)}))
    zip_dest = tmp_path / "srv_zip"
    asyncio.run(archives.extract_archive(zip_path, zip_dest, fmt="zip", limits=archives.default_limits()))
    zip_result = os_fixups.apply_os_fixups(zip_dest, server_type="vanilla")
    assert (zip_dest / "bad_name.txt").read_bytes() == b"x"
    assert (zip_dest / "CON_").read_bytes() == b"x"
    assert zip_result["chmod"] == []


def test_load_executable_allowlist(tmp_path, monkeypatch):
    # 既定 + ユーザー上書きの union
    data_dir = tmp_path / "data"
    (data_dir / "config").mkdir(parents=True)
    (data_dir / "config" / "executable_allowlist.json").write_text(
        json.dumps({"executables": ["custom_bin"]}), encoding="utf-8"
    )
    monkeypatch.setattr(settings, "DATA_DIR", str(data_dir))
    allowlist = os_fixups.load_executable_allowlist()
    assert "bedrock_server" in allowlist
    assert "custom_bin" in allowlist


def test_detect_archive_format(tmp_path):
    z = tmp_path / "a.zip"
    z.write_bytes(_make_zip({"x.txt": (b"1", None)}))
    assert archives.detect_archive_format(z, "a.zip") == "zip"

    t = tmp_path / "a.tar"
    t.write_bytes(_make_tar({"x.txt": b"1"}, "tar"))
    assert archives.detect_archive_format(t, "a.tar") == "tar"

    tg = tmp_path / "a.tar.gz"
    tg.write_bytes(_make_tar({"x.txt": b"1"}, "tar.gz"))
    assert archives.detect_archive_format(tg, "a.tar.gz") == "tar.gz"

    txz = tmp_path / "a.bin"  # 拡張子が不明でもシグネチャで xz を判定
    try:
        txz.write_bytes(_make_tar({"x.txt": b"1"}, "tar.xz"))
    except (tarfile.CompressionError, ImportError):
        txz.write_bytes(b"\xfd7zXZ\x00" + b"\x00" * 50)
    assert archives.detect_archive_format(txz, "a.bin") == "tar.xz"

    seven = tmp_path / "a.7z"
    seven.write_bytes(_make_7z({"x.txt": b"1"}))
    assert archives.detect_archive_format(seven, "a.7z") == "7z"

    unknown = tmp_path / "a.bin"
    unknown.write_bytes(b"\x00\x01\x02\x03plain")
    with pytest.raises(ValueError):
        archives.detect_archive_format(unknown, "a.bin")


# ──────────────────────────────────────────────
# 展開 (全 6 形式 / 危険スキップ / 上限)
# ──────────────────────────────────────────────


@pytest.mark.anyio
@pytest.mark.parametrize("fmt", ["zip", "7z", "tar", "tar.gz", "tar.bz2", "tar.xz"])
async def test_extract_all_formats(tmp_path, fmt):
    if fmt == "tar.xz":
        try:
            import lzma  # noqa: F401
        except ImportError:
            pytest.skip("lzma module not available in this environment")
    files = {"server.properties": b"server-port=25565\n", "world/level.dat": b"data"}
    if fmt == "zip":
        data = _make_zip({k: (v, None) for k, v in files.items()})
    elif fmt == "7z":
        data = _make_7z(files)
    else:
        data = _make_tar(files, fmt)
    archive = tmp_path / f"arc.{fmt}"
    archive.write_bytes(data)
    dest = tmp_path / "out"
    report = await archives.extract_archive(archive, dest, fmt=fmt, limits=archives.default_limits())
    assert report.skipped == []
    assert (dest / "server.properties").is_file()
    assert (dest / "world" / "level.dat").is_file()
    assert report.extracted_bytes > 0


@pytest.mark.anyio
async def test_zip_skip_unsafe_entries(tmp_path):
    data = _make_zip(
        {"ok/file.txt": (b"ok", None)},
        extra_entries=[
            (zipfile.ZipInfo("../evil.txt"), b"evil"),
            (zipfile.ZipInfo("/abs.txt"), b"evil"),
        ],
    )
    archive = tmp_path / "a.zip"
    archive.write_bytes(data)
    dest = tmp_path / "out"
    report = await archives.extract_archive(archive, dest, fmt="zip", limits=archives.default_limits())
    assert (dest / "ok" / "file.txt").is_file()
    assert not (tmp_path / "evil.txt").exists()
    assert not (dest / "abs.txt").exists()
    assert len(report.skipped) == 2
    assert len(report.warnings) == 2


@pytest.mark.anyio
async def test_tar_skip_special_and_symlink(tmp_path):
    archive = tmp_path / "a.tar"
    archive.write_bytes(_make_tar({"ok.txt": b"ok"}, "tar", special="symlink", unsafe=True))
    dest = tmp_path / "out"
    report = await archives.extract_archive(archive, dest, fmt="tar", limits=archives.default_limits())
    assert (dest / "ok.txt").is_file()
    assert not (dest / "link_out").exists()
    # Slip 2 件 + 外部 symlink 1 件
    assert len(report.skipped) == 3

    archive2 = tmp_path / "b.tar"
    archive2.write_bytes(_make_tar({"ok.txt": b"ok"}, "tar", special="fifo", unsafe=True))
    dest2 = tmp_path / "out2"
    report = await archives.extract_archive(archive2, dest2, fmt="tar", limits=archives.default_limits())
    assert not (dest2 / "pipe").exists()
    assert len(report.skipped) == 3


@pytest.mark.anyio
async def test_extract_limits_enforced(tmp_path):
    big = b"A" * 1024
    archive = tmp_path / "a.zip"
    archive.write_bytes(_make_zip({"big.bin": (big, None)}))
    dest = tmp_path / "out"
    limits = archives.ExtractLimits(max_extract_bytes=512, max_ratio=100.0, chunk_size=1024)
    with pytest.raises(archives.ExtractTooLarge):
        await archives.extract_archive(archive, dest, fmt="zip", limits=limits)

    # 圧縮率: 実際に deflate 圧縮された高圧縮データで ratio 超過
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zi = zipfile.ZipInfo("z.bin")
        zi.compress_type = zipfile.ZIP_DEFLATED
        zf.writestr(zi, b"\x00" * 100_000)
    compressed_payload = buf.getvalue()
    archive2 = tmp_path / "b.zip"
    archive2.write_bytes(compressed_payload)
    limits2 = archives.ExtractLimits(max_extract_bytes=10**9, max_ratio=2.0, chunk_size=1024)
    with pytest.raises(archives.ExtractTooLarge):
        await archives.extract_archive(archive2, tmp_path / "out2", fmt="zip", limits=limits2)


# ──────────────────────────────────────────────
# Minecraft 判定
# ──────────────────────────────────────────────


def test_detect_server(tmp_path):
    root = tmp_path / "srv"
    root.mkdir()
    (root / "paper-1.20.4.jar").write_bytes(b"jar")
    result = minecraft_detect.detect_server(root)
    assert result.server_type == "paper"
    assert result.mc_version == "1.20.4"
    assert result.jar_file == "paper-1.20.4.jar"
    assert result.ambiguous is False

    # bedrock
    root2 = tmp_path / "bds"
    root2.mkdir()
    (root2 / "bedrock_server").write_bytes(b"bin")
    result = minecraft_detect.detect_server(root2)
    assert result.server_type == "bedrock"
    assert result.jar_file == ""

    # 複数 JAR → 曖昧
    root3 = tmp_path / "multi"
    root3.mkdir()
    (root3 / "a.jar").write_bytes(b"1")
    (root3 / "b.jar").write_bytes(b"2")
    result = minecraft_detect.detect_server(root3)
    assert result.ambiguous is True
    assert result.candidates == ["a.jar", "b.jar"]

    # purpur.yml + server.jar -> purpur
    root_purpur = tmp_path / "purpur_srv"
    root_purpur.mkdir()
    (root_purpur / "purpur.yml").write_text("settings: {}\n", encoding="utf-8")
    (root_purpur / "server.jar").write_bytes(b"fake")
    res_purpur = minecraft_detect.detect_server(root_purpur)
    assert res_purpur.server_type == "purpur"
    assert res_purpur.jar_file == "server.jar"

    # velocity.toml + server.jar -> velocity
    root_velocity = tmp_path / "velocity_srv"
    root_velocity.mkdir()
    (root_velocity / "velocity.toml").write_text("bind = '0.0.0.0:25577'\n", encoding="utf-8")
    (root_velocity / "server.jar").write_bytes(b"fake")
    res_velocity = minecraft_detect.detect_server(root_velocity)
    assert res_velocity.server_type == "velocity"

    # config.yml (listeners) + server.jar -> bungeecord
    root_bungee = tmp_path / "bungee_srv"
    root_bungee.mkdir()
    (root_bungee / "config.yml").write_text("listeners:\n  - query_port: 25577\nip_forward: true\n", encoding="utf-8")
    (root_bungee / "server.jar").write_bytes(b"fake")
    res_bungee = minecraft_detect.detect_server(root_bungee)
    assert res_bungee.server_type == "bungeecord"

    # youer-config/ + server.jar -> youer
    root_youer = tmp_path / "youer_srv"
    root_youer.mkdir()
    (root_youer / "youer-config").mkdir()
    (root_youer / "server.jar").write_bytes(b"fake")
    res_youer = minecraft_detect.detect_server(root_youer)
    assert res_youer.server_type == "youer"

    # folia.yml + server.jar -> folia
    root_folia = tmp_path / "folia_srv"
    root_folia.mkdir()
    (root_folia / "folia.yml").write_text("threaded-regions: {}\n", encoding="utf-8")
    (root_folia / "server.jar").write_bytes(b"fake")
    res_folia = minecraft_detect.detect_server(root_folia)
    assert res_folia.server_type == "folia"

    # JAR 内部エントリ検査 (folia + version.json)
    import io
    import zipfile

    root_jar_entry = tmp_path / "jar_entry_srv"
    root_jar_entry.mkdir()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("io/papermc/paper/threadedregions/Region.class", b"fakeclass")
        zf.writestr("version.json", '{"id": "1.20.2", "name": "1.20.2"}')
    (root_jar_entry / "server.jar").write_bytes(buf.getvalue())
    res_entry = minecraft_detect.detect_server(root_jar_entry)
    assert res_entry.server_type == "folia"
    assert res_entry.mc_version == "1.20.2"


# ──────────────────────────────────────────────
#  E2E (アーカイブ登録 / EULA / 監査)
# ──────────────────────────────────────────────


@pytest.mark.anyio
async def test_phase4_archive_end_to_end(app_ctx):
    payload = _make_zip(
        {
            "srv/server.properties": (_PROPS, None),
            "srv/paper-1.20.4.jar": (_JAR, None),
        }
    )
    async with _client(app_ctx["app"]) as client:
        session = await _run_archive_import(client, app_ctx, payload, "srv.zip", "e2e-server")
    assert session.status == "completed", session.error_code
    assert session.server_id

    dest = app_ctx["servers_dir"] / "e2e-server"
    # 平坦化が適用され、一段除去されている
    assert (dest / "server.properties").is_file()
    assert not (dest / "srv").exists()
    # 既存キーのみ更新 (query.port は追加されない)
    # 完了時にポート予約は解放されるため、確定ポートは登録済みサーバーから取得する。
    async with app_ctx["sf"]() as db:
        _server = await db.get(MinecraftServer, session.server_id)
        expected_port = _server.port
    content = (dest / "server.properties").read_text(encoding="utf-8")
    assert f"server-port={expected_port}" in content
    assert "query.port" not in content
    # EULA 同意済み → eula.txt 生成
    assert "eula=true" in (dest / "eula.txt").read_text(encoding="utf-8").lower()
    # EN: The working folder is removed right after the import is reported as completed.
    # JA: 作業フォルダは、取り込みの完了が記録された直後に削除される。
    staging = svc.staging_dir_for(session.id)
    for _ in range(200):
        if not staging.exists():
            break
        await asyncio.sleep(0.05)
    assert not staging.exists()

    async with app_ctx["sf"]() as db:
        server = await db.get(MinecraftServer, session.server_id)
        assert server is not None
        assert server.name == "e2e-server"
        assert server.server_type == "paper"
        assert server.mc_version == "1.20.4"
        assert server.eula_accepted is True
        assert server.directory == str(dest.resolve())
        from sqlalchemy import select as _select

        rows = (await db.execute(_select(AuditLog))).scalars().all()
        actions = [r.action for r in rows]
    assert "import.eula_change" in actions
    assert "import.complete" in actions


@pytest.mark.anyio
async def test_phase4_eula_not_accepted(app_ctx):
    payload = _make_zip({"server.properties": (_PROPS, None), "server.jar": (_JAR, None)})
    async with _client(app_ctx["app"]) as client:
        session = await _run_archive_import(client, app_ctx, payload, "srv.zip", "noeula-server", eula=False)
    assert session.status == "completed"
    dest = app_ctx["servers_dir"] / "noeula-server"
    # 未同意: eula.txt は生成されず、登録はされるが起動不可 (eula_accepted=False)
    assert not (dest / "eula.txt").exists()
    async with app_ctx["sf"]() as db:
        server = await db.get(MinecraftServer, session.server_id)
        assert server.eula_accepted is False
        from sqlalchemy import select as _select

        rows = (await db.execute(_select(AuditLog))).scalars().all()
        actions = [r.action for r in rows]
    assert "import.eula_change" not in actions


@pytest.mark.anyio
async def test_phase4_unsafe_zip_skips_and_warns(app_ctx):
    payload = _make_zip(
        {"server.properties": (_PROPS, None), "server.jar": (_JAR, None)},
        extra_entries=[(zipfile.ZipInfo("../evil.txt"), b"evil")],
    )
    async with _client(app_ctx["app"]) as client:
        session = await _run_archive_import(client, app_ctx, payload, "srv.zip", "unsafe-server")
    # 全体中断せず登録完走 (受入基準)
    assert session.status == "completed"
    config = json.loads(session.config_json)
    assert config["skipped_entries_count"] == 1
    assert any(w["path"] == "../evil.txt" for w in config["warnings"])
    dest = app_ctx["servers_dir"] / "unsafe-server"
    assert (dest / "server.jar").is_file()


@pytest.mark.anyio
async def test_phase4_unsupported_archive_fails(app_ctx):
    payload = b"\x00\x01not-an-archive\x02\x03"
    async with _client(app_ctx["app"]) as client:
        session = await _run_archive_import(client, app_ctx, payload, "srv.bin", "bad-server")
    assert session.status == "failed"
    assert session.error_code == "IMPORT_ARCHIVE_UNSUPPORTED"


# ──────────────────────────────────────────────
# POST /api/v1/import/local (directory / orphan)
# ──────────────────────────────────────────────


async def _as_admin(app_ctx):
    """
    EN: Seed and return an admin actor override for directory import tests while restoring the default override cleanly.
    JA: ディレクトリ取込テスト向けに管理者ユーザーを DB へ追加し、呼び出し元の依存差し替えへ備える。
    """
    admin = _make_user("admin-local-dir", role="admin")
    async with app_ctx["sf"]() as db:
        db.add(admin)
        await db.commit()
    return admin


@pytest.mark.anyio
async def test_local_directory_rejected_for_non_admin(app_ctx):
    source = app_ctx["tmp"] / "non-admin-dir"
    source.mkdir()
    async with _client(app_ctx["app"]) as client:
        resp = await client.post(
            "/api/v1/import/local",
            json={"import_type": "directory", "path": str(source)},
        )
    assert resp.status_code == 403
    assert resp.json()["detail"]["code"] == "IMPORT_FORBIDDEN"


@pytest.mark.anyio
async def test_local_directory_register(app_ctx):
    source = app_ctx["tmp"] / "existing-srv"
    source.mkdir()
    (source / "server.properties").write_bytes(_PROPS)
    (source / "server.jar").write_bytes(_JAR)

    admin = await _as_admin(app_ctx)
    prev = app_ctx["app"].dependency_overrides[import_local._REQUIRE_CREATE]
    app_ctx["app"].dependency_overrides[import_local._REQUIRE_CREATE] = lambda: admin
    try:
        async with _client(app_ctx["app"]) as client:
            resp = await client.post(
                "/api/v1/import/local",
                json={
                    "import_type": "directory",
                    "path": str(source),
                    "eula_accepted": True,
                },
            )
            assert resp.status_code == 201, resp.text
            body = resp.json()
            assert body["task_id"]
            session = await _wait_status(app_ctx, body["id"])
    finally:
        app_ctx["app"].dependency_overrides[import_local._REQUIRE_CREATE] = prev

    assert session.status == "completed", session.error_code
    assert session.import_type == "directory"
    async with app_ctx["sf"]() as db:
        server = await db.get(MinecraftServer, session.server_id)
        # directory は移動せず既存ディレクトリのまま登録する
        assert server.directory == str(source.resolve())
        assert server.eula_accepted is True
    assert "eula=true" in (source / "eula.txt").read_text(encoding="utf-8").lower()


@pytest.mark.anyio
async def test_local_orphan_register(app_ctx):
    orphan = app_ctx["servers_dir"] / "orphan-srv"
    orphan.mkdir()
    (orphan / "server.properties").write_bytes(_PROPS)
    (orphan / "server.jar").write_bytes(_JAR)

    async with _client(app_ctx["app"]) as client:
        resp = await client.post(
            "/api/v1/import/local",
            json={
                "import_type": "orphan",
                "path": str(orphan),
                "target_server_name": "orphan-renamed",
            },
        )
        assert resp.status_code == 201, resp.text
        session = await _wait_status(app_ctx, resp.json()["id"])
    assert session.status == "completed", session.error_code
    assert session.import_type == "orphan"
    async with app_ctx["sf"]() as db:
        server = await db.get(MinecraftServer, session.server_id)
        assert server.name == "orphan-renamed"


@pytest.mark.anyio
async def test_local_orphan_out_of_root_rejected(app_ctx):
    outside = app_ctx["tmp"] / "not-under-servers"
    outside.mkdir()
    async with _client(app_ctx["app"]) as client:
        resp = await client.post(
            "/api/v1/import/local",
            json={
                "import_type": "orphan",
                "path": str(outside),
            },
        )
    assert resp.status_code == 403


@pytest.mark.anyio
async def test_local_running_directory_rejected(app_ctx):
    running = app_ctx["tmp"] / "running-srv"
    running.mkdir()
    (running / "server.jar").write_bytes(_JAR)
    async with app_ctx["sf"]() as db:
        db.add(MinecraftServer(name="running-srv", directory=str(running.resolve()), status="running", port=25565))
        await db.commit()

    admin = await _as_admin(app_ctx)
    prev = app_ctx["app"].dependency_overrides[import_local._REQUIRE_CREATE]
    app_ctx["app"].dependency_overrides[import_local._REQUIRE_CREATE] = lambda: admin
    try:
        async with _client(app_ctx["app"]) as client:
            resp = await client.post(
                "/api/v1/import/local",
                json={
                    "import_type": "directory",
                    "path": str(running),
                },
            )
            assert resp.status_code == 409, resp.text
            assert resp.json()["detail"]["code"] == "IMPORT_DIR_RUNNING"
    finally:
        app_ctx["app"].dependency_overrides[import_local._REQUIRE_CREATE] = prev


@pytest.mark.anyio
async def test_local_name_in_use_rejected(app_ctx):
    source = app_ctx["tmp"] / "dup-srv"
    source.mkdir()
    async with app_ctx["sf"]() as db:
        db.add(
            MinecraftServer(
                name="dup-name", directory=str((app_ctx["tmp"] / "other").resolve()), status="stopped", port=25566
            )
        )
        await db.commit()
    admin = await _as_admin(app_ctx)
    prev = app_ctx["app"].dependency_overrides[import_local._REQUIRE_CREATE]
    app_ctx["app"].dependency_overrides[import_local._REQUIRE_CREATE] = lambda: admin
    try:
        async with _client(app_ctx["app"]) as client:
            resp = await client.post(
                "/api/v1/import/local",
                json={
                    "import_type": "directory",
                    "path": str(source),
                    "target_server_name": "dup-name",
                },
            )
            assert resp.status_code == 409
            assert resp.json()["detail"]["code"] == "IMPORT_NAME_IN_USE"
    finally:
        app_ctx["app"].dependency_overrides[import_local._REQUIRE_CREATE] = prev


@pytest.mark.anyio
async def test_empty_version_and_java_return_to_detection(app_ctx):
    """
    EN: An empty value withdraws an earlier choice, so the version in the files and its Java are used.
    JA: 空の値は以前の選択の取り消しを表し、ファイルから判定したバージョンと、それに合う Java を使う。
    """
    payload = _make_zip({"server.properties": (_PROPS, None), "paper-1.20.1.jar": (_JAR, None)})
    async with _client(app_ctx["app"]) as client:
        created = await client.post(
            "/api/v1/import/sessions",
            json={"import_type": "archive", "file_name": "srv.zip", "total_bytes": len(payload)},
        )
        url = f"/api/v1/import/sessions/{created.json()['id']}"
        await client.patch(url, json={"mc_version": "26.4.1", "java_version": "25"})
        await client.patch(url, json={"mc_version": "", "java_version": ""})
        headers = {"X-Chunk-Index": "0", "X-Chunk-Size": str(len(payload)), "X-Chunk-SHA256": ""}
        await client.put(f"{url}/chunks", content=payload, headers=headers)
        await client.post(f"{url}/commit", json={"eula_accepted": True})
        for _ in range(100):
            state = (await client.get(url)).json()
            if state["status"] in ("completed", "failed"):
                break
            await asyncio.sleep(0.05)
    async with app_ctx["sf"]() as db:
        server = await db.get(MinecraftServer, state["server_id"])
    assert (server.server_type, server.mc_version, server.java_version) == ("paper", "1.20.1", "17")
