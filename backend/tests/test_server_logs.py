# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Unit and API endpoint tests for server log archive discovery, .log.gz decompression, encoding detection, stack trace classification, and path traversal defense.
JA: サーバー過去ログ探索、.log.gz 展開、文字コード自動判別、スタックトレースレベル継承、およびパストラバーサル防御の単体・APIテスト。
"""

from __future__ import annotations

import gzip
import os
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException
from models import MinecraftServer, User
from routers.console import (
    download_server_log_file as console_download_log,
)
from routers.console import (
    get_server_log_content as console_get_log_content,
)
from routers.console import (
    get_server_log_files as console_get_log_files,
)
from routers.servers import (
    download_server_log_file as servers_download_log,
)
from routers.servers import (
    get_server_log_content as servers_get_log_content,
)
from routers.servers import (
    get_server_log_files as servers_get_log_files,
)
from services.server_logs_service import (
    MEMORY_CONSOLE_DISPLAY_NAME,
    MEMORY_CONSOLE_LOG_ID,
    decode_log_bytes,
    list_server_logs,
    prepare_server_log_download,
    read_server_log,
)


def _make_server(tmp_dir: Path, server_type: str = "paper", server_id: str = "srv-log-test-1") -> MinecraftServer:
    """
    EN: Construct an in-memory MinecraftServer instance pointing to tmp_dir for testing.
    JA: テスト用の一時ディレクトリを指すオンメモリ MinecraftServer インスタンスを生成する。
    """
    return MinecraftServer(
        id=server_id,
        name="test-server",
        display_name="Test Server",
        server_type=server_type,
        mc_version="1.21.4",
        port=25565,
        max_memory="2G",
        min_memory="1G",
        jvm_args="",
        jar_file="server.jar",
        launch_file="server.jar",
        motd="Test",
        auto_restart=False,
        directory=str(tmp_dir),
        status="stopped",
        eula_accepted=True,
        rcon_enabled=False,
    )


def _mock_db_with_server(server: MinecraftServer | None) -> AsyncMock:
    """
    EN: Build an AsyncMock database session returning the specified server on scalar_one_or_none().
    JA: scalar_one_or_none() で指定サーバーを返す AsyncMock DBセッションを構築する。
    """
    db = AsyncMock()
    exec_result = MagicMock()
    exec_result.scalar_one_or_none.return_value = server
    db.execute = AsyncMock(return_value=exec_result)
    return db


def test_list_server_logs_categorization_and_priority(tmp_path: Path):
    """
    EN: Verify list_server_logs discovers active logs, .log.gz archives, proxy logs, root logs, and crash reports while excluding .lck files.
    JA: list_server_logs が最新稼働ログ、.log.gz アーカイブ、プロキシログ、ルート直下ログ、クラッシュレポートを正しく分類し、.lck ファイルを除外することを検証する。
    """
    logs_dir = tmp_path / "logs"
    logs_dir.mkdir()
    crash_dir = tmp_path / "crash-reports"
    crash_dir.mkdir()

    # EN: Create active logs in logs/ directory.
    # JA: logs/ 配下に最新稼働ログを作成する。
    latest_log = logs_dir / "latest.log"
    latest_log.write_text("[12:00:00] [Server thread/INFO]: Starting minecraft server\n", encoding="utf-8")
    debug_log = logs_dir / "debug.log"
    debug_log.write_text("[12:00:01] [main/DEBUG]: Detailed Forge trace\n", encoding="utf-8")

    # EN: Create rotated archive logs (.log.gz and .log) with controlled modification times.
    # JA: 更新日時を制御した過去ログアーカイブ（.log.gz および .log）を作成する。
    old_archive = logs_dir / "2026-03-01-1.log.gz"
    with gzip.open(old_archive, "wt", encoding="utf-8") as gz:
        gz.write("[10:00:00] [Server thread/INFO]: Old archive line\n")
    os.utime(old_archive, (1700000100, 1700000100))

    new_archive = logs_dir / "2026-03-02-1.log.gz"
    with gzip.open(new_archive, "wt", encoding="utf-8") as gz:
        gz.write("[11:00:00] [Server thread/INFO]: Newer archive line\n")
    os.utime(new_archive, (1700000500, 1700000500))

    # EN: Create BungeeCord / Geyser / Bedrock root logs and a .lck lock file that must be ignored.
    # JA: BungeeCord / Geyser / Bedrock 用のルート直下ログと、除外されるべき .lck ロックファイルを作成する。
    (tmp_path / "proxy.log.0").write_text("12:00:00 [INFO] Enabled BungeeCord\n", encoding="utf-8")
    (tmp_path / "proxy.log.0.lck").write_text("", encoding="utf-8")
    (tmp_path / "proxy.log.1").write_text("11:00:00 [INFO] Old BungeeCord log\n", encoding="utf-8")
    os.utime(tmp_path / "proxy.log.1", (1700000300, 1700000300))
    (tmp_path / "geyser.log").write_text("[12:00:00 INFO] Started Geyser\n", encoding="utf-8")
    (tmp_path / "Dedicated_Server.txt").write_text("Bedrock Dedicated Server log\n", encoding="utf-8")
    (tmp_path / "server.properties").write_text("server-port=25565\n", encoding="utf-8")

    # EN: Create crash report files with controlled mtime.
    # JA: 更新日時を制御したクラッシュレポートを作成する。
    crash_old = crash_dir / "crash-2026-03-01_12.00.00-server.txt"
    crash_old.write_text("---- Minecraft Crash Report ----\nOld crash\n", encoding="utf-8")
    os.utime(crash_old, (1700000200, 1700000200))

    crash_new = crash_dir / "crash-2026-03-02_12.00.00-server.txt"
    crash_new.write_text("---- Minecraft Crash Report ----\nNew crash\n", encoding="utf-8")
    os.utime(crash_new, (1700000600, 1700000600))

    server = _make_server(tmp_path, server_type="paper")
    with patch("services.server_logs_service.MinecraftManager.get", return_value=None):
        listing = list_server_logs(server)

    assert listing["default_log_id"] == "logs/latest.log"
    active_ids = [item["id"] for item in listing["categories"]["active"]]
    # EN: logs/latest.log must be placed first, followed by logs/debug.log, proxy.log.0, and root logs.
    # JA: logs/latest.log が先頭に配置され、logs/debug.log、proxy.log.0、ルート直下ログが続くこと。
    assert active_ids[0] == "logs/latest.log"
    assert active_ids[1] == "logs/debug.log"
    assert "proxy.log.0" in active_ids
    assert "geyser.log" in active_ids
    assert "Dedicated_Server.txt" in active_ids
    assert "proxy.log.0.lck" not in active_ids
    assert "server.properties" not in active_ids

    # EN: Archives must be sorted newest first (2026-03-02 -> proxy.log.1 -> 2026-03-01).
    # JA: アーカイブは新しい順（mtime降順）にソートされていること。
    archive_ids = [item["id"] for item in listing["categories"]["archive"]]
    assert archive_ids == [
        "logs/2026-03-02-1.log.gz",
        "proxy.log.1",
        "logs/2026-03-01-1.log.gz",
    ]
    assert listing["categories"]["archive"][0]["is_compressed"] is True
    assert listing["categories"]["archive"][1]["is_compressed"] is False

    # EN: Crash reports must be sorted newest first.
    # JA: クラッシュレポートも新しい順（mtime降順）にソートされていること。
    crash_ids = [item["id"] for item in listing["categories"]["crash_report"]]
    assert crash_ids == [
        "crash-reports/crash-2026-03-02_12.00.00-server.txt",
        "crash-reports/crash-2026-03-01_12.00.00-server.txt",
    ]


def test_memory_console_fallback_when_latest_log_missing(tmp_path: Path):
    """
    EN: Verify virtual __memory_console__ source is included and readable for server types without logs/latest.log (e.g., Bedrock, BedrockConnect).
    JA: logs/latest.log が存在しないサーバー種別（Bedrock、BedrockConnect等）で __memory_console__ が選択・閲覧可能になることを検証する。
    """
    server = _make_server(tmp_path, server_type="bedrock", server_id="srv-bedrock-1")
    fake_proc = SimpleNamespace(
        log_buffer=[
            "[2026-03-10 12:00:00:000 INFO] Starting Server",
            "[2026-03-10 12:00:01:000 WARN] Port 19132 is busy, retrying",
            "[2026-03-10 12:00:02:000 ERROR] Failed to bind socket",
        ],
        started_at=datetime(2026, 3, 10, 12, 0, 0, tzinfo=timezone.utc),
    )

    with patch("services.server_logs_service.MinecraftManager.get", return_value=fake_proc):
        listing = list_server_logs(server)
        assert listing["default_log_id"] == MEMORY_CONSOLE_LOG_ID
        assert len(listing["categories"]["active"]) == 1
        assert listing["categories"]["active"][0]["id"] == MEMORY_CONSOLE_LOG_ID
        assert listing["categories"]["active"][0]["name"] == MEMORY_CONSOLE_DISPLAY_NAME

        content_res = read_server_log(server, MEMORY_CONSOLE_LOG_ID)
        assert content_res["log_id"] == MEMORY_CONSOLE_LOG_ID
        assert content_res["total_lines"] == 3
        assert content_res["returned_lines"] == 3
        assert content_res["level_counts"] == {
            "INFO": 1,
            "WARN": 1,
            "ERROR": 1,
            "DEBUG": 0,
            "OTHER": 0,
        }
        assert content_res["lines"][0]["level"] == "INFO"
        assert content_res["lines"][1]["level"] == "WARN"
        assert content_res["lines"][2]["level"] == "ERROR"


def test_read_gzip_archive_and_stack_trace_level_inheritance(tmp_path: Path):
    """
    EN: Verify .log.gz decompression and stack trace continuation level inheritance (ERROR/WARN propagating to at/Caused by/... N more).
    JA: .log.gz の安全な展開およびスタックトレース継続行（at / Caused by / ... N more）への ERROR / WARN レベル引き継ぎを検証する。
    """
    logs_dir = tmp_path / "logs"
    logs_dir.mkdir()
    gz_path = logs_dir / "2026-03-05-1.log.gz"

    sample_lines = [
        '[14:00:00] [Server thread/INFO]: Done (3.123s)! For help, type "help"',
        "[14:01:00] [Server thread/WARN]: Can't keep up! Is the server overloaded?",
        "java.lang.IllegalStateException: Tick loop delayed",
        "\tat net.minecraft.server.MinecraftServer.runServer(MinecraftServer.java:678)",
        "\t... 4 more",
        "[14:02:00] [Server thread/ERROR]: Encountered an unexpected exception",
        "net.minecraft.ReportedException: Exception ticking world",
        "\tat net.minecraft.server.MinecraftServer.tickChildren(MinecraftServer.java:890) ~[server-1.21.4.jar:?]",
        "Caused by: java.lang.NullPointerException: Cannot invoke method on null",
        "\tat net.minecraft.world.level.ServerLevel.tick(ServerLevel.java:321) ~[server-1.21.4.jar:?]",
        "\t... 12 more",
        "[14:02:05] [Server thread/DEBUG]: Recovery check started",
        "Plain unformatted banner line",
    ]
    with gzip.open(gz_path, "wt", encoding="utf-8") as gz:
        gz.write("\n".join(sample_lines) + "\n")

    server = _make_server(tmp_path, server_type="fabric")
    res = read_server_log(server, "logs/2026-03-05-1.log.gz")

    assert res["is_compressed"] is True
    assert res["encoding"] == "utf-8"
    assert res["truncated"] is False
    assert res["total_lines"] == len(sample_lines)

    levels = [entry["level"] for entry in res["lines"]]
    assert levels == [
        "INFO",  # Done
        "WARN",  # Can't keep up
        "WARN",  # java.lang.IllegalStateException (inherits WARN)
        "WARN",  # at net.minecraft... (inherits WARN)
        "WARN",  # ... 4 more (inherits WARN)
        "ERROR",  # Encountered an unexpected exception
        "ERROR",  # net.minecraft.ReportedException (inherits ERROR)
        "ERROR",  # at net.minecraft... (inherits ERROR)
        "ERROR",  # Caused by: java.lang.NullPointerException (inherits ERROR)
        "ERROR",  # at net.minecraft... (inherits ERROR)
        "ERROR",  # ... 12 more (inherits ERROR)
        "DEBUG",  # Recovery check started
        "OTHER",  # Plain unformatted banner line
    ]
    assert res["level_counts"] == {
        "INFO": 1,
        "WARN": 4,
        "ERROR": 6,
        "DEBUG": 1,
        "OTHER": 1,
    }


def test_read_server_log_tail_and_byte_truncation(tmp_path: Path):
    """
    EN: Verify tail_lines truncation and uncompressed byte limit protection (Gzip Bomb defense) set truncated=True.
    JA: tail_lines による行数制限および展開バイト上限（Gzip Bomb 防御）超過時に truncated=True が設定されることを検証する。
    """
    logs_dir = tmp_path / "logs"
    logs_dir.mkdir()
    latest_path = logs_dir / "latest.log"
    latest_path.write_text(
        "\n".join(f"[12:00:{i:02d}] [Server thread/INFO]: Line {i}" for i in range(1, 21)) + "\n",
        encoding="utf-8",
    )

    server = _make_server(tmp_path, server_type="vanilla")
    res_tail = read_server_log(server, "logs/latest.log", tail_lines=5)
    assert res_tail["truncated"] is True
    assert res_tail["total_lines"] == 20
    assert res_tail["returned_lines"] == 5
    assert res_tail["lines"][0]["line_number"] == 16
    assert res_tail["lines"][-1]["line_number"] == 20

    # EN: Verify byte cap truncation on a compressed archive when MAX_UNCOMPRESSED_READ_BYTES is exceeded.
    # JA: 圧縮アーカイブ展開時に MAX_UNCOMPRESSED_READ_BYTES を超過した場合に安全に打ち切られることを検証する。
    gz_large = logs_dir / "large.log.gz"
    with gzip.open(gz_large, "wt", encoding="utf-8") as gz:
        for i in range(500):
            gz.write(f"[12:00:00] [Server thread/INFO]: Repeated payload line {i:04d} " + ("X" * 80) + "\n")

    with patch("services.server_logs_service.MAX_UNCOMPRESSED_READ_BYTES", 2048):
        res_capped = read_server_log(server, "logs/large.log.gz", tail_lines=5000)
        assert res_capped["truncated"] is True
        assert res_capped["returned_lines"] < 500


def test_cp932_shift_jis_japanese_encoding_fallback(tmp_path: Path):
    """
    EN: Verify CP932 (Shift_JIS) encoded Japanese server logs are automatically detected and decoded without error.
    JA: Windows環境等で出力された CP932（Shift_JIS）の日本語ログがエラーなく自動判別・デコードされることを検証する。
    """
    logs_dir = tmp_path / "logs"
    logs_dir.mkdir()
    latest_path = logs_dir / "latest.log"

    jp_lines = [
        "[15:00:00] [Server thread/INFO]: サーバーを起動しています（日本語Shift_JISテスト）",
        "[15:00:01] [Server thread/WARN]: プラグインの設定ファイルが見つかりません: 予備設定を使用します",
    ]
    cp932_bytes = ("\r\n".join(jp_lines) + "\r\n").encode("cp932")
    latest_path.write_bytes(cp932_bytes)

    decoded_str, enc = decode_log_bytes(cp932_bytes)
    assert enc == "cp932"
    assert "サーバーを起動しています" in decoded_str

    server = _make_server(tmp_path, server_type="paper")
    res = read_server_log(server, "logs/latest.log")
    assert res["encoding"] == "cp932"
    assert res["returned_lines"] == 2
    assert "サーバーを起動しています" in res["lines"][0]["raw"]
    assert res["lines"][0]["level"] == "INFO"
    assert res["lines"][1]["level"] == "WARN"


def test_path_traversal_and_symlink_escape_rejected(tmp_path: Path):
    """
    EN: Verify path traversal sequences, disallowed filenames, and symlinks pointing outside the server directory are rejected.
    JA: パストラバーサル文字列、許可外ファイル名、およびサーバーディレクトリ外を指すシンボリックリンクが確実に拒否されることを検証する。
    """
    server_dir = tmp_path / "server_root"
    server_dir.mkdir()
    (server_dir / "logs").mkdir()
    (server_dir / "crash-reports").mkdir()
    (server_dir / "server.properties").write_text("rcon.password=secret\n", encoding="utf-8")

    outside_secret = tmp_path / "outside_secret.log"
    outside_secret.write_text("TOP SECRET OUTSIDE FILE\n", encoding="utf-8")

    # EN: Create a symlink inside logs/ pointing to a file outside the server root.
    # JA: logs/ 内にサーバールート外のファイルを指すシンボリックリンクを作成する。
    escape_link = server_dir / "logs" / "escape.log"
    try:
        escape_link.symlink_to(outside_secret)
        symlink_created = True
    except OSError:
        symlink_created = False

    server = _make_server(server_dir, server_type="paper")

    # EN: Symlink pointing outside base_dir must not appear in list_server_logs.
    # JA: 領域外を指すシンボリックリンクは list_server_logs の結果に含まれないこと。
    with patch("services.server_logs_service.MinecraftManager.get", return_value=None):
        listing = list_server_logs(server)
    listed_ids = {item["id"] for item in listing["files"]}
    assert "logs/escape.log" not in listed_ids

    malicious_ids = [
        "../../etc/passwd",
        "/etc/passwd",
        "logs/../../outside_secret.log",
        "..\\..\\Windows\\win.ini",
        "logs/latest.log\x00.txt",
        "server.properties",
        "eula.txt",
        "proxy.log.0.lck",
        "logs/latest.log.lck",
    ]
    if symlink_created:
        malicious_ids.append("logs/escape.log")

    for bad_id in malicious_ids:
        with pytest.raises(HTTPException) as exc_info:
            read_server_log(server, bad_id)
        assert exc_info.value.status_code == 400

        with pytest.raises(HTTPException) as dl_exc_info:
            prepare_server_log_download(server, bad_id)
        assert dl_exc_info.value.status_code == 400


@pytest.mark.anyio
async def test_router_endpoints_files_content_and_download(tmp_path: Path):
    """
    EN: Verify the FastAPI router handlers (/servers/{id}/logs/* and /console/{id}/logs/*) return expected payloads and streaming downloads.
    JA: FastAPI ルーターハンドラ（/servers/{id}/logs/* および /console/{id}/logs/*）が期待通りのレスポンスおよびダウンロードストリームを返すことを検証する。
    """
    logs_dir = tmp_path / "logs"
    logs_dir.mkdir()
    (logs_dir / "latest.log").write_text("[12:00:00] [Server thread/INFO]: Hello Router\n", encoding="utf-8")

    gz_file = logs_dir / "2026-03-08-1.log.gz"
    with gzip.open(gz_file, "wt", encoding="utf-8") as gz:
        gz.write("[11:00:00] [Server thread/WARN]: Compressed Router Warning\n")

    server = _make_server(tmp_path, server_type="paper", server_id="srv-router-1")
    db = _mock_db_with_server(server)
    admin_user = User(id=1, username="admin", role="admin", is_active=True)

    with patch("services.server_logs_service.MinecraftManager.get", return_value=None):
        files_res = await servers_get_log_files(server_id=server.id, db=db, current_user=admin_user)
        console_files_res = await console_get_log_files(server_id=server.id, db=db, current_user=admin_user)
        assert files_res["default_log_id"] == "logs/latest.log"
        assert console_files_res["default_log_id"] == "logs/latest.log"

        content_res = await servers_get_log_content(
            server_id=server.id,
            log_id="logs/2026-03-08-1.log.gz",
            tail_lines=100,
            db=db,
            current_user=admin_user,
        )
        console_content_res = await console_get_log_content(
            server_id=server.id,
            log_id="logs/2026-03-08-1.log.gz",
            tail_lines=100,
            db=db,
            current_user=admin_user,
        )
        assert content_res["returned_lines"] == 1
        assert content_res["lines"][0]["level"] == "WARN"
        assert console_content_res["lines"][0]["raw"] == "[11:00:00] [Server thread/WARN]: Compressed Router Warning"

        # EN: Decompressed download of .log.gz returns plain text (.log filename).
        # JA: .log.gz の展開ダウンロード（decompress=True）はプレーンテキスト（.log ファイル名）を返すこと。
        dl_resp = await servers_download_log(
            server_id=server.id,
            log_id="logs/2026-03-08-1.log.gz",
            decompress=True,
            db=db,
            current_user=admin_user,
        )
        assert dl_resp.media_type == "text/plain; charset=utf-8"
        assert "test-server-2026-03-08-1.log" in dl_resp.headers["Content-Disposition"]

        # EN: Raw download of .log.gz (decompress=False) returns application/gzip.
        # JA: .log.gz の非展開ダウンロード（decompress=False）は application/gzip を返すこと。
        dl_raw_resp = await console_download_log(
            server_id=server.id,
            log_id="logs/2026-03-08-1.log.gz",
            decompress=False,
            db=db,
            current_user=admin_user,
        )
        assert dl_raw_resp.media_type == "application/gzip"
        assert "test-server-2026-03-08-1.log.gz" in dl_raw_resp.headers["Content-Disposition"]


@pytest.mark.parametrize(
    "server_type,log_layout,expected_default",
    [
        ("vanilla", "logs_latest", "logs/latest.log"),
        ("paper", "logs_latest", "logs/latest.log"),
        ("purpur", "logs_latest", "logs/latest.log"),
        ("folia", "logs_latest", "logs/latest.log"),
        ("fabric", "logs_latest", "logs/latest.log"),
        ("forge", "logs_latest_and_debug", "logs/latest.log"),
        ("neoforge", "logs_latest_and_debug", "logs/latest.log"),
        ("youer", "logs_latest_and_debug", "logs/latest.log"),
        ("velocity", "logs_latest", "logs/latest.log"),
        ("waterdogpe", "logs_latest", "logs/latest.log"),
        ("viaproxy", "logs_latest", "logs/latest.log"),
        ("geyser_standalone", "root_geyser", "geyser.log"),
        ("bungeecord", "proxy_log", "proxy.log.0"),
        ("bedrock", "memory_only", MEMORY_CONSOLE_LOG_ID),
        ("bedrock_connect", "memory_only", MEMORY_CONSOLE_LOG_ID),
        ("mc_xbox_broadcast", "memory_only", MEMORY_CONSOLE_LOG_ID),
    ],
)
def test_all_16_server_types_log_discovery_and_read(
    tmp_path: Path,
    server_type: str,
    log_layout: str,
    expected_default: str,
):
    """
    EN: Verify log discovery and reading across all 16 supported server types, including missing crash-reports directory handling.
    JA: 全16種類のサーバー種別すべてにおいてログ探索・読み込みが正常に機能し、crash-reports 未存在時もエラーにならないことを検証する。
    """
    srv_dir = tmp_path / f"srv_{server_type}"
    srv_dir.mkdir()

    fake_proc = None
    if log_layout in ("logs_latest", "logs_latest_and_debug"):
        logs_dir = srv_dir / "logs"
        logs_dir.mkdir()
        (logs_dir / "latest.log").write_text(f"[12:00:00] [main/INFO]: Starting {server_type}\n", encoding="utf-8")
        if log_layout == "logs_latest_and_debug":
            (logs_dir / "debug.log").write_text(f"[12:00:00] [main/DEBUG]: Debug {server_type}\n", encoding="utf-8")
    elif log_layout == "root_geyser":
        (srv_dir / "geyser.log").write_text("[12:00:00 INFO] Starting Geyser Standalone\n", encoding="utf-8")
    elif log_layout == "proxy_log":
        (srv_dir / "proxy.log.0").write_text("12:00:00 [INFO] Enabled BungeeCord\n", encoding="utf-8")
        (srv_dir / "proxy.log.0.lck").write_text("", encoding="utf-8")
        (srv_dir / "proxy.log.1").write_text("11:00:00 [INFO] Previous BungeeCord session\n", encoding="utf-8")
    elif log_layout == "memory_only":
        fake_proc = SimpleNamespace(
            log_buffer=[f"[12:00:00 INFO] {server_type} stdout line"],
            started_at=datetime(2026, 3, 10, 12, 0, 0, tzinfo=timezone.utc),
        )

    server = _make_server(srv_dir, server_type=server_type, server_id=f"id-{server_type}")
    with patch("services.server_logs_service.MinecraftManager.get", return_value=fake_proc):
        listing = list_server_logs(server)
        assert listing["default_log_id"] == expected_default
        assert listing["has_crash_reports"] is False
        assert listing["categories"]["crash_report"] == []

        content = read_server_log(server, expected_default)
        assert content["returned_lines"] >= 1
        assert content["lines"][0]["level"] == "INFO"
