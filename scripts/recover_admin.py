#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Cross-platform CLI for SectorTail host-authenticated administrator emergency recovery.
JA: クロスプラットフォーム対応の SectorTail 管理者緊急回復 CLI スクリプト。
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import os
import re
import sys
from pathlib import Path
from typing import Any, Optional

# EN: Enforce UTF-8 output streams on Windows/POSIX consoles so bilingual prompts never raise UnicodeEncodeError.
# JA: Windows / POSIX コンソール双方でバイリンガルメッセージが文字化けや例外を起こさないよう UTF-8 を再設定する。
for _stream in (sys.stdout, sys.stderr):
    reconf = getattr(_stream, "reconfigure", None)
    if callable(reconf):
        try:
            reconf(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            pass

SCRIPT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = SCRIPT_ROOT / "backend"
EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE_OR_AMBIGUOUS = 2
EXIT_OWNERSHIP_MISMATCH = 3
EXIT_NOT_FOUND_OR_INVALID = 4


class _RejectPlaintextPasswordAction(argparse.Action):
    """
    EN: Argparse action rejecting plaintext password CLI arguments to prevent shell history and process-list exposure.
    JA: シェル履歴およびプロセス一覧（ps）への平文パスワード露出を防ぐため、CLI 引数経由のパスワード指定を拒否する。
    """

    def __call__(self, parser: argparse.ArgumentParser, namespace: argparse.Namespace, values: Any, option_string=None):
        sys.stderr.write(
            f"[ERROR] Plaintext password arguments ({option_string}) are forbidden to protect credentials from shell "
            "history and process listings.\n"
            "Use interactive prompt (default) or '--generate-password' instead.\n"
        )
        raise SystemExit(EXIT_USAGE_OR_AMBIGUOUS)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="recover-admin",
        description=(
            "SectorTail Administrator Emergency Recovery CLI "
            "(host-authenticated offline/online SQLite WAL recovery)."
        ),
    )
    parser.add_argument("--app-dir", help="Target SectorTail installation root directory (contains .env / data/).")
    parser.add_argument("--env-file", help="Explicit path to target instance .env configuration file.")
    parser.add_argument("--db-path", help="Explicit path to target SQLite database file (sector_tail.db).")
    parser.add_argument("--username", help="Target administrator username (default: admin).")
    parser.add_argument("--list-admins", action="store_true", help="List admin accounts in the resolved instance and exit.")
    parser.add_argument(
        "--generate-password",
        action="store_true",
        help="Generate a time-limited temporary password written to 0600 data/admin_recovery_password.txt.",
    )
    parser.add_argument(
        "--force-change",
        action="store_true",
        help="Require password change on next sign-in even when entering an interactive password.",
    )
    parser.add_argument(
        "--no-password-reset",
        action="store_true",
        help="Do not change password; clear lockouts/sessions and apply --reset-mfa / --reset-passkeys / --reactivate.",
    )
    parser.add_argument(
        "--ttl-minutes",
        type=int,
        default=None,
        help="Temporary recovery password lifetime in minutes (default: from .env or 30).",
    )
    parser.add_argument("--reset-mfa", action="store_true", help="Clear TOTP MFA secret and recovery codes.")
    parser.add_argument("--reset-passkeys", action="store_true", help="Remove all registered WebAuthn passkeys.")
    parser.add_argument("--reactivate", action="store_true", help="Re-enable a disabled administrator account.")
    parser.add_argument("--create-admin", action="store_true", help="Create the admin user if missing (emergency restore).")
    parser.add_argument("--dry-run", action="store_true", help="Inspect target instance and show planned actions only.")
    parser.add_argument("--yes", action="store_true", help="Skip interactive confirmation (requires explicit target flag or container).")
    parser.add_argument("--password", nargs="?", action=_RejectPlaintextPasswordAction, help=argparse.SUPPRESS)
    parser.add_argument("--new-password", nargs="?", action=_RejectPlaintextPasswordAction, help=argparse.SUPPRESS)
    return parser


