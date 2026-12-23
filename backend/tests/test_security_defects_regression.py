# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Automated regression tests for security controls, permissions, and defect remediations.
JA: セキュリティ統制、権限検証、および不具合修正の自動回帰テスト群。
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from routers.automations import _check_script_task_permission
from routers.files import _check_file_perm
from routers.players import _validate_player_name, _validate_reason
from routers.servers import _validate_safe_jvm_args
from services.launch_command import _split_jvm_args
from services.minecraft import MinecraftProcess


class DummyUser:
    """
    EN: Mock user representation for authorization testing.
    JA: 認可テスト用のモックユーザー表現。
    """

    def __init__(self, username: str, role: str, user_id: str = "test-user-id"):
        self.id = user_id
        self.username = username
        self.role = role
        self.is_active = True
        self.hashed_password = ""


@pytest.mark.asyncio
async def test_global_file_permissions():
    """
    EN: Verify global files scope requires admin role for writing and menu permission for reading.
    JA: グローバルファイル階層で読み取りにメニュー権限、書き込みに管理者ロールを要求することを検証する。
    """
    admin_user = DummyUser("admin", "admin")
    regular_user = DummyUser("user1", "user")
    mock_db = MagicMock()

    # EN: Admin can read and write global files.
    # JA: 管理者はグローバルファイルの読み書きが許可される。
    await _check_file_perm(mock_db, admin_user, "global", "server.file.read")
    await _check_file_perm(mock_db, admin_user, "global", "server.file.write")

    # EN: Non-admin write to global files is rejected with 403.
    # JA: 一般ユーザーによるグローバルファイルへの書き込みは 403 で拒否される。
    with pytest.raises(HTTPException) as exc_info:
        await _check_file_perm(mock_db, regular_user, "global", "server.file.write")
    assert exc_info.value.status_code == 403
    assert "global_write_forbidden" in str(exc_info.value.detail)


def test_automation_script_task_admin_restriction():
    """
    EN: Verify host OS script execution tasks require administrator privileges.
    JA: ホスト OS スクリプト実行タスクの登録・編集・実行に管理者ロールを必須とすることを検証する。
    """
    admin_user = DummyUser("admin", "admin")
    regular_user = DummyUser("user1", "user")

    script_tasks = [{"task_type": "script", "params": {"script": "echo 1"}}]
    normal_tasks = [{"task_type": "command", "params": {"command": "say hello"}}]

    # EN: Regular user is allowed to configure non-script tasks.
    # JA: 一般ユーザーはスクリプト以外の通常タスクを設定可能。
    _check_script_task_permission(regular_user, normal_tasks, server_id="srv-1")

    # EN: Administrator is allowed to configure script tasks.
    # JA: 管理者はスクリプトタスクを設定可能。
    _check_script_task_permission(admin_user, script_tasks, server_id="srv-1")

    # EN: Regular user attempting to configure script task is rejected.
    # JA: 一般ユーザーによるスクリプトタスクの設定は 403 で拒否される。
    with pytest.raises(HTTPException) as exc_info:
        _check_script_task_permission(regular_user, script_tasks, server_id="srv-1")
    assert exc_info.value.status_code == 403
    assert "script_admin_only" in str(exc_info.value.detail)


