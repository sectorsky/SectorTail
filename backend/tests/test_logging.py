# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Unit tests for structured logging, log level filtering, log rotation archiving, and error capture.
JA: 構造化ロギング、ログレベルフィルタ、ローテーションアーカイブ、およびエラー集約の単体テスト。
"""

from __future__ import annotations

import asyncio
import io
import json
import logging
import os
import sys
import zipfile
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Optional
from urllib.parse import quote

import pytest
from pydantic import ValidationError

httpx = pytest.importorskip("httpx")
pytest.importorskip("fastapi")

from core.config import Settings, settings  # noqa: E402
from core.logging import (  # noqa: E402
    LOG_SUBDIRS,
    MASK_TOKEN,
    SafeRotatingFileHandler,
    archive_and_cleanup_logs,
    get_category_log_path,
    get_instance_log_path,
    get_logger,
    log_fatal,
    resolve_log_level,
    setup_logging,
)
from core.rate_limiter import limiter  # noqa: E402
from core.security import get_current_user  # noqa: E402
from main import app  # noqa: E402
from routers.system import MAX_CLIENT_LOG_BODY_BYTES, MAX_STACK_LENGTH, ClientLogPayload  # noqa: E402
from services import audit_service  # noqa: E402
from services.minecraft import MinecraftProcess  # noqa: E402


@pytest.fixture(autouse=True)
def _isolated_logging_and_overrides(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """
    EN: Run each test with an isolated temporary log directory, restoring state after completion.
    JA: 各テストを独立した一時ログディレクトリで実行し、終了後にロガーと依存関係を復元する。
    """
    root_logger = logging.getLogger()
    orig_handlers = list(root_logger.handlers)
    orig_level = root_logger.level
    log_dir = tmp_path / "logs"
    monkeypatch.setattr(settings, "LOG_DIR", str(log_dir))
    setup_logging(log_level="INFO", log_dir=log_dir)
    try:
        yield log_dir
    finally:
        app.dependency_overrides.clear()
        for handler in list(root_logger.handlers):
            if handler not in orig_handlers:
                root_logger.removeHandler(handler)
                if isinstance(handler, logging.FileHandler):
                    handler.close()
        for handler in orig_handlers:
            if handler not in root_logger.handlers:
                root_logger.addHandler(handler)
        root_logger.setLevel(orig_level)


def _flush_all_handlers() -> None:
    for h in logging.getLogger().handlers:
        try:
            h.flush()
        except OSError:
            pass


def _asgi_request(
    method: str,
    path: str,
    *,
    client_ip: str = "198.51.100.10",
    headers: Optional[dict[str, str]] = None,
    content: Optional[bytes] = None,
    json_body: Any = None,
):
    async def _call():
        transport = httpx.ASGITransport(app=app, client=(client_ip, 54321))
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.request(
                method,
                path,
                headers=headers,
                content=content,
                json=json_body,
                follow_redirects=False,
            )

    return asyncio.run(_call())


# ── 1. 5段階ログレベルの正規化とコンソール/ファイル出力フィルタリング ──────────
@pytest.mark.parametrize(
    ("raw_level", "expected_name", "expected_int"),
    [
        ("debug", "DEBUG", logging.DEBUG),
        ("DEBUG", "DEBUG", logging.DEBUG),
        ("info", "INFO", logging.INFO),
        ("WARN", "WARNING", logging.WARNING),
        ("warn", "WARNING", logging.WARNING),
        ("warning", "WARNING", logging.WARNING),
        ("Error", "ERROR", logging.ERROR),
        ("fatal", "CRITICAL", logging.CRITICAL),
        ("FATAL", "CRITICAL", logging.CRITICAL),
        ("critical", "CRITICAL", logging.CRITICAL),
    ],
)
def test_five_log_levels_normalization(raw_level: str, expected_name: str, expected_int: int):
    cfg = Settings(LOG_LEVEL=raw_level)
    assert cfg.LOG_LEVEL == expected_name
    assert resolve_log_level(raw_level) == expected_int


def test_invalid_log_level_fallback_in_settings_and_rejected_in_client_schema(tmp_path: Path):
    with pytest.warns(RuntimeWarning, match="Unknown LOG_LEVEL"):
        cfg = Settings(LOG_LEVEL="TRACE")
    assert cfg.LOG_LEVEL == "INFO"
    # Windows PowerShell が出力する UT BOM + 日本語コメント付き .env でも文字化けせず読めること
    bom_env = tmp_path / "windows_bom.env"
    bom_env.write_bytes("LOG_LEVEL=WARN\n# 日本語コメント\nLOG_RETENTION_DAYS=21\n".encode("utf-8-sig"))
    bom_cfg = Settings(_env_file=bom_env)
    assert bom_cfg.LOG_LEVEL == "WARNING"
    assert bom_cfg.LOG_RETENTION_DAYS == 21
    with pytest.raises(ValidationError):
        ClientLogPayload(level="TRACE", message="bad")
    assert resolve_log_level("TRACE") == logging.INFO
    assert resolve_log_level(None) == logging.INFO


def test_console_vs_file_filtering_and_fatal_helpers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    console_buf = io.StringIO()
    monkeypatch.setattr(sys, "stdout", console_buf)
    log_dir = tmp_path / "filter_logs"
    setup_logging(log_level="WARN", log_dir=log_dir)

    for subdir in LOG_SUBDIRS:
        assert (log_dir / subdir).is_dir()

    test_logger = get_logger("app.test.levels")
    test_logger.debug("MSG_DEBUG_ONLY_FILE")
    test_logger.info("MSG_INFO_ONLY_FILE")
    test_logger.warning("MSG_WARN_BOTH")
    test_logger.error("MSG_ERROR_BOTH")
    test_logger.fatal("MSG_FATAL_METHOD")
    log_fatal(test_logger, "MSG_FATAL_HELPER")

    _flush_all_handlers()

    console_out = console_buf.getvalue()
    app_log_file = get_category_log_path("app", log_dir=log_dir)
    file_out = app_log_file.read_text(encoding="utf-8")

    # コンソールは WARN 以上のみ出力し、DEBUG / INFO は抑止されること
    assert "MSG_DEBUG_ONLY_FILE" not in console_out
    assert "MSG_INFO_ONLY_FILE" not in console_out
    assert "[WARNING] app.test.levels: MSG_WARN_BOTH" in console_out
    assert "[ERROR] app.test.levels: MSG_ERROR_BOTH" in console_out
    assert "[CRITICAL] app.test.levels: MSG_FATAL_METHOD" in console_out
    assert "[CRITICAL] app.test.levels: MSG_FATAL_HELPER" in console_out

    # ファイルログ (logs/app/api_YYYY-MM-DD.log) は常時 DEBUG 以上すべてを記録すること
    for expected in (
        "[DEBUG] app.test.levels: MSG_DEBUG_ONLY_FILE",
        "[INFO] app.test.levels: MSG_INFO_ONLY_FILE",
        "[WARNING] app.test.levels: MSG_WARN_BOTH",
        "[ERROR] app.test.levels: MSG_ERROR_BOTH",
        "[CRITICAL] app.test.levels: MSG_FATAL_METHOD",
        "[CRITICAL] app.test.levels: MSG_FATAL_HELPER",
    ):
        assert expected in file_out


# ── 2. 責務別ディレクトリへの自動ルーティング & 監査サービス連携 ─────────────────
def test_responsibility_based_namespace_routing_and_audit_sync(_isolated_logging_and_overrides: Path):
    log_dir = _isolated_logging_and_overrides

    get_logger("app.lifecycle").info("APP_LIFECYCLE_EVENT")
    get_logger("routers.servers").debug("ROUTER_DEBUG_EVENT")
    get_logger("client.frontend").error("CLIENT_CRASH_EVENT")
    get_logger("tasks.automation").info("AUTOMATION_TICK_EVENT")
    get_logger("tasks.metrics").debug("METRICS_SAMPLE_EVENT")
    get_logger("tasks.backup").info("BACKUP_RUN_EVENT")

    fake_db = SimpleNamespace(added=[])
    fake_db.add = lambda obj: fake_db.added.append(obj)
    actor = SimpleNamespace(id=1, username="admin")
    audit_service.record(
        fake_db,  # type: ignore[arg-type]
        audit_service.AuditAction.SERVER_START,
        actor=actor,  # type: ignore[arg-type]
        target="SurvivalWorld",
        detail={"port": 25565, "rcon_password": "HiddenRconPassword"},
        ip_address="192.0.2.50",
        server_id="srv-01",
    )

    _flush_all_handlers()

    app_text = get_category_log_path("app", log_dir=log_dir).read_text(encoding="utf-8")
    client_text = get_category_log_path("client", log_dir=log_dir).read_text(encoding="utf-8")
    sched_text = get_category_log_path("tasks_automation", log_dir=log_dir).read_text(encoding="utf-8")
    backup_text = get_category_log_path("tasks_backup", log_dir=log_dir).read_text(encoding="utf-8")
    audit_text = get_category_log_path("audit", log_dir=log_dir).read_text(encoding="utf-8")

    assert "APP_LIFECYCLE_EVENT" in app_text
    assert "ROUTER_DEBUG_EVENT" in app_text
    assert "CLIENT_CRASH_EVENT" not in app_text
    assert "AUTOMATION_TICK_EVENT" not in app_text
    assert "BACKUP_RUN_EVENT" not in app_text
    assert "action=server_start" not in app_text

    assert "CLIENT_CRASH_EVENT" in client_text
    assert "AUTOMATION_TICK_EVENT" in sched_text
    assert "METRICS_SAMPLE_EVENT" in sched_text
    assert "BACKUP_RUN_EVENT" in backup_text

    assert len(fake_db.added) == 1
    assert "[AUDIT] action=server_start actor=admin target=SurvivalWorld ip=192.0.2.50" in audit_text
    assert "HiddenRconPassword" not in audit_text


# ── 3. 機密情報マスクフィルター (***MASKED***) の検証 ──────────────────────────
def test_sensitive_strings_are_masked_in_log_file(_isolated_logging_and_overrides: Path):
    log_dir = _isolated_logging_and_overrides
    sec_logger = get_logger("app.security.test")

    raw_jwt = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhZG1pbiIsInJvbGUiOiJhZG1pbiJ9.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
    raw_argon2 = "$argon2id$v=19$m=65536,t=3,p=4$c29tZXNhbHQ$RdescudvJCsgt3ub+b+dWRWJTmaaJObG"
    sec_logger.info(
        'JSON login {"username": "alice", "password": "MySuperSecretPassword!123", "secret": "TopSecret999"}'
    )
    sec_logger.info("Headers Authorization: Bearer %s | Cookie: session_id=abc123xyz; theme=dark", raw_jwt)
    sec_logger.warning("Callback https://admin:PlainUrlPass@example.com/cb?token=QueryTok777&api_key=Key888&ok=1")
    sec_logger.error("KeyValue client_secret=CS_987654 totp=654321 standalone=%s hash=%s", raw_jwt, raw_argon2)
    sec_logger.info("event=user.password_reset actor=admin target=bob")

    _flush_all_handlers()

    content = get_category_log_path("app", log_dir=log_dir).read_text(encoding="utf-8")
    for leaked in (
        "MySuperSecretPassword!123",
        "TopSecret999",
        raw_jwt,
        raw_argon2,
        "abc123xyz",
        "PlainUrlPass",
        "QueryTok777",
        "Key888",
        "CS_987654",
        "654321",
    ):
        assert leaked not in content, f"Secret leaked in log file: {leaked}"

    assert content.count(MASK_TOKEN) >= 8
    assert "event=user.password_reset" in content


# ── 4. 過去ログ自動zip圧縮・保持日数削除・Windows ファイルロック耐性 ──────────────
def test_archive_past_logs_retention_cleanup_and_active_exclusion(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    arch_logs = tmp_path / "arch_logs"
    for sub in LOG_SUBDIRS:
        (arch_logs / sub).mkdir(parents=True, exist_ok=True)

    today_str = "2026-10-27"
    # 前日以前のログ (zip 化されて archive/2026-10/ へ移動される対象)
    past_app = arch_logs / "app" / "api_2026-10-25.log"
    past_sched = arch_logs / "tasks" / "automation_2026-10-25.log"
    past_backup = arch_logs / "tasks" / "backup_2026-10-25.log"
    past_app.write_text("old api log 2026-10-25\n", encoding="utf-8")
    past_sched.write_text("old automation log 2026-10-25\n", encoding="utf-8")
    past_backup.write_text("old backup log 2026-10-25\n", encoding="utf-8")

    # 3日以上経過した日付なし旧ログ (2日以上経過の未圧縮ファイルとして回収される対象)
    stale_legacy = arch_logs / "app" / "legacy.log"
    stale_legacy.write_text("stale undated log\n", encoding="utf-8")
    three_days_ago_ts = datetime(2026, 10, 23, 12, 0, 0).timestamp()
    os.utime(stale_legacy, (three_days_ago_ts, three_days_ago_ts))

    # 当日アクティブなファイルおよび稼働中サーバー/インスタンスログ (圧縮除外対象)
    today_app = arch_logs / "app" / f"api_{today_str}.log"
    active_nextjs = arch_logs / "server" / "nextjs.log"
    active_mc = arch_logs / "instances" / "srv-alpha.log"
    today_app.write_text("active today log\n", encoding="utf-8")
    active_nextjs.write_text("nextjs running log\n", encoding="utf-8")
    active_mc.write_text("mc running log\n", encoding="utf-8")
    os.utime(active_nextjs, (three_days_ago_ts, three_days_ago_ts))
    os.utime(active_mc, (three_days_ago_ts, three_days_ago_ts))

    # 保持日数 (14日) を超過した古い zip (削除対象) と保持期間内の zip (残存対象)
    expired_dir = arch_logs / "archive" / "2026-09"
    expired_dir.mkdir(parents=True, exist_ok=True)
    expired_zip = expired_dir / "app_2026-09-15.zip"
    with zipfile.ZipFile(expired_zip, "w") as zf:
        zf.writestr("api_2026-09-15.log", "expired")

    recent_dir = arch_logs / "archive" / "2026-10"
    recent_dir.mkdir(parents=True, exist_ok=True)
    recent_zip = recent_dir / "audit_2026-10-20.zip"
    with zipfile.ZipFile(recent_zip, "w") as zf:
        zf.writestr("operations_2026-10-20.log", "keep")

    stats = archive_and_cleanup_logs(arch_logs, retention_days=14, today_str=today_str)
    assert stats["archived_files"] == 4
    assert stats["deleted_archives"] == 1

    # 過去 .log は元ディレクトリから消え、archive/2026-10/ 配下の zip に格納されていること
    assert not past_app.exists()
    assert not past_sched.exists()
    assert not past_backup.exists()
    assert not stale_legacy.exists()

    app_zip = arch_logs / "archive" / "2026-10" / "app_2026-10-25.zip"
    tasks_zip = arch_logs / "archive" / "2026-10" / "tasks_2026-10-25.zip"
    legacy_zip = arch_logs / "archive" / "2026-10" / "app_2026-10-23.zip"
    assert app_zip.is_file()
    assert tasks_zip.is_file()
    assert legacy_zip.is_file()

    with zipfile.ZipFile(tasks_zip, "r") as zf:
        assert set(zf.namelist()) == {"automation_2026-10-25.log", "backup_2026-10-25.log"}

    # 当日ログ・稼働中 nextjs.log・インスタンスログは圧縮されず残っていること
    assert today_app.is_file()
    assert active_nextjs.is_file()
    assert active_mc.is_file()

    # 期限切れ zip と空になった月ディレクトリが削除され、保持期間内の zip は残ること
    assert not expired_zip.exists()
    assert not expired_dir.exists()
    assert recent_zip.is_file()


def test_daily_category_handler_midnight_rollover_archives_previous_day(tmp_path: Path):
    roll_dir = tmp_path / "daily_roll_logs"
    setup_logging(log_level="INFO", log_dir=roll_dir)
    app_logger = get_logger("app.midnight")
    app_logger.info("before-midnight-line")
    _flush_all_handlers()

    first_day_path = get_category_log_path("app", log_dir=roll_dir)
    assert first_day_path.is_file()

    # 翌日 00:05 の created タイムスタンプを持つレコードを送出し、日次切替 + 前日 zip 化を検証
    future_dt = datetime(2099, 1, 2, 0, 5, 0)
    rec = app_logger.makeRecord(
        name="app.midnight",
        level=logging.INFO,
        fn=__file__,
        lno=1,
        msg="after-midnight-line",
        args=(),
        exc_info=None,
    )
    rec.created = future_dt.timestamp()
    app_logger.handle(rec)
    _flush_all_handlers()

    next_day_path = roll_dir / "app" / "api_2099-01-02.log"
    assert next_day_path.is_file()
    assert "after-midnight-line" in next_day_path.read_text(encoding="utf-8")
    assert not first_day_path.exists()


def test_safe_rotating_handler_and_windows_permission_error_resilience(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    rot_dir = tmp_path / "rot_logs"
    rot_dir.mkdir(parents=True, exist_ok=True)
    target_log = rot_dir / "api_2026-10-27.log"

    handler = SafeRotatingFileHandler(
        target_log,
        maxBytes=256,
        backupCount=5,
        retention_days=14,
    )
    try:
        rot_logger = logging.getLogger("sectortail.test.rotation")
        rot_logger.setLevel(logging.DEBUG)
        rot_logger.propagate = False
        rot_logger.addHandler(handler)
        try:
            for idx in range(12):
                rot_logger.info("rotation line %02d %s", idx, "x" * 40)
            assert (rot_dir / "api_2026-10-27.log.1").is_file()

            # Windows 特有のファイルロック (PermissionError) 発生時もアプリがクラッシュしないこと
            def _locked_rollover(_self: RotatingFileHandler) -> None:
                raise PermissionError("[WinError 32] process cannot access file")

            monkeypatch.setattr(RotatingFileHandler, "doRollover", _locked_rollover)
            for idx in range(5):
                rot_logger.error("post-lock line %02d %s", idx, "y" * 40)
            handler.flush()
            assert "post-lock line 04" in target_log.read_text(encoding="utf-8")
        finally:
            rot_logger.removeHandler(handler)
    finally:
        handler.close()


# ── 5. Minecraft プロセスログの logs/instances/<server_id>.log 分離検証 ──────────
def test_minecraft_process_streams_stdout_to_instances_log_isolated_from_system_log(
    _isolated_logging_and_overrides: Path, tmp_path: Path
):
    log_dir = _isolated_logging_and_overrides
    srv_dir = tmp_path / "mc_srv"
    srv_dir.mkdir(parents=True, exist_ok=True)

    proc = MinecraftProcess(
        server_id="survival_01",
        server_dir=str(srv_dir),
        jar_file="server.jar",
        java_path="java",
        min_mem="1G",
        max_mem="2G",
        jvm_args="",
    )

    class _FakeStdout:
        def __init__(self, lines: list[bytes]) -> None:
            self._lines = list(lines)

        async def readline(self) -> bytes:
            if self._lines:
                return self._lines.pop(0)
            return b""

    proc.pid = 42424
    proc.status = "running"
    proc.process = SimpleNamespace(  # type: ignore[assignment]
        stdout=_FakeStdout(
            [
                b"[12:00:01] [Server thread/INFO]: Starting minecraft server version 1.21.4\n",
                b'[12:00:02] [Server thread/INFO]: Done (1.234s)! For help, type "help"\n',
            ]
        ),
        kill=lambda: None,
    )

    asyncio.run(proc._read_output())
    _flush_all_handlers()

    inst_log = get_instance_log_path("survival_01", log_dir=log_dir)
    assert inst_log == log_dir / "instances" / "survival_01.log"
    assert inst_log.is_file()
    inst_text = inst_log.read_text(encoding="utf-8")
    assert "Starting minecraft server version 1.21.4" in inst_text
    assert 'Done (1.234s)! For help, type "help"' in inst_text

    # システムログ (logs/app/api_*.log) には Minecraft 標準出力が混入しないこと
    app_text = get_category_log_path("app", log_dir=log_dir).read_text(encoding="utf-8")
    assert "Starting minecraft server version 1.21.4" not in app_text


# ── 6. クライアントログ受付 API (client/frontend_*.log・64KB制限・レート制限) ────
def test_client_logs_ingest_routes_to_client_dir_truncates_stack_and_masks_secrets(
    _isolated_logging_and_overrides: Path,
):
    log_dir = _isolated_logging_and_overrides
    long_stack = "S" * (MAX_STACK_LENGTH + 800)
    res = _asgi_request(
        "POST",
        "/api/system/client-logs",
        client_ip="198.51.100.21",
        json_body={
            "level": "fatal",
            "message": "Unhandled crash \x1b[31mpassword=ClientPass999",
            "stack": long_stack,
            "url": "https://app.example.com/login?token=UrlSecret555",
            "timestamp": "2026-10-26T12:00:00Z",
        },
    )
    assert res.status_code == 202
    _flush_all_handlers()

    client_log_path = get_category_log_path("client", log_dir=log_dir)
    assert client_log_path.is_file()
    text = client_log_path.read_text(encoding="utf-8")
    assert "[CRITICAL] client.frontend: [Frontend]" in text
    assert "\x1b" not in text
    assert "ClientPass999" not in text
    assert "UrlSecret555" not in text
    assert MASK_TOKEN in text
    assert ("S" * MAX_STACK_LENGTH) in text
    assert ("S" * (MAX_STACK_LENGTH + 1)) not in text


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"level": "TRACE", "message": "invalid level"},
        {"level": "", "message": "empty level"},
        {"level": "ERROR", "message": "   "},
    ],
)
def test_client_logs_rejects_invalid_payloads(bad_payload: dict[str, Any]):
    res = _asgi_request("POST", "/api/system/client-logs", client_ip="198.51.100.22", json_body=bad_payload)
    assert res.status_code == 422


def test_client_logs_rejects_payload_exceeding_64kb():
    oversized = json.dumps(
        {"level": "ERROR", "message": "oversized", "stack": "X" * (MAX_CLIENT_LOG_BODY_BYTES + 1024)}
    ).encode("utf-8")
    res = _asgi_request(
        "POST",
        "/api/system/client-logs",
        client_ip="198.51.100.23",
        headers={"Content-Type": "application/json"},
        content=oversized,
    )
    assert res.status_code == 413


def test_client_logs_rate_limiter_enforces_limit():
    limiter.reset()
    burst_ip = "198.51.100.99"
    statuses = [
        _asgi_request(
            "POST",
            "/api/system/client-logs",
            client_ip=burst_ip,
            json_body={"level": "ERROR", "message": f"burst-{i}"},
        ).status_code
        for i in range(31)
    ]
    assert statuses[:30] == [202] * 30
    assert statuses[30] == 429


# ── 7. 管理者ログダウンロード API (認可・複数ディレクトリZIP/Raw・パストラバーサル防止) ──
def test_admin_logs_download_auth_and_safe_delivery(_isolated_logging_and_overrides: Path, tmp_path: Path):
    limiter.reset()
    log_dir = _isolated_logging_and_overrides
    get_logger("app.admin.test").info("Active log entry token=AdminCheckSecret")
    get_logger("audit.operations").info("[AUDIT] action=login actor=admin target=admin ip=127.0.0.1")
    _flush_all_handlers()

    app_rel = get_category_log_path("app", log_dir=log_dir).relative_to(log_dir).as_posix()
    audit_rel = get_category_log_path("audit", log_dir=log_dir).relative_to(log_dir).as_posix()

    # シンボリックリンクによる外部ファイル参照 (ZIP同梱からも単体指定からも拒否・除外されること)
    outside_secret = tmp_path / "outside_secret.txt"
    outside_secret.write_text("TOP_SECRET_ENV_CONTENT", encoding="utf-8")
    symlink_log = log_dir / "app" / "evil_symlink.log"
    try:
        symlink_log.symlink_to(outside_secret)
        has_symlink = True
    except OSError:
        has_symlink = False

    # 1) 未認証 -> 401 (スラッシュ有無とも 307 リダイレクトなし)
    for path in ("/api/admin/logs/download", "/api/admin/logs/download/"):
        unauth = _asgi_request("GET", path, client_ip="198.51.100.31")
        assert unauth.status_code == 401
        assert unauth.json()["detail"] == "i18n:auth.not_authenticated"

    # 2) 一般ユーザー (非Admin) -> 403
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=2, username="member", role="user")
    forbidden = _asgi_request("GET", "/api/admin/logs/download", client_ip="198.51.100.32")
    assert forbidden.status_code == 403
    assert forbidden.json()["detail"] == "i18n:auth.admin_required"

    # 3) 管理者 (Admin) -> ZIP 取得 (200) と Raw 取得 (200)
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=1, username="admin", role="admin")
    zip_res = _asgi_request("GET", "/api/admin/logs/download", client_ip="198.51.100.33")
    assert zip_res.status_code == 200
    assert zip_res.headers["content-type"] == "application/zip"
    assert zip_res.headers["cache-control"] == "no-store"

    with zipfile.ZipFile(io.BytesIO(zip_res.content), "r") as zf:
        names = set(zf.namelist())
        assert app_rel in names
        assert audit_rel in names
        assert "app/evil_symlink.log" not in names
        main_log_body = zf.read(app_rel).decode("utf-8")
        assert "AdminCheckSecret" not in main_log_body
        assert MASK_TOKEN in main_log_body

    raw_res = _asgi_request(
        "GET",
        f"/api/admin/logs/download?filename={quote(audit_rel, safe='/')}",
        client_ip="198.51.100.34",
    )
    assert raw_res.status_code == 200
    assert "action=login" in raw_res.text

    # 4) パストラバーサル・不正ファイル名・シンボリックリンク -> 400 で拒否
    traversal_inputs = [
        "../.env",
        "../../etc/passwd",
        "..\\..\\secret.txt",
        "/etc/passwd",
        ".env",
        "other.log",
        "app/../../.env",
        "unknown/api_2026-10-27.log",
    ]
    if has_symlink:
        traversal_inputs.append("app/evil_symlink.log")

    for idx, malicious in enumerate(traversal_inputs):
        bad_res = _asgi_request(
            "GET",
            f"/api/admin/logs/download?filename={quote(malicious, safe='')}",
            client_ip=f"198.51.101.{idx + 1}",
        )
        assert bad_res.status_code == 400, f"Malicious filename was not rejected with 400: {malicious}"


def test_received_parts_do_not_fill_the_access_log(_isolated_logging_and_overrides: Path, tmp_path: Path):
    """
    EN: Successful parts of an upload are left out, while failures and all other requests stay in the log.
    JA: アップロードの一部を受け取った記録だけを除き、失敗とほかのリクエストは記録に残す。
    """
    setup_logging(log_dir=tmp_path)
    requests = [
        ("PUT", "/api/files/s1/uploads/u1/batch", 200, False),
        ("PUT", "/api/files/s1/uploads/u1/compare?discard=1", 200, False),
        ("PUT", "/api/v1/import/sessions/i1/batch", 200, False),
        ("PUT", "/api/v1/import/sessions/i1/chunks?offset=0", 200, False),
        ("PUT", "/api/files/s1/uploads/u2/batch", 507, True),
        ("POST", "/api/files/s1/uploads/u1/place", 200, True),
        ("PUT", "/api/servers/s1", 200, True),
    ]
    for method, path, status, _logged in requests:
        logging.getLogger("uvicorn.access").info('%s - "%s %s HTTP/%s" %d', "127.0.0.1:1", method, path, "1.1", status)
    text = get_category_log_path("app", log_dir=tmp_path).read_text(encoding="utf-8")
    assert [f'"{method} {path} HTTP/1.1" {status}' in text for method, path, status, _ in requests] == [r[3] for r in requests]