def _parse_dotenv_file(env_path: Path) -> dict[str, str]:
    """
    EN: Parse simple KEY=VALUE entries from a .env file cleanly without mutating process state.
    JA: プロセス環境を変更せずに .env ファイルから KEY=VALUE 定義を純粋に読み取る。
    """
    values: dict[str, str] = {}
    if not env_path.is_file():
        return values
    raw = env_path.read_text(encoding="utf-8-sig")
    for line in raw.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, val = stripped.split("=", 1)
        k = key.strip()
        v = val.strip()
        if len(v) >= 2 and ((v[0] == '"' and v[-1] == '"') or (v[0] == "'" and v[-1] == "'")):
            v = v[1:-1]
        values[k] = v
    return values


def _resolve_relative_path(raw: str, base_dir: Path) -> Path:
    """
    EN: Resolve a configured path relative to base_dir rather than arbitrary caller CWD.
    JA: 相対パスをコマンド実行時の CWD ではなく対象インスタンス基準ディレクトリからの絶対パスとして解決する。
    """
    cand = Path(raw).expanduser()
    if cand.is_absolute():
        return cand.resolve()
    return (base_dir / cand).resolve()


def _sqlite_db_path_from_url(database_url: str, base_dir: Path) -> Optional[Path]:
    raw = (database_url or "").strip()
    m = re.match(r"^sqlite(?:\+[a-z0-9_]+)?:///(.*)$", raw, flags=re.IGNORECASE)
    if not m:
        return None
    db_part = m.group(1).strip()
    if not db_part or db_part == ":memory:" or db_part.startswith("file::memory:"):
        return None
    return _resolve_relative_path(db_part, base_dir)


def _has_instance_markers(directory: Path) -> bool:
    return (directory / ".env").is_file() or (directory / "data" / "sector_tail.db").is_file()


