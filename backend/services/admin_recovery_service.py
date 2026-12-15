# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Core administrator emergency recovery service shared by CLI tools and startup trigger handling.
JA: CLI ツールおよび起動時ワンショットトリガー処理で共有される管理者緊急回復のコアサービス。
"""

from __future__ import annotations

import os
import secrets
import sqlite3
import stat
from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal, Optional

from core.config import settings
from core.logging import get_logger
from sqlalchemy import delete, event, func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

try:
    import pwd
except ImportError:  # pragma: no cover - Windows lacks POSIX pwd module
    pwd = None  # type: ignore[assignment]

logger = get_logger(__name__)

TRIGGER_FILENAME = "RESET_ADMIN_REQUEST"
RECOVERY_PASSWORD_FILENAME = "admin_recovery_password.txt"
MAX_TRIGGER_BYTES = 4096
ALLOWED_TRIGGER_KEYS: frozenset[str] = frozenset(
    {
        "username",
        "reset_mfa",
        "reset_passkeys",
        "reactivate",
        "create_admin",
        "no_password_reset",
        "ttl_minutes",
    }
)
DEFAULT_RECOVERY_TTL_MINUTES = 30


class RecoveryError(Exception):
    """
    EN: Base exception for administrator emergency recovery failures.
    JA: 管理者緊急回復処理における基底例外クラス。
    """


class RecoveryValidationError(RecoveryError):
    """
    EN: Exception raised when recovery inputs, trigger contents, or target state are invalid.
    JA: リカバリ引数、トリガーファイル内容、または対象アカウント状態が不正な場合の例外。
    """


class OwnershipMismatchError(RecoveryError):
    """
    EN: Exception raised when POSIX caller UID mismatches the SQLite database file owner.
    JA: POSIX 環境で実行ユーザー UID と SQLite データベース所有者が一致しない場合の例外。
    """


@dataclass
class AdminAccountSummary:
    """
    EN: Snapshot of an administrative account for target confirmation and listing.
    JA: 対象インスタンス確認および一覧表示用の管理者アカウント概要データ。
    """

    username: str
    display_name: str
    is_active: bool
    mfa_enabled: bool
    mfa_policy: str
    passkey_count: int
    lockout_count: int
    must_change_password: bool


@dataclass
class TargetInstanceInfo:
    """
    EN: Resolved SectorTail instance metadata and database fingerprint for multi-instance verification.
    JA: 複数インスタンス誤操作防止のために解決された対象インスタンスおよび DB 指紋情報。
    """

    resolution_source: str
    app_dir: Path
    env_file: Optional[Path]
    db_path: Path
    data_dir: Path
    log_dir: Path
    db_exists: bool
    db_owner_uid: Optional[int] = None
    db_owner_user: str = ""
    db_size_bytes: int = 0
    db_mtime_iso: str = ""
    app_port: str = ""
    frontend_port: str = ""
    cors_origins: str = ""
    server_count: int = 0
    sample_server_names: list[str] = field(default_factory=list)
    admins: list[AdminAccountSummary] = field(default_factory=list)


@dataclass
class RecoveryOptions:
    """
    EN: Parameters governing one administrator emergency recovery operation.
    JA: 1 回の管理者緊急回復処理における実行パラメータ定義。
    """

    username: str = "admin"
    new_password: Optional[str] = None
    generate_temp_password: bool = False
    no_password_reset: bool = False
    force_password_change: bool = False
    reset_mfa: bool = False
    reset_passkeys: bool = False
    reactivate: bool = False
    create_admin: bool = False
    temp_ttl_minutes: int = DEFAULT_RECOVERY_TTL_MINUTES
    method: Literal["cli", "trigger_file"] = "cli"
    actor_os_user: str = ""


@dataclass
class RecoveryResult:
    """
    EN: Outcome summary of a completed administrator emergency recovery operation.
    JA: 管理者緊急回復の実行結果サマリー。
    """

    username: str
    created_new_admin: bool
    password_updated: bool
    must_change_password: bool
    temp_password_file: Optional[Path]
    expires_at: Optional[datetime]
    cleared_lockouts: int
    revoked_sessions: int
    mfa_reset: bool
    cleared_passkeys: int
    reactivated: bool
    actions: list[str]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uid_to_name(uid: Optional[int]) -> str:
    if uid is None:
        return ""
    if pwd is None:
        return str(uid)
    try:
        return pwd.getpwuid(uid).pw_name
    except KeyError:
        return str(uid)


def _generate_temp_password() -> str:
    """
    EN: Generate a high-entropy temporary recovery password guaranteed to satisfy strength rules.
    JA: パスワード強度ポリシーを確実に満たす高エントロピーな一時回復パスワードを生成する。
    """
    candidate = secrets.token_urlsafe(18)
    if not (any(ch.isalpha() for ch in candidate) and any(ch.isdigit() for ch in candidate)):
        candidate = f"{candidate}A1"
    return candidate


def enforce_sqlite_0600(db_path: Path) -> None:
    """
    EN: Enforce owner-only 0600 permissions on SQLite DB, WAL, and SHM files on POSIX hosts.
    JA: POSIX 環境において SQLite 本体および WAL/SHM ファイルの権限を 0600 に強制設定する。
    """
    if os.name == "nt":
        return
    for candidate in (db_path, Path(f"{db_path}-wal"), Path(f"{db_path}-shm")):
        try:
            if candidate.exists() and not candidate.is_symlink():
                os.chmod(candidate, 0o600)
        except OSError:
            pass


def verify_posix_db_ownership(db_path: Path, data_dir: Path, app_dir: Optional[Path] = None) -> None:
    """
    EN: Refuse execution when caller UID conflicts with POSIX SQLite database ownership to prevent WAL corruption.
    JA: SQLite の WAL/SHM 所有権破壊を防ぐため、実行 UID と DB ファイル所有者の不一致を事前検知して拒否する。
    """
    if os.name == "nt":
        return
    geteuid = getattr(os, "geteuid", None)
    if geteuid is None:
        return
    caller_uid = geteuid()

    candidates: list[Path] = [db_path, Path(f"{db_path}-wal"), Path(f"{db_path}-shm")]
    if not db_path.exists():
        candidates.append(data_dir)
        if app_dir is not None:
            candidates.append(app_dir)

    for candidate in candidates:
        if not candidate.exists():
            continue
        try:
            st = candidate.stat()
        except OSError:
            continue
        if st.st_uid != caller_uid:
            owner_name = _uid_to_name(st.st_uid)
            caller_name = _uid_to_name(caller_uid)
            hint_user = owner_name or str(st.st_uid)
            raise OwnershipMismatchError(
                f"Caller '{caller_name}' (uid={caller_uid}) does not match owner '{owner_name}' (uid={st.st_uid}) "
                f"of '{candidate}'. Run via 'recover-admin.sh' as owner or 'sudo -u {hint_user}'."
            )
        if db_path.exists():
            continue
        return


def write_recovery_password_file(
    data_dir: Path,
    username: str,
    temp_password: str,
    expires_at: datetime,
) -> Path:
    """
    EN: Atomically persist a temporary recovery password with 0600 permissions without logging secrets.
    JA: 秘密値をログへ出力せず、権限 0600 で一時回復パスワードファイル (<DATA_DIR>/admin_recovery_password.txt) を安全に書き出す。
    """
    data_dir.mkdir(parents=True, exist_ok=True)
    target = data_dir / RECOVERY_PASSWORD_FILENAME
    body = (
        f"SectorTail Administrator Emergency Recovery\n"
        f"Username   : {username}\n"
        f"Password   : {temp_password}\n"
        f"ExpiresUTC : {expires_at.astimezone(timezone.utc).isoformat()}\n"
        f"Action     : Sign in and change your password before expiration; this file will be removed automatically.\n"
    )
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, body.encode("utf-8"))
    finally:
        os.close(fd)
    if os.name != "nt":
        try:
            os.chmod(target, 0o600)
        except OSError:
            pass
    return target


def remove_recovery_password_files(data_dir: Path, *, remove_initial: bool = False) -> None:
    """
    EN: Safely delete temporary recovery (and optionally initial bootstrap) password files from data_dir.
    JA: 一時回復パスワードファイル（および必要時は初回パスワードファイル）を安全に削除する。
    """
    targets = [data_dir / RECOVERY_PASSWORD_FILENAME]
    if remove_initial:
        targets.append(data_dir / "initial_admin_password.txt")
    for p in targets:
        try:
            p.unlink()
        except FileNotFoundError:
            continue
        except OSError as exc:
            logger.warning("Failed to remove password file %s: %s", p, str(exc))


def create_isolated_sqlite_engine(db_path: Path) -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    """
    EN: Construct an isolated async SQLite engine bound explicitly to db_path with WAL and foreign-key pragmas.
    JA: 任意のインスタンス DB パスへ明示接続する分離非同期 SQLite エンジンとセッションファクトリを生成する。
    """
    db_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    def _on_connect(dbapi_connection: Any, _record: Any) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
        finally:
            cursor.close()

    event.listen(engine.sync_engine, "connect", _on_connect)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    return engine, factory


def inspect_target_instance(
    db_path: Path,
    *,
    resolution_source: str,
    app_dir: Path,
    env_file: Optional[Path],
    data_dir: Path,
    log_dir: Path,
    app_port: str = "",
    frontend_port: str = "",
    cors_origins: str = "",
) -> TargetInstanceInfo:
    """
    EN: Inspect target SectorTail instance DB metadata, sample servers, and admin accounts read-only before recovery.
    JA: リカバリ実行前に対象インスタンスの DB 所有者・サイズ・登録サーバー名・管理者一覧を読み取り専用で確認する。
    """
    db_exists = db_path.is_file()
    info = TargetInstanceInfo(
        resolution_source=resolution_source,
        app_dir=app_dir,
        env_file=env_file,
        db_path=db_path,
        data_dir=data_dir,
        log_dir=log_dir,
        db_exists=db_exists,
        app_port=app_port,
        frontend_port=frontend_port,
        cors_origins=cors_origins,
    )
    stat_target = db_path if db_exists else (data_dir if data_dir.exists() else app_dir)
    if stat_target.exists():
        try:
            st = stat_target.stat()
            info.db_owner_uid = st.st_uid
            info.db_owner_user = _uid_to_name(st.st_uid)
            if db_exists:
                info.db_size_bytes = st.st_size
                info.db_mtime_iso = datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        except OSError:
            pass

    if not db_exists:
        return info

    uri = f"{db_path.resolve().as_uri()}?mode=ro"
    try:
        with closing(sqlite3.connect(uri, uri=True, timeout=5.0)) as conn:
            cur = conn.cursor()
            tables = {row[0] for row in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            if "minecraft_servers" in tables:
                cnt_row = cur.execute("SELECT COUNT(*) FROM minecraft_servers").fetchone()
                info.server_count = int(cnt_row[0]) if cnt_row else 0
                srv_rows = cur.execute(
                    "SELECT COALESCE(NULLIF(display_name, ''), name) FROM minecraft_servers "
                    "ORDER BY sort_order ASC, created_at ASC LIMIT 3"
                ).fetchall()
                info.sample_server_names = [str(r[0]) for r in srv_rows if r and r[0]]

            if "users" in tables:
                user_cols = {row[1] for row in cur.execute("PRAGMA table_info(users)").fetchall()}
                has_mfa = "mfa_enabled" in user_cols
                has_mfa_pol = "mfa_policy" in user_cols
                has_must_change = "must_change_password" in user_cols
                admin_rows = cur.execute(
                    f"""
                    SELECT id, username, display_name, is_active,
                           {("mfa_enabled" if has_mfa else "0")},
                           {("mfa_policy" if has_mfa_pol else "'optional'")},
                           {("must_change_password" if has_must_change else "0")}
                    FROM users WHERE role = 'admin' ORDER BY username ASC
                    """
                ).fetchall()
                passkey_counts: dict[str, int] = {}
                if "user_passkeys" in tables:
                    for uid, cnt in cur.execute("SELECT user_id, COUNT(*) FROM user_passkeys GROUP BY user_id").fetchall():
                        passkey_counts[str(uid)] = int(cnt)
                lockout_counts: dict[str, int] = {}
                if "login_lockouts" in tables:
                    now_str = _utcnow().strftime("%Y-%m-%d %H:%M:%S")
                    for uname, cnt in cur.execute(
                        "SELECT username, COUNT(*) FROM login_lockouts WHERE locked_until IS NOT NULL AND locked_until > ? GROUP BY username",
                        (now_str,),
                    ).fetchall():
                        lockout_counts[str(uname)] = int(cnt)
                for uid, uname, dname, active, mfa_on, mfa_pol, must_chg in admin_rows:
                    uname_str = str(uname)
                    info.admins.append(
                        AdminAccountSummary(
                            username=uname_str,
                            display_name=str(dname or ""),
                            is_active=bool(active),
                            mfa_enabled=bool(mfa_on),
                            mfa_policy=str(mfa_pol or "optional"),
                            passkey_count=passkey_counts.get(str(uid), 0),
                            lockout_count=lockout_counts.get(uname_str, 0),
                            must_change_password=bool(must_chg),
                        )
                    )
    except sqlite3.Error as exc:
        logger.warning("Failed to inspect SQLite database %s: %s", db_path, str(exc))
    return info


def _append_audit_file_line(log_dir: Optional[Path], log_line: str) -> None:
    """
    EN: Append a sanitized audit log line to <log_dir>/audit/operations_YYYY-MM-DD.log for standalone CLI runs.
    JA: スタンドアロン CLI 実行時にも <log_dir>/audit/operations_YYYY-MM-DD.log へ監査記録を追記する。
    """
    if log_dir is None:
        return
    try:
        audit_dir = log_dir / "audit"
        audit_dir.mkdir(parents=True, exist_ok=True)
        now = datetime.now()
        file_path = audit_dir / f"operations_{now:%Y-%m-%d}.log"
        stamp = now.strftime("%Y-%m-%d %H:%M:%S")
        with open(file_path, "a", encoding="utf-8") as fh:
            fh.write(f"{stamp} [WARNING] audit.operations: {log_line}\n")
    except OSError as exc:
        logger.warning("Could not append standalone audit log file in %s: %s", log_dir, str(exc))


async def ensure_recovery_schema(engine: AsyncEngine) -> None:
    """
    EN: Ensure database schema and migrations exist before executing recovery transactions on an isolated engine.
    JA: 分離エンジン上で緊急回復トランザクションを実行する前にスキーマおよびマイグレーションを確実に適用する。
    """
    import database as db_mod
    import models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(db_mod.Base.metadata.create_all)
        await db_mod._run_migrations(conn)


async def execute_admin_recovery(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    options: RecoveryOptions,
    data_dir: Path,
    db_path: Optional[Path] = None,
    log_dir: Optional[Path] = None,
    ensure_schema_engine: Optional[AsyncEngine] = None,
) -> RecoveryResult:
    """
    EN: Execute administrator password/MFA/Passkey/lockout emergency recovery atomically and audit the operation.
    JA: 管理者のパスワード・MFA・Passkey・ロックアウト緊急回復をトランザクションで原子的に実行し監査記録を残す。
    """
    from core.security import hash_password
    from models import LoginLockout, User, UserPasskey

    from services import audit_service, permission_service, session_registry, session_service, user_service

    target_username = (options.username or "admin").strip()
    if not target_username:
        raise RecoveryValidationError("Target username must not be empty.")
    if options.temp_ttl_minutes <= 0:
        raise RecoveryValidationError("Temporary password TTL minutes must be positive.")

    if options.no_password_reset and options.generate_temp_password:
        raise RecoveryValidationError("Cannot combine --no-password-reset with --generate-password.")
    if options.no_password_reset and options.new_password is not None:
        raise RecoveryValidationError("Cannot specify a password with --no-password-reset.")
    if options.new_password is not None:
        if err_key := user_service.validate_password_strength(options.new_password):
            raise RecoveryValidationError(f"New password failed security policy check ({err_key}).")
    elif not options.generate_temp_password and not options.no_password_reset:
        raise RecoveryValidationError("Either a new password, --generate-password, or --no-password-reset is required.")

    if ensure_schema_engine is not None:
        await ensure_recovery_schema(ensure_schema_engine)

    created_new_admin = False
    password_updated = False
    must_change = False
    temp_password_file: Optional[Path] = None
    expires_at: Optional[datetime] = None
    applied_actions: list[str] = []

    async with session_factory() as db:
        user = (await db.execute(select(User).where(User.username == target_username))).scalar_one_or_none()
        if user is None:
            if not options.create_admin:
                raise RecoveryValidationError(
                    f"Administrator user '{target_username}' was not found. Re-run with --create-admin to create it."
                )
            if options.no_password_reset:
                raise RecoveryValidationError("Creating a new admin requires a password or --generate-password.")
            await permission_service.seed_initial_permissions(db)
            await permission_service.seed_system_roles(db)
            initial_secret = options.new_password if options.new_password is not None else _generate_temp_password()
            user = User(
                username=target_username,
                hashed_password=hash_password(initial_secret),
                display_name="管理者" if target_username == "admin" else target_username,
                role="admin",
                is_active=True,
                permission_level=1,
                must_change_password=False,
            )
            db.add(user)
            await db.flush()
            await permission_service.assign_admin_role_to_admin_users(db)
            await permission_service.seed_role_server_scopes(db)
            await permission_service.seed_server_permissions(db)
            await permission_service.seed_feature_permissions(db)
            created_new_admin = True
            applied_actions.append("create_admin")
            if options.new_password is not None:
                password_updated = True
                must_change = bool(options.force_password_change)
                user.must_change_password = must_change
                user.recovery_password_expires_at = None
                applied_actions.append("set_password")
            else:
                expires_at = _utcnow() + timedelta(minutes=int(options.temp_ttl_minutes))
                must_change = True
                user.must_change_password = True
                user.recovery_password_expires_at = expires_at
                temp_password_file = write_recovery_password_file(data_dir, user.username, initial_secret, expires_at)
                password_updated = True
                applied_actions.append("generate_temp_password")
        else:
            if getattr(user, "role", "user") != "admin":
                raise RecoveryValidationError(
                    f"Refusing recovery for '{user.username}': account role is '{user.role}', expected 'admin'."
                )
            if not user.is_active and not options.reactivate:
                raise RecoveryValidationError(
                    f"Administrator account '{user.username}' is disabled. Pass --reactivate to re-enable it."
                )
            if not user.is_active and options.reactivate:
                user.is_active = True
                applied_actions.append("reactivate")

            if options.new_password is not None:
                user.hashed_password = hash_password(options.new_password)
                must_change = bool(options.force_password_change)
                user.must_change_password = must_change
                user.recovery_password_expires_at = None
                password_updated = True
                applied_actions.append("set_password")
                remove_recovery_password_files(data_dir, remove_initial=(not must_change))
            elif options.generate_temp_password:
                temp_pw = _generate_temp_password()
                expires_at = _utcnow() + timedelta(minutes=int(options.temp_ttl_minutes))
                user.hashed_password = hash_password(temp_pw)
                must_change = True
                user.must_change_password = True
                user.recovery_password_expires_at = expires_at
                temp_password_file = write_recovery_password_file(data_dir, user.username, temp_pw, expires_at)
                password_updated = True
                applied_actions.append("generate_temp_password")
            else:
                must_change = bool(getattr(user, "must_change_password", False))

        lockout_res = await db.execute(delete(LoginLockout).where(LoginLockout.username == user.username))
        cleared_lockouts = int(lockout_res.rowcount or 0)
        applied_actions.append("clear_lockouts")

        existing_sessions = int(
            (
                await db.execute(
                    select(func.count()).select_from(session_registry.UserSession).where(
                        session_registry.UserSession.user_id == user.id
                    )
                )
            ).scalar_one()
            or 0
        )
        await session_service.invalidate_user_sessions(db, user)
        await session_registry.revoke_all_sessions(db, user.id)
        applied_actions.append("revoke_sessions")

        mfa_reset = False
        if options.reset_mfa:
            user.mfa_enabled = False
            user.mfa_secret = ""
            user.mfa_recovery_codes_json = "[]"
            user.mfa_last_used_step = None
            mfa_reset = True
            applied_actions.append("reset_mfa")

        cleared_passkeys = 0
        if options.reset_passkeys:
            pk_res = await db.execute(delete(UserPasskey).where(UserPasskey.user_id == user.id))
            cleared_passkeys = int(pk_res.rowcount or 0)
            applied_actions.append("reset_passkeys")

        reactivated = "reactivate" in applied_actions
        audit_payload = {
            "method": options.method,
            "actions": applied_actions,
            "actor_os_user": options.actor_os_user,
            "must_change_password": must_change,
            "cleared_lockouts": cleared_lockouts,
            "revoked_sessions": existing_sessions,
            "cleared_passkeys": cleared_passkeys,
        }
        entry = audit_service.record(
            db,
            audit_service.AuditAction.ADMIN_EMERGENCY_RECOVERY,
            actor=user,
            target=user.username,
            detail=audit_payload,
            ip_address="local-host",
        )
        # EN: Keep AuditLog linked cleanly while indicating host-initiated recovery when executed via CLI/trigger.
        # JA: CLI / トリガー経由のホスト操作である旨と対象ユーザー記録を保持したままトランザクションを確定する。
        await db.flush()
        log_line = audit_service._format_audit_log_line(
            action=entry.action,
            actor=user,
            target=entry.target,
            ip_address=entry.ip_address,
            server_id=None,
            detail=entry.detail,
        )
        await db.commit()

    if db_path is not None:
        enforce_sqlite_0600(db_path)
    _append_audit_file_line(log_dir, log_line)

    return RecoveryResult(
        username=user.username,
        created_new_admin=created_new_admin,
        password_updated=password_updated,
        must_change_password=must_change,
        temp_password_file=temp_password_file,
        expires_at=expires_at,
        cleared_lockouts=cleared_lockouts,
        revoked_sessions=existing_sessions,
        mfa_reset=mfa_reset,
        cleared_passkeys=cleared_passkeys,
        reactivated=reactivated,
        actions=applied_actions,
    )


def _parse_bool_token(raw: str, key: str) -> bool:
    norm = raw.strip().lower()
    if norm in ("1", "true", "yes", "on"):
        return True
    if norm in ("0", "false", "no", "off"):
        return False
    raise RecoveryValidationError(f"Invalid boolean value for '{key}' in trigger file: {raw!r}")


def parse_trigger_file_content(raw: str) -> dict[str, Any]:
    """
    EN: Parse one-shot RESET_ADMIN_REQUEST key=value directives, rejecting plaintext passwords or unknown keys.
    JA: ワンショットトリガー RESET_ADMIN_REQUEST の key=value 設定を解析し、平文パスワード指定や不明キーを拒否する。
    """
    parsed: dict[str, Any] = {
        "username": "admin",
        "reset_mfa": False,
        "reset_passkeys": False,
        "reactivate": False,
        "create_admin": False,
        "no_password_reset": False,
        "ttl_minutes": int(getattr(settings, "ADMIN_RECOVERY_TEMP_PASSWORD_TTL_MINUTES", DEFAULT_RECOVERY_TTL_MINUTES)),
    }
    for lineno, line in enumerate(raw.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if "=" not in stripped:
            raise RecoveryValidationError(f"Invalid syntax on line {lineno} of {TRIGGER_FILENAME}: expected key=value.")
        key, val = stripped.split("=", 1)
        key_clean = key.strip().lower()
        val_clean = val.strip()
        if key_clean in ("password", "new_password", "pass"):
            raise RecoveryValidationError(
                f"Plaintext '{key_clean}=' directives are forbidden inside {TRIGGER_FILENAME} for security reasons."
            )
        if key_clean not in ALLOWED_TRIGGER_KEYS:
            raise RecoveryValidationError(f"Unsupported directive '{key_clean}' in {TRIGGER_FILENAME}.")
        if key_clean == "username":
            if not val_clean:
                raise RecoveryValidationError("Trigger file 'username=' cannot be empty.")
            parsed["username"] = val_clean
        elif key_clean == "ttl_minutes":
            try:
                ttl = int(val_clean)
            except ValueError as exc:
                raise RecoveryValidationError(f"Invalid 'ttl_minutes' in {TRIGGER_FILENAME}: {val_clean!r}") from exc
            if ttl <= 0:
                raise RecoveryValidationError("Trigger file 'ttl_minutes' must be greater than 0.")
            parsed["ttl_minutes"] = ttl
        else:
            parsed[key_clean] = _parse_bool_token(val_clean, key_clean)
    return parsed


def _read_regular_file_no_follow(path: Path, max_bytes: int) -> str:
    """
    EN: Open and read a regular file without following symlinks and enforcing an upper byte bound.
    JA: シンボリックリンク追従を禁止しサイズ上限を強制したうえで通常ファイルの内容を UTF-8 として読み取る。
    """
    if path.is_symlink():
        raise RecoveryValidationError(f"Refusing symlink trigger file: {path}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise RecoveryValidationError(f"Trigger path is not a regular file: {path}")
        if st.st_size > max_bytes:
            raise RecoveryValidationError(f"Trigger file {path} exceeds {max_bytes} bytes limit.")
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = os.read(fd, 4096)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise RecoveryValidationError(f"Trigger file {path} exceeds {max_bytes} bytes limit.")
            chunks.append(chunk)
        return b"".join(chunks).decode("utf-8-sig")
    finally:
        os.close(fd)


async def consume_startup_recovery_trigger_if_present(
    data_dir: Optional[Path] = None,
    session_factory: Optional[async_sessionmaker[AsyncSession]] = None,
    db_path: Optional[Path] = None,
) -> Optional[RecoveryResult]:
    """
    EN: Consume <DATA_DIR>/RESET_ADMIN_REQUEST once on startup, unlinking it before executing DB recovery.
    JA: 起動時に <DATA_DIR>/RESET_ADMIN_REQUEST を検知し、DB 更新前に必ず削除してから管理者緊急回復を 1 回だけ実行する。
    """
    if not bool(getattr(settings, "ADMIN_RECOVERY_TRIGGER_ENABLED", True)):
        return None

    target_data_dir = Path(data_dir) if data_dir is not None else Path(settings.DATA_DIR)
    trigger_path = target_data_dir / TRIGGER_FILENAME
    if not os.path.lexists(trigger_path):
        return None

    try:
        raw_content = _read_regular_file_no_follow(trigger_path, MAX_TRIGGER_BYTES)
    except (OSError, UnicodeDecodeError, RecoveryValidationError) as exc:
        logger.error("Ignored invalid startup admin recovery trigger %s: %s", trigger_path, str(exc))
        # EN: Remove non-symlink malformed files only when regular file unlink succeeds; never touch symlinks externally.
        # JA: シンボリックリンクでなく通常ファイルとして削除可能な破損トリガーのみ再起動ループ防止のため消費する。
        if not trigger_path.is_symlink() and trigger_path.is_file():
            try:
                trigger_path.unlink()
            except OSError:
                pass
        return None

    # EN: Delete the trigger file BEFORE any DB mutation so a read-only mount cannot trigger infinite boot resets.
    # JA: 読み取り専用マウント等で削除失敗した場合の起動毎無限リセットを防ぐため、DB 変更前に必ず unlink を完了させる。
    try:
        trigger_path.unlink()
    except OSError as exc:
        logger.error(
            "Failed to delete startup recovery trigger %s before DB update; aborting recovery: %s",
            trigger_path,
            str(exc),
        )
        return None

    try:
        directives = parse_trigger_file_content(raw_content)
    except RecoveryValidationError as exc:
        logger.error("Aborted startup admin recovery trigger (%s): %s", trigger_path, str(exc))
        return None

    if session_factory is None:
        import database as db_mod

        session_factory = db_mod.AsyncSessionLocal
        resolved_db_path = db_mod._resolve_sqlite_db_path()
    else:
        resolved_db_path = db_path

    no_pw_reset = bool(directives["no_password_reset"])
    options = RecoveryOptions(
        username=str(directives["username"]),
        generate_temp_password=not no_pw_reset,
        no_password_reset=no_pw_reset,
        force_password_change=not no_pw_reset,
        reset_mfa=bool(directives["reset_mfa"]),
        reset_passkeys=bool(directives["reset_passkeys"]),
        reactivate=bool(directives["reactivate"]),
        create_admin=bool(directives["create_admin"]),
        temp_ttl_minutes=int(directives["ttl_minutes"]),
        method="trigger_file",
        actor_os_user="startup_trigger",
    )

    try:
        result = await execute_admin_recovery(
            session_factory,
            options=options,
            data_dir=target_data_dir,
            db_path=resolved_db_path,
        )
    except RecoveryError as exc:
        logger.error("Startup admin recovery failed: %s", str(exc))
        return None
    if result.temp_password_file is not None and result.expires_at is not None:
        exp_iso = result.expires_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        logger.warning(
            "Startup admin recovery executed for '%s' (actions=%s). Temporary password written to %s (expires %s).",
            result.username,
            ",".join(result.actions),
            result.temp_password_file,
            exp_iso,
        )
    else:
        logger.warning(
            "Startup admin recovery executed for '%s' (actions=%s).",
            result.username,
            ",".join(result.actions),
        )
    return result
