# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for dedicated unprivileged system user and hardened systemd service deployment on Ubuntu/Linux.
JA: Ubuntu/Linux 向け専用非特権ユーザーおよびハードニング済み systemd サービス構成の自動テスト。
"""

from __future__ import annotations

import contextlib
import os
import shutil
import sqlite3
import stat
import subprocess
import sys
import zipfile
from pathlib import Path

import database
import pytest
from core.config import APP_VERSION
from services import update_archive

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts import rollback_update, startup_health_checks  # noqa: E402

_REQUIRE_BASH = pytest.mark.skipif(
    os.name == "nt" or shutil.which("bash") is None,
    reason="POSIX bash shell tests run only on Unix-like hosts",
)


def _run_bash(cmd: str | list[str], *, cwd: Path | None = None, env: dict[str, str] | None = None):
    if isinstance(cmd, list):
        return subprocess.run(
            cmd,
            cwd=cwd or REPO_ROOT,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
    return subprocess.run(
        ["bash", "-euo", "pipefail", "-c", cmd],
        cwd=cwd or REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def test_deploy_systemd_unit_hardening_and_env_order():
    """
    EN: Verify deploy/sectortail.service defines required hardening directives, removes legacy dual units,
        and places Environment= defaults strictly before EnvironmentFile=.
    JA: deploy/sectortail.service が必須ハードニング設定を備え、旧 2 ユニットが削除され、
        Environment= の既定値定義が EnvironmentFile= より前に配置されていることを検証する。
    """
    unit_path = REPO_ROOT / "deploy" / "sectortail.service"
    assert unit_path.is_file()
    assert not (REPO_ROOT / "deploy" / "sectortail-backend.service").exists()
    assert not (REPO_ROOT / "deploy" / "sectortail-frontend.service").exists()

    text = unit_path.read_text(encoding="utf-8")
    lines = [line.strip() for line in text.splitlines()]

    assert "Copyright (C) 2026 SectorSky" in text
    assert "SPDX-License-Identifier: GPL-3.0-or-later" in text

    required_lines = (
        "Type=simple",
        "User=sectortail",
        "Group=sectortail",
        "WorkingDirectory=/opt/sectortail",
        'Environment="HOME=/opt/sectortail"',
        'Environment="APP_HOST=0.0.0.0"',
        'Environment="APP_PORT=11443"',
        'Environment="FRONTEND_PORT=3000"',
        'Environment="PIP_CACHE_DIR=/var/cache/sectortail/pip"',
        'Environment="NPM_CONFIG_CACHE=/var/cache/sectortail/npm"',
        'Environment="XDG_CACHE_HOME=/var/cache/sectortail/xdg"',
        "EnvironmentFile=-/opt/sectortail/.env",
        "ExecStartPre=/opt/sectortail/.venv/bin/python /opt/sectortail/scripts/init_env.py --quiet",
        "ExecStart=/opt/sectortail/.venv/bin/python -u /opt/sectortail/scripts/startup_supervisor.py --ensure-build",
        "KillMode=mixed",
        "TimeoutStopSec=120",
        "Restart=on-failure",
        "RestartForceExitStatus=42",
        "RestartSec=5",
        "LimitNOFILE=65536",
        "UMask=0027",
        "CacheDirectory=sectortail",
        "CacheDirectoryMode=0750",
        "NoNewPrivileges=yes",
        "CapabilityBoundingSet=",
        "AmbientCapabilities=",
        "ProtectSystem=strict",
        "ProtectHome=yes",
        "PrivateTmp=yes",
        "ReadWritePaths=/opt/sectortail",
        "ProtectKernelTunables=yes",
        "ProtectKernelModules=yes",
        "ProtectKernelLogs=yes",
        "ProtectControlGroups=yes",
        "ProtectClock=yes",
        "ProtectHostname=yes",
        "PrivateDevices=yes",
        "RestrictSUIDSGID=yes",
        "RestrictRealtime=yes",
        "LockPersonality=yes",
        "RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6 AF_NETLINK",
        "SystemCallArchitectures=native",
        "WantedBy=multi-user.target",
    )
    for expected in required_lines:
        assert expected in lines, f"Missing expected systemd directive: {expected}"

    for incompatible in ("MemoryDenyWriteExecute=yes", "ProcSubset=pid", "ProtectProc=invisible", "PrivateUsers=yes"):
        assert incompatible not in text
    assert 'Environment="NODE_ENV=production"' not in lines

    # EN: Ensure systemd reads Environment= defaults before EnvironmentFile= so .env overrides take effect.
    # JA: .env での設定上書きを有効にするため Environment= がすべて EnvironmentFile= より前にあることを検証。
    env_indices = [idx for idx, ln in enumerate(lines) if ln.startswith("Environment=")]
    env_file_indices = [idx for idx, ln in enumerate(lines) if ln.startswith("EnvironmentFile=")]
    assert len(env_indices) >= 9
    assert len(env_file_indices) == 1
    assert max(env_indices) < env_file_indices[0]


def test_supervisor_stop_timeout_aligns_with_systemd():
    """
    EN: Verify supervisor non-container backend stop timeout leaves ample margin within TimeoutStopSec=120.
    JA: スーパーバイザーの非コンテナ時停止タイムアウトが systemd の TimeoutStopSec=120 内に十分収まることを確認する。
    """
    sup_text = (REPO_ROOT / "scripts" / "startup_supervisor.py").read_text(encoding="utf-8")
    assert "be_stop_timeout = 60.0 if container_mode else 45.0" in sup_text


def test_update_archive_and_rollback_include_service_installer_and_clean_deploy(tmp_path: Path):
    """
    EN: Verify self-update and CLI rollback include install-ubuntu-service.sh, prune stale deploy .service
        units cleanly, and preserve executable bits on shell scripts.
    JA: 自己更新と CLI ロールバックが install-ubuntu-service.sh を収録し、旧 deploy/*.service のみを
        掃除しつつ .sh スクリプトの実行権限を維持することを検証する。
    """
    assert "install-ubuntu-service.sh" in update_archive.APP_CODE_FILES
    assert "deploy" in update_archive.CLEAN_SYNC_DIRS
    assert ".service" in update_archive.CLEAN_SYNC_EXTENSIONS
    assert "deploy" in rollback_update.CLEAN_SYNC_DIRS
    assert ".service" in rollback_update.CLEAN_SYNC_EXTENSIONS

    zip_path = tmp_path / "release-check.zip"
    ver = APP_VERSION
    count, digest = update_archive.build_release_archive(REPO_ROOT, zip_path, ver)
    assert count > 10 and len(digest) == 64

    with zipfile.ZipFile(zip_path, "r") as zf:
        names = set(zf.namelist())
    assert f"SectorTail-v{ver}/install-ubuntu-service.sh" in names
    assert f"SectorTail-v{ver}/deploy/sectortail.service" in names
    assert f"SectorTail-v{ver}/deploy/sectortail-backend.service" not in names
    assert f"SectorTail-v{ver}/deploy/sectortail-frontend.service" not in names

    # EN: Simulate updating an existing deployment tree containing stale two-unit templates.
    # JA: 旧 2 ユニット雛形が残存する配置先に対するクリーン同期の挙動を検証する。
    src_root = tmp_path / "src_tree"
    dst_root = tmp_path / "dst_tree"
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(src_root)
    extracted_root = src_root / f"SectorTail-v{ver}"

    stale_backend = dst_root / "deploy" / "sectortail-backend.service"
    stale_frontend = dst_root / "deploy" / "sectortail-frontend.service"
    stale_backend.parent.mkdir(parents=True, exist_ok=True)
    stale_backend.write_text("[Unit]\nDescription=Legacy\n", encoding="utf-8")
    stale_frontend.write_text("[Unit]\nDescription=Legacy\n", encoding="utf-8")

    result = update_archive.apply_clean_sync(extracted_root, dst_root)
    assert result["removed"] >= 2
    assert not stale_backend.exists()
    assert not stale_frontend.exists()
    assert (dst_root / "deploy" / "sectortail.service").is_file()
    assert (dst_root / "deploy" / "docker-entrypoint.sh").is_file()
    assert (dst_root / "install-ubuntu-service.sh").is_file()

    if os.name != "nt":
        for sh_rel in ("install-ubuntu-service.sh", "rollback.sh", "deploy/docker-entrypoint.sh"):
            mode = (dst_root / sh_rel).stat().st_mode
            assert mode & stat.S_IXUSR


def test_sqlite_enforce_file_permissions_and_race_safety(tmp_path: Path):
    """
    EN: Verify _enforce_sqlite_file_permissions clamps SQLite db/wal/shm files to 0600 on POSIX
        and ignores missing or transient WAL/SHM paths safely.
    JA: POSIX 環境で _enforce_sqlite_file_permissions が DB 本体・WAL・SHM を 0600 に制限し、
        未存在または一時的なファイル消失エラーを安全に無視することを検証する。
    """
    db_path = tmp_path / "sector_tail.db"
    with contextlib.closing(sqlite3.connect(db_path)) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY, val TEXT)")
        conn.execute("INSERT INTO sample (val) VALUES ('ok')")
        conn.commit()
        if os.name != "nt":
            for suffix in ("", "-wal", "-shm"):
                cand = Path(f"{db_path}{suffix}")
                if cand.exists():
                    cand.chmod(0o644)
            database._enforce_sqlite_file_permissions(db_path)
            assert stat.S_IMODE(db_path.stat().st_mode) == 0o600
            for suffix in ("-wal", "-shm"):
                cand = Path(f"{db_path}{suffix}")
                if cand.exists():
                    assert stat.S_IMODE(cand.stat().st_mode) == 0o600

    # EN: Missing files and memory URLs must be handled safely without raising FileNotFoundError.
    # JA: 存在しないパスおよびメモリ DB URL 指定時も例外を送出せず正常終了することを確認する。
    database._enforce_sqlite_file_permissions(tmp_path / "missing.db")
    assert database._resolve_sqlite_db_path("sqlite+aiosqlite:///:memory:") is None
    assert database._resolve_sqlite_db_path("postgresql+asyncpg://localhost/app") is None


@_REQUIRE_BASH
def test_ubuntu_shell_scripts_syntax_and_cli_guards():
    """
    EN: Verify shell syntax and non-root CLI validation guards in install-ubuntu-service.sh.
    JA: Ubuntu 関連シェルスクリプトの構文および install-ubuntu-service.sh の CLI 事前拒否ガードを検証する。
    """
    syntax = _run_bash(
        [
            "bash",
            "-n",
            "install-ubuntu-service.sh",
            "start-ubuntu-prod.sh",
            "start-ubuntu-dev.sh",
            "start-ubuntu-dev-concurrently.sh",
            "start-termux.sh",
            "start-termux-dev.sh",
            "start-termux-prod.sh",
            "setup-ubuntu.sh",
            "rollback.sh",
        ]
    )
    assert syntax.returncode == 0, syntax.stderr

    help_res = _run_bash(["bash", "install-ubuntu-service.sh", "--help"])
    assert help_res.returncode == 0
    assert "--migrate-from" in help_res.stdout
    assert "--fix-permissions" in help_res.stdout

    invalid_invocations = [
        (["--dir", "/home/alice/sectortail"], 2),
        (["--dir", "/root/sectortail"], 2),
        (["--dir", "/run/user/1000/sectortail"], 2),
        (["--port", "443"], 2),
        (["--frontend-port", "80"], 2),
        (["--port", "11443", "--frontend-port", "11443"], 2),
        (["--user", "root"], 2),
        (["--remove-user"], 2),
    ]
    for args, expected_rc in invalid_invocations:
        res = _run_bash(["bash", "install-ubuntu-service.sh", *args])
        assert res.returncode == expected_rc, f"Expected exit {expected_rc} for {args}, got {res.returncode}: {res.stderr}"


@_REQUIRE_BASH
def test_fix_permissions_preserves_extensionless_executables(tmp_path: Path):
    """
    EN: Verify apply_workspace_permissions preserves executable bits on extensionless binaries while
        making shell scripts executable and clamping sensitive files/SQLite DBs to 0600.
    JA: apply_workspace_permissions が拡張子なし実行バイナリの +x を破壊せず維持し、
        .sh への実行権限付与と秘密ファイル・SQLite DB の 0600 固定を正しく行うことを検証する。
    """
    ws = tmp_path / "opt_st"
    cache = tmp_path / "cache_st"
    (ws / ".venv" / "bin").mkdir(parents=True)
    (ws / "frontend" / "node_modules" / ".bin").mkdir(parents=True)
    (ws / "java_runtimes" / "jdk21" / "bin").mkdir(parents=True)
    (ws / "java_runtimes" / "jdk21" / "lib").mkdir(parents=True)
    (ws / "servers" / "bedrock1").mkdir(parents=True)
    (ws / "servers" / "paper1").mkdir(parents=True)
    (ws / "data" / "tunnels" / "bin").mkdir(parents=True)
    (ws / "data" / "tunnels" / "runtime").mkdir(parents=True)
    (ws / "deploy").mkdir(parents=True)
    cache.mkdir(parents=True)

    extless_bins = [
        ws / ".venv" / "bin" / "python",
        ws / "frontend" / "node_modules" / ".bin" / "next",
        ws / "java_runtimes" / "jdk21" / "bin" / "java",
        ws / "java_runtimes" / "jdk21" / "lib" / "jspawnhelper",
        ws / "servers" / "bedrock1" / "bedrock_server",
        ws / "data" / "tunnels" / "bin" / "cloudflared",
    ]
    for bin_path in extless_bins:
        bin_path.write_text("#!/bin/sh\n", encoding="utf-8")
        bin_path.chmod(0o755)

    sh_files = [
        ws / "install-ubuntu-service.sh",
        ws / "rollback.sh",
        ws / "deploy" / "docker-entrypoint.sh",
    ]
    for sh_path in sh_files:
        sh_path.write_text("#!/usr/bin/env bash\n", encoding="utf-8")
        sh_path.chmod(0o644)

    cfg_file = ws / "servers" / "paper1" / "server.properties"
    cfg_file.write_text("server-port=25565\n", encoding="utf-8")
    cfg_file.chmod(0o644)

    secret_files = [
        ws / ".env",
        ws / "data" / "initial_admin_password.txt",
        ws / "data" / "sftp_host_key",
        ws / "data" / "sector_tail.db",
        ws / "data" / "sector_tail.db-wal",
        ws / "data" / "sector_tail.db-shm",
        ws / "data" / "tunnels" / "runtime" / "frpc.toml",
    ]
    for sec_path in secret_files:
        sec_path.write_text("secret\n", encoding="utf-8")
        sec_path.chmod(0o644)

    installer = REPO_ROOT / "install-ubuntu-service.sh"
    res = _run_bash(
        f'source "{installer}"; SECTOR_TAIL_SKIP_CHOWN=1 apply_workspace_permissions "{ws}" "{cache}" sectortail sectortail'
    )
    assert res.returncode == 0, res.stderr

    for bin_path in extless_bins:
        mode = stat.S_IMODE(bin_path.stat().st_mode)
        assert mode & stat.S_IXUSR, f"Lost owner +x on extensionless binary {bin_path}"
        assert mode & stat.S_IXGRP, f"Lost group +x on extensionless binary {bin_path}"
        assert (mode & 0o007) == 0, f"World permissions leaked on {bin_path}: {oct(mode)}"

    for sh_path in sh_files:
        mode = stat.S_IMODE(sh_path.stat().st_mode)
        assert (mode & (stat.S_IXUSR | stat.S_IXGRP)) == (stat.S_IXUSR | stat.S_IXGRP)
        assert (mode & 0o007) == 0

    cfg_mode = stat.S_IMODE(cfg_file.stat().st_mode)
    assert cfg_mode == 0o640

    tunnel_dir_mode = stat.S_IMODE((ws / "data" / "tunnels" / "runtime").stat().st_mode)
    assert tunnel_dir_mode == 0o700

    for sec_path in secret_files:
        assert stat.S_IMODE(sec_path.stat().st_mode) == 0o600


@_REQUIRE_BASH
def test_install_script_env_validation_safe_sync_and_unit_rendering(tmp_path: Path):
    """
    EN: Verify .env home-path rejection, external ReadWritePaths rendering with Environment= ordering,
        and non-destructive code sync preserving runtime files.
    JA: .env 内のホームパス拒否、外部 ReadWritePaths と Environment= 順序を保ったユニット生成、
        およびランタイムデータを消さない安全同期を検証する。
    """
    installer = REPO_ROOT / "install-ubuntu-service.sh"

    bad_env = tmp_path / "bad.env"
    bad_env.write_text('SERVERS_DIR="/home/alice/mc_servers"\n', encoding="utf-8")
    bad_res = _run_bash(f'source "{installer}"; validate_env_paths "{bad_env}" "/opt/sectortail" "" 2')
    assert bad_res.returncode == 2
    assert "ProtectHome=yes" in bad_res.stderr

    mig_env = tmp_path / "mig.env"
    mig_env.write_text("BACKUP_DIR=/opt/old_st/backups\n", encoding="utf-8")
    mig_res = _run_bash(f'source "{installer}"; validate_env_paths "{mig_env}" "/opt/sectortail" "/opt/old_st" 4')
    assert mig_res.returncode == 4

    good_env = tmp_path / "good.env"
    good_env.write_text("SERVERS_DIR=./servers\nBACKUP_DIR=/mnt/mc-backups\n", encoding="utf-8")
    rendered_unit = tmp_path / "rendered.service"
    template_unit = REPO_ROOT / "deploy" / "sectortail.service"
    render_res = _run_bash(
        f'source "{installer}"; validate_env_paths "{good_env}" "/srv/st" "" 2 && '
        f'render_systemd_unit "{template_unit}" "{rendered_unit}" "/srv/st" "mcuser" "mcgrp" "127.0.0.1" "12443" "3100" "/var/cache/sectortail" "sectortail"'
    )
    assert render_res.returncode == 0, render_res.stderr

    rendered_text = rendered_unit.read_text(encoding="utf-8")
    rendered_lines = [ln.strip() for ln in rendered_text.splitlines()]
    assert "User=mcuser" in rendered_lines
    assert "Group=mcgrp" in rendered_lines
    assert "WorkingDirectory=/srv/st" in rendered_lines
    assert 'Environment="APP_HOST=127.0.0.1"' in rendered_lines
    assert 'Environment="APP_PORT=12443"' in rendered_lines
    assert 'Environment="FRONTEND_PORT=3100"' in rendered_lines
    assert "EnvironmentFile=-/srv/st/.env" in rendered_lines
    assert "ReadWritePaths=/srv/st /mnt/mc-backups" in rendered_lines
    env_indices = [idx for idx, ln in enumerate(rendered_lines) if ln.startswith("Environment=")]
    env_file_idx = rendered_lines.index("EnvironmentFile=-/srv/st/.env")
    assert max(env_indices) < env_file_idx

    # EN: Verify safe sync does not delete user runtime files in destination.
    # JA: 配置先既存のランタイムファイルや独自ファイルがコード同期で削除されないことを検証する。
    sync_src = tmp_path / "sync_src"
    sync_dst = tmp_path / "sync_dst"
    (sync_src / "deploy").mkdir(parents=True)
    (sync_src / "deploy" / "sectortail.service").write_text("[Unit]\n", encoding="utf-8")
    (sync_src / "backend").mkdir(parents=True)
    (sync_src / "backend" / "app_marker.py").write_text("# ok\n", encoding="utf-8")

    (sync_dst / "deploy").mkdir(parents=True)
    (sync_dst / "deploy" / "sectortail-backend.service").write_text("legacy\n", encoding="utf-8")
    (sync_dst / "deploy" / "sectortail-frontend.service").write_text("legacy\n", encoding="utf-8")
    (sync_dst / "servers" / "my_world").mkdir(parents=True)
    (sync_dst / "servers" / "my_world" / "level.dat").write_text("keep\n", encoding="utf-8")
    (sync_dst / "custom_home_cache.txt").write_text("keep\n", encoding="utf-8")

    sync_res = _run_bash(f'source "{installer}"; sync_application_code "{sync_src}" "{sync_dst}"')
    assert sync_res.returncode == 0, sync_res.stderr
    assert (sync_dst / "backend" / "app_marker.py").is_file()
    assert (sync_dst / "servers" / "my_world" / "level.dat").is_file()
    assert (sync_dst / "custom_home_cache.txt").is_file()
    assert not (sync_dst / "deploy" / "sectortail-backend.service").exists()
    assert not (sync_dst / "deploy" / "sectortail-frontend.service").exists()


@_REQUIRE_BASH
def test_start_ubuntu_prod_home_delegation_and_rollback_guard():
    """
    EN: Verify start-ubuntu-prod.sh omits --in-place for /home,/root,/run/user paths while passing
        --in-place for system paths, and rollback.sh includes active-unit and recursion guards.
    JA: start-ubuntu-prod.sh が /home・/root・/run/user 配下では --in-place を付けずシステム領域のみ付与すること、
        および rollback.sh にサービス稼働検査と再帰防止ガードが含まれることを検証する。
    """
    prod_script = REPO_ROOT / "start-ubuntu-prod.sh"

    home_res = _run_bash(f'source "{prod_script}"; build_systemd_delegate_args "/home/alice/SectorTail"')
    assert home_res.returncode == 0
    assert home_res.stdout.strip() == ""

    root_res = _run_bash(f'source "{prod_script}"; build_systemd_delegate_args "/root/SectorTail"')
    assert root_res.returncode == 0
    assert root_res.stdout.strip() == ""

    opt_res = _run_bash(f'source "{prod_script}"; build_systemd_delegate_args "/opt/sectortail"')
    assert opt_res.returncode == 0
    assert opt_res.stdout.splitlines() == ["--dir", "/opt/sectortail", "--in-place"]

    rb_help = _run_bash(["bash", "rollback.sh", "--help"])
    assert rb_help.returncode == 0
    assert "usage:" in rb_help.stdout.lower()

    rb_text = (REPO_ROOT / "rollback.sh").read_text(encoding="utf-8")
    assert "SECTOR_TAIL_ROLLBACK_PRIV_DROPPED" in rb_text
    assert "systemctl is-active --quiet" in rb_text

    # EN: Also verify user-home runtime detector rejects binaries resolving under /home.
    # JA: /home 配下に解決されるランタイム実体を事前検証が確実に拒否することを確認する。
    installer = REPO_ROOT / "install-ubuntu-service.sh"
    nvm_res = _run_bash(
        f'source "{installer}"; check_runtime_binary_location "node" "/home/alice/.nvm/versions/node/v20.18.0/bin/node"'
    )
    assert nvm_res.returncode == 3
    assert "ProtectHome=yes" in nvm_res.stderr


@_REQUIRE_BASH
def test_launcher_and_supervisor_port_precedence(tmp_path: Path, monkeypatch):
    """
    EN: Verify dev/prod launchers and startup supervisor honor .env APP_PORT while letting explicit PORT override.
    JA: 開発・本番起動スクリプトおよび起動スーパーバイザーが .env の APP_PORT を反映しつつ明示 PORT 上書きを優先することを検証する。
    """
    app_dir = tmp_path / "staging_inst"
    app_dir.mkdir(parents=True)
    (app_dir / ".env").write_text(
        "APP_HOST=127.0.0.1\nAPP_PORT=12443\nLOG_DIR=./custom_logs\n",
        encoding="utf-8",
    )

    monkeypatch.delenv("PORT", raising=False)
    monkeypatch.delenv("HOST", raising=False)
    monkeypatch.delenv("APP_PORT", raising=False)
    monkeypatch.delenv("APP_HOST", raising=False)
    loaded = startup_health_checks.load_env_file(app_dir)
    assert (loaded.get("PORT") or loaded.get("APP_PORT") or "11443") == "12443"
    assert (loaded.get("HOST") or loaded.get("APP_HOST") or "0.0.0.0") == "127.0.0.1"

    monkeypatch.setenv("PORT", "13443")
    loaded_override = startup_health_checks.load_env_file(app_dir)
    assert (loaded_override.get("PORT") or loaded_override.get("APP_PORT") or "11443") == "13443"

    # EN: Extract and execute _read_dotenv_var from start-ubuntu-dev.sh against tmp_path/.env.
    # JA: start-ubuntu-dev.sh 内の .env 読み取り関数で APP_PORT=12443 と PORT=13443 の優先順を確認する。
    dev_sh = REPO_ROOT / "start-ubuntu-dev.sh"
    res_default = _run_bash(
        f'cd "{app_dir}" && '
        f'eval "$(sed -n "/^_read_dotenv_var()/,/^}}/p" "{dev_sh}")" && '
        f'unset HOST PORT && '
        f'[[ -n "${{HOST:-}}" ]] || HOST="$(_read_dotenv_var APP_HOST)"; '
        f'[[ -n "${{PORT:-}}" ]] || PORT="$(_read_dotenv_var APP_PORT)"; '
        f'printf "%s:%s" "${{HOST:-0.0.0.0}}" "${{PORT:-11443}}"'
    )
    assert res_default.returncode == 0, res_default.stderr
    assert res_default.stdout.strip() == "127.0.0.1:12443"

    res_override = _run_bash(
        f'cd "{app_dir}" && '
        f'eval "$(sed -n "/^_read_dotenv_var()/,/^}}/p" "{dev_sh}")" && '
        f'HOST=0.0.0.0 PORT=13443; '
        f'[[ -n "${{HOST:-}}" ]] || HOST="$(_read_dotenv_var APP_HOST)"; '
        f'[[ -n "${{PORT:-}}" ]] || PORT="$(_read_dotenv_var APP_PORT)"; '
        f'printf "%s:%s" "${{HOST:-0.0.0.0}}" "${{PORT:-11443}}"'
    )
    assert res_override.returncode == 0, res_override.stderr
    assert res_override.stdout.strip() == "0.0.0.0:13443"


def test_setup_and_launcher_scripts_protect_frontend_dev_dependencies():
    """
    EN: Verify setup scripts and prod launchers keep NODE_ENV=production scoped away from npm dependency installs.
    JA: 各 OS のセットアップ・本番起動スクリプトで npm 依存インストールへ NODE_ENV=production が波及しないことを検証する。
    """
    install_sh = (REPO_ROOT / "install-ubuntu-service.sh").read_text(encoding="utf-8")
    assert "-u NODE_ENV" in install_sh
    assert "-u NPM_CONFIG_PRODUCTION" in install_sh
    assert "ci --include=dev" in install_sh

    setup_ubuntu = (REPO_ROOT / "setup-ubuntu.sh").read_text(encoding="utf-8")
    assert "env -u NODE_ENV -u NPM_CONFIG_PRODUCTION -u NPM_CONFIG_OMIT npm ci --include=dev" in setup_ubuntu

    setup_termux = (REPO_ROOT / "setup-termux.sh").read_text(encoding="utf-8")
    assert "env -u NODE_ENV -u NPM_CONFIG_PRODUCTION -u NPM_CONFIG_OMIT npm install --include=dev" in setup_termux

    start_termux_prod = (REPO_ROOT / "start-termux-prod.sh").read_text(encoding="utf-8")
    assert 'export NODE_ENV="production"' not in start_termux_prod

    setup_win = (REPO_ROOT / "setup-windows.ps1").read_text(encoding="utf-8")
    assert "Remove-Item Env:NODE_ENV" in setup_win
    assert "npm ci --maxsockets=4 --include=dev" in setup_win

    proc_ops = (REPO_ROOT / "scripts" / "startup_process_ops.py").read_text(encoding="utf-8")
    assert 'build_env["NODE_ENV"] = "production"' in proc_ops
    assert 'fe_env["NODE_ENV"] = "production"' in proc_ops


@_REQUIRE_BASH
@pytest.mark.parametrize("has_legacy_db", [False, True])
def test_start_termux_uses_repository_root_unless_legacy_data_exists(tmp_path: Path, has_legacy_db: bool):
    """
    EN: Verify start-termux.sh runs from the repository root, or from backend/ when a database already exists there.
    JA: start-termux.sh がリポジトリルートで起動し、backend/ に既存 DB がある場合だけ backend/ を使うことを検証する。
    """
    app = tmp_path / "app"
    stubs = tmp_path / "bin"
    for directory in (app / "backend" / "data", app / "frontend", stubs):
        directory.mkdir(parents=True)
    shutil.copyfile(REPO_ROOT / "start-termux.sh", app / "start-termux.sh")
    if has_legacy_db:
        (app / "backend" / "data" / "sector_tail.db").write_bytes(b"")

    record = tmp_path / "cwd.txt"
    python_stub = f'#!/usr/bin/env bash\ncase "$1" in */backend/main.py) pwd > "{record}" ;; esac\n'
    npm_stub = "#!/usr/bin/env bash\nexec sleep 5\n"
    for name, body in (("python", python_stub), ("npm", npm_stub)):
        (stubs / name).write_text(body, encoding="utf-8")
        (stubs / name).chmod(0o755)

    env = {**os.environ, "PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}"}
    result = _run_bash(["bash", str(app / "start-termux.sh")], cwd=tmp_path, env=env)

    assert result.returncode == 0, result.stderr
    expected = app / "backend" if has_legacy_db else app
    assert Path(record.read_text(encoding="utf-8").strip()).resolve() == expected.resolve()
    assert ("using the existing data in backend/" in result.stderr) is has_legacy_db