def _resolve_target_paths(args: argparse.Namespace) -> tuple[str, Path, Optional[Path], Path, Path, Path, dict[str, str]]:
    """
    EN: Resolve exact target instance paths with precedence (--db-path > --env-file > --app-dir > script root) and ambiguity checks.
    JA: --db-path ＞ --env-file ＞ --app-dir ＞ スクリプト配置ルートの優先順で対象インスタンスを厳格解決する。
    """
    has_explicit = bool(args.db_path or args.env_file or args.app_dir)
    is_container = os.environ.get("SECTOR_TAIL_CONTAINER") == "1"
    try:
        cwd = Path.cwd().resolve()
    except OSError:
        # EN: Fallback cleanly if the caller CWD became unreachable after a root->user privilege drop.
        # JA: 権限降格後に呼び出し元 CWD（0750 /home 等）へ進入できない場合も安全にフォールバックする。
        cwd = SCRIPT_ROOT.resolve()

    if not has_explicit:
        if cwd != SCRIPT_ROOT.resolve() and _has_instance_markers(cwd):
            raise SystemExit(
                _err_exit(
                    EXIT_USAGE_OR_AMBIGUOUS,
                    "Ambiguous working directory detected across potential SectorTail instances:\n"
                    f"  Current directory : {cwd}\n"
                    f"  Script location   : {SCRIPT_ROOT}\n"
                    "Specify target explicitly using --app-dir <path>, --env-file <file>, or --db-path <file>.",
                )
            )
        if args.yes and not args.dry_run and not args.list_admins and not is_container:
            raise SystemExit(
                _err_exit(
                    EXIT_USAGE_OR_AMBIGUOUS,
                    "Non-interactive '--yes' execution requires an explicit target (--app-dir, --env-file, or --db-path) "
                    "to prevent accidental resets on multi-instance hosts.",
                )
            )

    if args.env_file:
        env_file = Path(args.env_file).expanduser().resolve()
        if not env_file.is_file():
            raise SystemExit(_err_exit(EXIT_NOT_FOUND_OR_INVALID, f"Specified .env file not found: {env_file}"))
    elif args.app_dir:
        cand_app = Path(args.app_dir).expanduser().resolve()
        if not cand_app.is_dir():
            raise SystemExit(_err_exit(EXIT_NOT_FOUND_OR_INVALID, f"Specified --app-dir does not exist: {cand_app}"))
        cand_env = cand_app / ".env"
        env_file = cand_env if cand_env.is_file() else None
    elif args.db_path:
        db_probe = Path(args.db_path).expanduser().resolve()
        parent_app = db_probe.parent.parent if db_probe.parent.name == "data" else db_probe.parent
        cand_env = parent_app / ".env"
        env_file = cand_env if cand_env.is_file() else None
    else:
        container_home = os.environ.get("SECTOR_TAIL_HOME", "").strip()
        default_root = Path(container_home).expanduser().resolve() if (is_container and container_home) else SCRIPT_ROOT
        cand_env = default_root / ".env"
        env_file = cand_env if cand_env.is_file() else None

    if args.app_dir:
        app_dir = Path(args.app_dir).expanduser().resolve()
    elif args.env_file and env_file is not None:
        app_dir = env_file.parent
    elif args.db_path:
        db_probe = Path(args.db_path).expanduser().resolve()
        app_dir = db_probe.parent.parent if db_probe.parent.name == "data" else db_probe.parent
    else:
        container_home = os.environ.get("SECTOR_TAIL_HOME", "").strip()
        app_dir = Path(container_home).expanduser().resolve() if (is_container and container_home) else SCRIPT_ROOT

    if not app_dir.is_dir():
        raise SystemExit(_err_exit(EXIT_NOT_FOUND_OR_INVALID, f"Resolved application directory does not exist: {app_dir}"))

    env_map = _parse_dotenv_file(env_file) if env_file is not None else {}

    def _cfg(key: str, default: str = "") -> str:
        if key in env_map and env_map[key] != "":
            return env_map[key]
        if is_container and os.environ.get(key):
            return os.environ[key]
        return default

    raw_data_dir = _cfg("DATA_DIR", "./data")
    data_dir = _resolve_relative_path(raw_data_dir, app_dir)
    raw_log_dir = _cfg("LOG_DIR", "./logs")
    log_dir = _resolve_relative_path(raw_log_dir, app_dir)

    if args.db_path:
        resolution_source = "--db-path"
        db_path = Path(args.db_path).expanduser().resolve()
        if not args.app_dir and not args.env_file and db_path.parent.name == "data":
            data_dir = db_path.parent
    elif args.env_file:
        resolution_source = "--env-file"
        db_url = _cfg("DATABASE_URL", "sqlite+aiosqlite:///./data/sector_tail.db")
        resolved = _sqlite_db_path_from_url(db_url, app_dir)
        if resolved is None:
            raise SystemExit(_err_exit(EXIT_NOT_FOUND_OR_INVALID, f"Unsupported or in-memory DATABASE_URL: {db_url}"))
        db_path = resolved
    elif args.app_dir:
        resolution_source = "--app-dir"
        db_url = _cfg("DATABASE_URL", "sqlite+aiosqlite:///./data/sector_tail.db")
        resolved = _sqlite_db_path_from_url(db_url, app_dir)
        if resolved is None:
            raise SystemExit(_err_exit(EXIT_NOT_FOUND_OR_INVALID, f"Unsupported or in-memory DATABASE_URL: {db_url}"))
        db_path = resolved
    else:
        resolution_source = "container-env" if is_container else "script-root"
        db_url = _cfg("DATABASE_URL", "sqlite+aiosqlite:///./data/sector_tail.db")
        resolved = _sqlite_db_path_from_url(db_url, app_dir)
        if resolved is None:
            raise SystemExit(_err_exit(EXIT_NOT_FOUND_OR_INVALID, f"Unsupported or in-memory DATABASE_URL: {db_url}"))
        db_path = resolved

    runtime_meta = {
        "APP_PORT": _cfg("APP_PORT", "11443"),
        "FRONTEND_PORT": _cfg("FRONTEND_PORT", "3000"),
        "CORS_ORIGINS": _cfg("CORS_ORIGINS", ""),
        "TTL": _cfg("ADMIN_RECOVERY_TEMP_PASSWORD_TTL_MINUTES", "30"),
    }
    return resolution_source, app_dir, env_file, db_path, data_dir, log_dir, runtime_meta