def test_player_name_and_reason_validation():
    """
    EN: Validate player usernames and kick/ban reasons against command injection characters.
    JA: コマンドインジェクションを防ぐためプレイヤー名および理由の入力検証をテストする。
    """
    # EN: Valid player usernames pass validation.
    # JA: 正常なプレイヤー名は検証を通過する。
    assert _validate_player_name("Steve") == "Steve"
    assert _validate_player_name("Alex_123") == "Alex_123"
    assert _validate_player_name("Player-One") == "Player-One"

    # EN: Usernames containing newlines or illegal characters are rejected.
    # JA: 改行文字や不正な記号を含むユーザー名は 400 で拒否される。
    with pytest.raises(HTTPException) as exc_info:
        _validate_player_name("Steve\nop Alex")
    assert exc_info.value.status_code == 400

    with pytest.raises(HTTPException):
        _validate_player_name("Steve;say hacked")

    with pytest.raises(HTTPException):
        _validate_player_name("")

    # EN: Valid kick/ban reasons pass validation.
    # JA: 正常な理由文字列は検証を通過する。
    assert _validate_reason("Rule violation") == "Rule violation"
    assert _validate_reason("") == ""

    # EN: Reasons containing newlines are rejected.
    # JA: 改行を含む理由は 400 で拒否される。
    with pytest.raises(HTTPException) as exc_info:
        _validate_reason("Rule violation\nop Alex")
    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_minecraft_process_send_command_sanitization():
    """
    EN: Verify MinecraftProcess strips newline characters as defense-in-depth against command injection.
    JA: コマンドインジェクションに対する多層防御として MinecraftProcess が改行を除去することを検証する。
    """
    proc = MinecraftProcess("srv-1", "/tmp", "server.jar", "java", "1G", "2G", "")
    mock_stdin = MagicMock()
    mock_stdin.drain = AsyncMock()
    mock_process = MagicMock()
    mock_process.stdin = mock_stdin
    proc.process = mock_process

    # EN: Sending a command with newlines should replace them with spaces and append exactly one trailing newline.
    # JA: 改行を含むコマンドは空白に置換され、末尾に1つのみ改行が付与されて書き込まれる。
    await proc.send_command("kick player1\nop attacker\n")
    mock_stdin.write.assert_called_once_with(b"kick player1 op attacker\n")


def test_dangerous_jvm_args_restriction():
    """
    EN: Verify dangerous JVM options are rejected at API boundary and stripped by launch command tokenizer.
    JA: 危険な JVM オプションが API 境界で拒否され、コマンド分割処理で除去されることを検証する。
    """
    # EN: Safe JVM flags pass validation.
    # JA: 安全な JVM フラグは検証を通過する。
    _validate_safe_jvm_args("-Xms2G -Xmx4G -XX:+UseG1GC")

    # EN: Dangerous JVM flags triggering OS commands or loading arbitrary libraries are rejected.
    # JA: OS コマンド実行や任意ライブラリ読み込みを引き起こす危険な引数は拒否される。
    dangerous_cases = [
        "-XX:OnError=calc.exe",
        '-XX:OnOutOfMemoryError="shutdown -r"',
        "-javaagent:/tmp/evil.jar",
        "-agentlib:jdwp=transport=dt_socket",
        "-agentpath:/tmp/libevil.so",
        "-Djava.library.path=/tmp",
        "-Xrunjdwp:transport=dt_socket",
    ]
    for flag in dangerous_cases:
        with pytest.raises(HTTPException) as exc_info:
            _validate_safe_jvm_args(f"-Xms1G {flag} -Xmx2G")
        assert exc_info.value.status_code == 400
        assert "forbidden_jvm_arg" in str(exc_info.value.detail)

    # EN: Split JVM args filters out dangerous options as defense-in-depth.
    # JA: _split_jvm_args は多層防御として危険なオプションを除去する。
    tokens = _split_jvm_args("-Xms1G -XX:OnError=reboot -Xmx2G -javaagent:/tmp/agent.jar")
    assert "-Xms1G" in tokens
    assert "-Xmx2G" in tokens
    assert not any("onerror" in t.lower() for t in tokens)
    assert not any("javaagent" in t.lower() for t in tokens)


@pytest.mark.asyncio
async def test_ssrf_webhook_guard():
    """
    EN: Verify webhook URL validator blocks SSRF attempts against localhost and private IP addresses.
    JA: Webhook URL 検証がローカルホストやプライベート IP に対する SSRF 攻撃を遮断することを検証する。
    """
    from services.webhook_guard import validate_webhook_url

    # EN: Loopback, private IP ranges, and cloud metadata IPs must be rejected.
    # JA: ループバック、プライベート IP、およびクラウドアドレスは遮断される。
    is_safe, _ = await validate_webhook_url("http://127.0.0.1:8000/api", resolve_dns=False)
    assert not is_safe

    is_safe, _ = await validate_webhook_url("http://localhost/test", resolve_dns=False)
    assert not is_safe

    is_safe, _ = await validate_webhook_url("http://169.254.169.254/latest/meta-data/", resolve_dns=False)
    assert not is_safe

    is_safe, _ = await validate_webhook_url("http://192.168.1.1/admin", resolve_dns=False)
    assert not is_safe

    is_safe, _ = await validate_webhook_url("file:///etc/passwd", resolve_dns=False)
    assert not is_safe