def _err_exit(code: int, message: str) -> int:
    sys.stderr.write(f"[ERROR] {message}\n")
    return code


def _print_fingerprint(info: Any) -> None:
    print("========================================================================")
    print("SectorTail Target Instance Fingerprint")
    print(f"  Resolution  : {info.resolution_source}")
    print(f"  App Dir     : {info.app_dir}")
    print(f"  Env File    : {info.env_file if info.env_file else '(none - using defaults)'}")
    print(f"  DB Path     : {info.db_path}")
    owner_label = info.db_owner_user or str(info.db_owner_uid or "unknown")
    if info.db_exists:
        print(f"  DB Status   : exists (owner={owner_label}, size={info.db_size_bytes} bytes, mtime={info.db_mtime_iso})")
    else:
        print(f"  DB Status   : missing (dir_owner={owner_label})")
    print(f"  Ports       : APP_PORT={info.app_port}, FRONTEND_PORT={info.frontend_port}")
    if info.cors_origins:
        print(f"  CORS        : {info.cors_origins}")
    servers_preview = ", ".join(info.sample_server_names) if info.sample_server_names else "(none)"
    print(f"  MC Servers  : {info.server_count} ({servers_preview})")
    if info.admins:
        print("  Admins      :")
        for a in info.admins:
            flags = [
                "active" if a.is_active else "DISABLED",
                f"mfa={'on' if a.mfa_enabled else 'off'}({a.mfa_policy})",
                f"passkeys={a.passkey_count}",
                f"locks={a.lockout_count}",
            ]
            if a.must_change_password:
                flags.append("must_change_pw")
            print(f"    - {a.username} [{', '.join(flags)}]")
    else:
        print("  Admins      : (none found)")
    print("========================================================================")


def _prompt_yes_no(prompt_text: str, *, default: bool = False) -> bool:
    suffix = " [Y/n]: " if default else " [y/N]: "
    try:
        raw = input(prompt_text + suffix).strip().lower()
    except EOFError:
        return default
    if not raw:
        return default
    return raw in ("y", "yes")


def _select_target_username(args: argparse.Namespace, info: Any) -> str:
    if args.username:
        return args.username.strip()
    if len(info.admins) == 1:
        return info.admins[0].username
    if args.yes or args.dry_run or args.create_admin or not info.admins:
        return "admin"
    if not sys.stdin.isatty():
        return "admin"
    if any(a.username == "admin" for a in info.admins):
        default_name = "admin"
    else:
        default_name = info.admins[0].username
    chosen = input(f"Enter target admin username [{default_name}]: ").strip()
    return chosen or default_name


def _prompt_interactive_password(validate_fn: Any) -> str:
    if not sys.stdin.isatty():
        raise SystemExit(
            _err_exit(
                EXIT_USAGE_OR_AMBIGUOUS,
                "Interactive password input requires a TTY. Pass '--generate-password --yes' or '--no-password-reset --yes' for non-interactive runs.",
            )
        )
    for _attempt in range(3):
        pw1 = getpass.getpass("New admin password (min 8 chars, letters + numbers): ")
        if err_key := validate_fn(pw1):
            sys.stderr.write(f"[ERROR] Password does not satisfy policy ({err_key}). Please try again.\n")
            continue
        pw2 = getpass.getpass("Confirm new admin password: ")
        if pw1 != pw2:
            sys.stderr.write("[ERROR] Passwords do not match. Please try again.\n")
            continue
        return pw1
    raise SystemExit(_err_exit(EXIT_USAGE_OR_AMBIGUOUS, "Maximum password prompt attempts exceeded."))


async def _run_recovery_async(db_path: Path, data_dir: Path, log_dir: Path, options: Any) -> Any:
    from services.admin_recovery_service import create_isolated_sqlite_engine, execute_admin_recovery

    engine, factory = create_isolated_sqlite_engine(db_path)
    try:
        return await execute_admin_recovery(
            factory,
            options=options,
            data_dir=data_dir,
            db_path=db_path,
            log_dir=log_dir,
            ensure_schema_engine=engine,
        )
    finally:
        await engine.dispose()


def main(argv: Optional[list[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.no_password_reset and args.generate_password:
        return _err_exit(EXIT_USAGE_OR_AMBIGUOUS, "Cannot combine '--no-password-reset' with '--generate-password'.")
    if args.no_password_reset and args.force_change:
        return _err_exit(EXIT_USAGE_OR_AMBIGUOUS, "Cannot combine '--no-password-reset' with '--force-change'.")

    resolution_source, app_dir, env_file, db_path, data_dir, log_dir, runtime_meta = _resolve_target_paths(args)

    ttl_minutes = args.ttl_minutes
    if ttl_minutes is None:
        try:
            ttl_minutes = max(1, int(runtime_meta["TTL"]))
        except ValueError:
            ttl_minutes = 30
    elif ttl_minutes <= 0:
        return _err_exit(EXIT_USAGE_OR_AMBIGUOUS, "'--ttl-minutes' must be a positive integer.")

    if not db_path.exists() and not args.create_admin and not args.dry_run and not args.list_admins:
        return _err_exit(
            EXIT_NOT_FOUND_OR_INVALID,
            f"Target SQLite database does not exist: {db_path}\n"
            "Verify --app-dir / --env-file / --db-path, or pass '--create-admin' if initializing a missing admin.",
        )

    # EN: Bind backend module search path and target environment overrides BEFORE importing backend modules.
    # JA: backend モジュール読み込み前にモジュール探索パスおよび対象インスタンスの環境変数を確定させる。
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))
    os.environ["DATA_DIR"] = str(data_dir)
    os.environ["LOG_DIR"] = str(log_dir)
    os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_path.as_posix()}"

    from services import user_service
    from services.admin_recovery_service import (
        OwnershipMismatchError,
        RecoveryOptions,
        RecoveryValidationError,
        inspect_target_instance,
        verify_posix_db_ownership,
    )

    try:
        verify_posix_db_ownership(db_path, data_dir, app_dir)
    except OwnershipMismatchError as exc:
        return _err_exit(EXIT_OWNERSHIP_MISMATCH, str(exc))

    info = inspect_target_instance(
        db_path,
        resolution_source=resolution_source,
        app_dir=app_dir,
        env_file=env_file,
        data_dir=data_dir,
        log_dir=log_dir,
        app_port=runtime_meta["APP_PORT"],
        frontend_port=runtime_meta["FRONTEND_PORT"],
        cors_origins=runtime_meta["CORS_ORIGINS"],
    )
    _print_fingerprint(info)

    if args.list_admins:
        return EXIT_OK

    target_username = _select_target_username(args, info)
    matched_admin = next((a for a in info.admins if a.username == target_username), None)

    reset_mfa = bool(args.reset_mfa)
    reset_passkeys = bool(args.reset_passkeys)
    reactivate = bool(args.reactivate)
    if not args.yes and not args.dry_run and sys.stdin.isatty() and matched_admin is not None:
        if not matched_admin.is_active and not reactivate:
            reactivate = _prompt_yes_no(f"Account '{target_username}' is disabled. Re-enable account?", default=True)
        if matched_admin.mfa_enabled and not reset_mfa:
            reset_mfa = _prompt_yes_no(f"Account '{target_username}' has TOTP MFA enabled. Reset MFA?", default=False)
        if matched_admin.passkey_count > 0 and not reset_passkeys:
            reset_passkeys = _prompt_yes_no(
                f"Account '{target_username}' has {matched_admin.passkey_count} passkey(s). Remove passkeys?",
                default=False,
            )

    if args.dry_run:
        mode = (
            "no-password-reset"
            if args.no_password_reset
            else ("generate-temp-password" if args.generate_password else "interactive-password")
        )
        print("[DRY-RUN] Planned actions:")
        print(f"  - Target Username     : {target_username}")
        print(f"  - Credential Mode     : {mode}")
        print("  - Clear Lockouts      : yes")
        print("  - Revoke All Sessions : yes")
        print(f"  - Reset MFA / Passkey : reset_mfa={reset_mfa}, reset_passkeys={reset_passkeys}")
        print(f"  - Reactivate / Create : reactivate={reactivate}, create_admin={bool(args.create_admin)}")
        print("[DRY-RUN] No changes were written to disk or SQLite.")
        return EXIT_OK

    if not args.yes:
        if not sys.stdin.isatty():
            return _err_exit(
                EXIT_USAGE_OR_AMBIGUOUS,
                "Confirmation requires an interactive TTY or '--yes' with an explicit target flag.",
            )
        confirm = input(f"Type target username '{target_username}' or 'yes' to proceed: ").strip()
        if confirm not in (target_username, "yes"):
            return _err_exit(EXIT_USAGE_OR_AMBIGUOUS, "Aborted by operator confirmation.")

    new_password: Optional[str] = None
    if not args.generate_password and not args.no_password_reset:
        new_password = _prompt_interactive_password(user_service.validate_password_strength)

    actor_os_user = (
        os.environ.get("SUDO_USER")
        or os.environ.get("USER")
        or os.environ.get("USERNAME")
        or "local-operator"
    )
    options = RecoveryOptions(
        username=target_username,
        new_password=new_password,
        generate_temp_password=bool(args.generate_password),
        no_password_reset=bool(args.no_password_reset),
        force_password_change=bool(args.force_change),
        reset_mfa=reset_mfa,
        reset_passkeys=reset_passkeys,
        reactivate=reactivate,
        create_admin=bool(args.create_admin),
        temp_ttl_minutes=ttl_minutes,
        method="cli",
        actor_os_user=actor_os_user,
    )

    try:
        result = asyncio.run(_run_recovery_async(db_path, data_dir, log_dir, options))
    except RecoveryValidationError as exc:
        return _err_exit(EXIT_NOT_FOUND_OR_INVALID, str(exc))
    except OwnershipMismatchError as exc:
        return _err_exit(EXIT_OWNERSHIP_MISMATCH, str(exc))
    except Exception as exc:  # noqa: BLE001
        return _err_exit(EXIT_ERROR, f"Emergency recovery failed: {exc}")

    print("[OK] Administrator emergency recovery completed:")
    print(f"  Target User       : {result.username}")
    print(f"  Actions           : {', '.join(result.actions)}")
    print(f"  Lockouts Cleared  : {result.cleared_lockouts}")
    print(f"  Sessions Revoked  : {result.revoked_sessions}")
    print(f"  Must Change PW    : {'yes' if result.must_change_password else 'no'}")
    if result.temp_password_file is not None and result.expires_at is not None:
        exp_str = result.expires_at.strftime("%Y-%m-%d %H:%M:%S UTC")
        print(f"  Temporary PW File : {result.temp_password_file} (0600, expires {exp_str})")
        print("  Next Step         : Read that file, sign in, and change your password immediately.")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
