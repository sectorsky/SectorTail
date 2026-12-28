# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Application-wide logging configuration with category separation, sensitive data masking, and automatic zip archiving.
JA: 責務別ディレクトリ分割、機密情報自動マスク、および自動zip圧縮アーカイブを備えた共通ロギング設定。
"""

from __future__ import annotations

import logging
import os
import re
import shutil
import sys
import time
import zipfile
from datetime import date, datetime, timedelta
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Optional, Union

try:
    from . import config as _config_mod
except ImportError:
    from core import config as _config_mod  # type: ignore[no-redef]

LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
MASK_TOKEN = "***MASKED***"

LOG_SUBDIRS: tuple[str, ...] = (
    "app",
    "client",
    "tasks",
    "audit",
    "instances",
    "server",
    "archive",
)

# (category_key, subdir, filename_prefix, delay_open)
CATEGORY_FILE_SPECS: tuple[tuple[str, str, str, bool], ...] = (
    ("app", "app", "api", False),
    ("client", "client", "frontend", True),
    ("tasks_automation", "tasks", "automation", True),
    ("tasks_backup", "tasks", "backup", True),
    ("audit", "audit", "operations", True),
)

# 5種類のログレベル対応 (大文字・小文字許容で正規化)
LOG_LEVEL_MAP: dict[str, int] = {
    "FATAL": logging.CRITICAL,
    "CRITICAL": logging.CRITICAL,
    "ERROR": logging.ERROR,
    "WARN": logging.WARNING,
    "WARNING": logging.WARNING,
    "INFO": logging.INFO,
    "DEBUG": logging.DEBUG,
}

# 機密キー名フラグメント (小文字・大文字不問)
_SENSITIVE_KEY_FRAGMENT = (
    r"(?:password|passwd|pwd|secret|token|authorization|cookie"
    r"|api[-_]?key|access[-_]?key|private[-_]?key|client[-_]?secret"
    r"|credential|totp)"
)

# 1) JSON / Python dict のクォート付きキー + クォート付き文字列値
_RE_JSON_QUOTED_VAL = re.compile(
    rf'(["\'])([^"\']*?{_SENSITIVE_KEY_FRAGMENT}[^"\']*?)\1(\s*:\s*)(["\'])(?!\*\*\*MASKED\*\*\*\4)(?:\\.|(?!\4).)+\4',
    re.IGNORECASE,
)
# 2) JSON / Python dict のクォート付きキー + 非クォートスカラー値 (数値等、null/bool除外)
_RE_JSON_SCALAR_VAL = re.compile(
    rf'(["\'])([^"\']*?{_SENSITIVE_KEY_FRAGMENT}[^"\']*?)\1(\s*:\s*)(?!(?:null|None|true|false|True|False)\b)(?!["\'\[\{{])(?!\*\*\*MASKED\*\*\*)([^\s,\}}\]]+)',
    re.IGNORECASE,
)
# 3) Bearer / Basic スキーム付きトークン
_RE_AUTH_SCHEME = re.compile(
    r"\b(Bearer|Basic)(\s+)(?!\*\*\*MASKED\*\*\*\b)([A-Za-z0-9\-._~+/|:=]+)",
    re.IGNORECASE,
)
# 4) HTTP ヘッダ形式の Cookie / Set-Cookie (セミコロンや空白を含む行全体)
_RE_COOKIE_HEADER = re.compile(
    r"\b((?:set-)?cookie\s*:\s*)(?!\s)(?!\*\*\*MASKED\*\*\*)([^\r\n\"'}\]]+)",
    re.IGNORECASE,
)
# 5) HTTP ヘッダ形式の Authorization / Proxy-Authorization
_RE_AUTH_HEADER = re.compile(
    r"\b((?:proxy-)?authorization\s*:\s*)(?!\s)(?!(?:Bearer|Basic)\s+\*\*\*MASKED\*\*\*)(?!\*\*\*MASKED\*\*\*)([^\r\n\"',;}\]]+)",
    re.IGNORECASE,
)
# 6) URL クエリ文字列 (?token=xxx&password=yyy)
_RE_URL_QUERY = re.compile(
    rf"([?&][^=&\s\"']*?{_SENSITIVE_KEY_FRAGMENT}[^=&\s\"']*?=)(?!\*\*\*MASKED\*\*\*)([^&\s\"'#]+)",
    re.IGNORECASE,
)
# 7) URL 内の Basic 認証情報 (scheme://user:pass@host)
_RE_URL_USERINFO = re.compile(r"\b([a-zA-Z][a-zA-Z0-9+.-]*://[^/\s:@\"']+:)(?!\*\*\*MASKED\*\*\*)([^@\s/\"']+)(@)")
# 8) 平文 key=value / key: value (クォート付き値)
_RE_KV_QUOTED = re.compile(
    rf'\b([A-Za-z0-9_.-]*?{_SENSITIVE_KEY_FRAGMENT}[A-Za-z0-9_.-]*?\s*[:=]\s*)(["\'])(?!\*\*\*MASKED\*\*\*\2)(?:\\.|(?!\2).)+\2',
    re.IGNORECASE,
)
# 9) 平文 key=value / key: value (非クォート値)
_RE_KV_UNQUOTED = re.compile(
    rf"\b([A-Za-z0-9_.-]*?{_SENSITIVE_KEY_FRAGMENT}[A-Za-z0-9_.-]*?\s*[:=]\s*)(?!\s)(?!\*\*\*MASKED\*\*\*)(?!(?:Bearer|Basic)\s+\*\*\*MASKED\*\*\*)(?!(?:None|null|True|False|true|false)\b)([^\s\"',;}}\])&]+)",
    re.IGNORECASE,
)
# 10) 単体で出力された JWT 文字列 (eyJ...eyJ...sig) および Argon2 パスワードハッシュ
_RE_RAW_JWT = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
_RE_ARGON2_HASH = re.compile(r"\$argon2(?:id|i|d)\$[^\s\"',;}\])]+")

_RE_DATED_LOG = re.compile(r"^(?P<stem>.+?)_(?P<date>\d{4}-\d{2}-\d{2})\.log(?:\.\d+)?$")
_RE_UNDATED_LOG = re.compile(r"^(?P<stem>.+?)\.log(?:\.\d+)?$")
_RE_ARCHIVE_ZIP_DATE = re.compile(r"_(?P<date>\d{4}-\d{2}-\d{2})\.zip$")
_RE_SAFE_SERVER_ID = re.compile(r"[^A-Za-z0-9_.-]")

# Uvicorn / FastAPI の統合対象ロガー名
_UNIFIED_LOGGER_NAMES = (
    "uvicorn",
    "uvicorn.error",
    "uvicorn.access",
    "uvicorn.asgi",
    "fastapi",
)

# ファイル側 DEBUG 常時記録時に過剰な内部ポーリング/チャンク出力を防ぐサードパーティロガー
_NOISY_THIRD_PARTY_LOGGERS = (
    "aiosqlite",
    "asyncio",
    "watchfiles.main",
    "multipart.multipart",
    "python_multipart.multipart",
)

_LAST_ARCHIVE_RUN_BY_DIR: dict[str, str] = {}


def resolve_log_level(level: Union[str, int, None]) -> int:
    """
    EN: Resolve a log level representation (string name or integer) to standard logging constants.
    JA: ログレベル指定 (文字列または数値) を標準 logging レベル定数へ解決する。
    """
    if isinstance(level, int) and not isinstance(level, bool):
        if level in (logging.CRITICAL, logging.ERROR, logging.WARNING, logging.INFO, logging.DEBUG):
            return level
        return logging.INFO
    if isinstance(level, str):
        cleaned = level.strip().upper()
        if cleaned in LOG_LEVEL_MAP:
            return LOG_LEVEL_MAP[cleaned]
    return logging.INFO


def classify_logger_category(logger_name: Optional[str]) -> str:
    """
    EN: Map a logger name or namespace hierarchy to a destination log category.
    JA: ロガー名 (名前空間階層) から出力先カテゴリ識別子を判定する。
    """
    name = (logger_name or "").strip()
    if not name:
        return "app"
    if name == "client" or name.startswith("client."):
        return "client"
    if name == "audit" or name.startswith("audit."):
        return "audit"
    if (
        name == "tasks.backup"
        or name.startswith("tasks.backup.")
        or name.startswith(("services.backup", "backend.services.backup"))
    ):
        return "tasks_backup"
    if (
        name in ("tasks.automation", "tasks.metrics", "tasks")
        or name.startswith(("tasks.automation.", "tasks.metrics.", "tasks."))
        or name.startswith(
            (
                "services.automation",
                "backend.services.automation",
                "services.metrics",
                "backend.services.metrics",
                "apscheduler",
            )
        )
    ):
        return "tasks_automation"
    return "app"


def _resolve_base_log_dir(log_dir: Optional[Union[str, Path]] = None) -> Path:
    raw = Path(_config_mod.settings.LOG_DIR if log_dir is None else log_dir)
    if not raw.is_absolute():
        raw = (_config_mod._PROJECT_ROOT / raw).resolve()
    return raw.resolve()


def ensure_log_directories(log_dir: Optional[Union[str, Path]] = None) -> Path:
    """
    EN: Safely initialize the complete set of category subdirectories under the base log directory.
    JA: <LOG_DIR> 配下の責務別サブディレクトリ一式を安全に自動生成する。
    """
    base_dir = _resolve_base_log_dir(log_dir)
    base_dir.mkdir(parents=True, exist_ok=True)
    for subdir in LOG_SUBDIRS:
        (base_dir / subdir).mkdir(parents=True, exist_ok=True)
    return base_dir


def get_category_log_path(
    category: str = "app",
    *,
    log_dir: Optional[Union[str, Path]] = None,
    date_str: Optional[str] = None,
) -> Path:
    """
    EN: Return the active daily log file path for a designated logging category.
    JA: 指定カテゴリの当日 (または指定日) ログファイルパスを返す。
    """
    base_dir = _resolve_base_log_dir(log_dir)
    day = date_str or datetime.now().strftime("%Y-%m-%d")
    for cat_key, subdir, prefix, _ in CATEGORY_FILE_SPECS:
        if cat_key == category:
            return base_dir / subdir / f"{prefix}_{day}.log"
    return base_dir / "app" / f"api_{day}.log"


def get_instance_log_path(
    server_id: str,
    *,
    log_dir: Optional[Union[str, Path]] = None,
) -> Path:
    """
    EN: Return the isolated log file path for a specific Minecraft server instance.
    JA: Minecraft サーバーインスタンス個別のログファイルパス (<LOG_DIR>/instances/<server_id>.log) を返す。
    """
    base_dir = _resolve_base_log_dir(log_dir)
    inst_dir = base_dir / "instances"
    try:
        inst_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    cleaned = _RE_SAFE_SERVER_ID.sub("_", str(server_id or "").strip()).strip("._")
    safe_id = cleaned or "unknown"
    return inst_dir / f"{safe_id}.log"


def mask_sensitive_text(text: str) -> str:
    """
    EN: Replace sensitive credentials, tokens, hashes, and secrets in text with the masked placeholder.
    JA: 文字列内に含まれる機密情報 (パスワード、トークン、秘密鍵等) を ***MASKED*** へ置換する。
    """
    if not text:
        return text
    masked = _RE_JSON_QUOTED_VAL.sub(rf"\1\2\1\3\4{MASK_TOKEN}\4", text)
    masked = _RE_JSON_SCALAR_VAL.sub(rf"\1\2\1\3{MASK_TOKEN}", masked)
    masked = _RE_AUTH_SCHEME.sub(rf"\1\2{MASK_TOKEN}", masked)
    masked = _RE_COOKIE_HEADER.sub(rf"\g<1>{MASK_TOKEN}", masked)
    masked = _RE_AUTH_HEADER.sub(rf"\g<1>{MASK_TOKEN}", masked)
    masked = _RE_URL_QUERY.sub(rf"\g<1>{MASK_TOKEN}", masked)
    masked = _RE_URL_USERINFO.sub(rf"\g<1>{MASK_TOKEN}\3", masked)
    masked = _RE_KV_QUOTED.sub(rf"\1\2{MASK_TOKEN}\2", masked)
    masked = _RE_KV_UNQUOTED.sub(rf"\g<1>{MASK_TOKEN}", masked)
    masked = _RE_RAW_JWT.sub(MASK_TOKEN, masked)
    masked = _RE_ARGON2_HASH.sub(MASK_TOKEN, masked)
    return masked


_RE_TRANSFER_PATH = re.compile(r"/api/(?:v1/)?(?:import/sessions|files/[^/?]+/uploads)/[^/?]+/(?:batch|compare|chunks)(?:\?|$)")


class SensitiveDataFilter(logging.Filter):
    """
    EN: Logging filter that sanitizes sensitive secrets within log records prior to emission.
    JA: ログレコード内の機密情報を ***MASKED*** にサニタイズするフィルター。
    """

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
            record.msg = mask_sensitive_text(rendered)
            record.args = ()
        except Exception:  # noqa: BLE001
            if isinstance(record.msg, str):
                record.msg = mask_sensitive_text(record.msg)
        if record.exc_text:
            record.exc_text = mask_sensitive_text(record.exc_text)
        return True


class CategoryFilter(logging.Filter):
    """
    EN: Logging filter that only passes log records belonging to a specific logger category.
    JA: ロガー名前空間に基づき対象カテゴリのレコードのみを通過させるフィルター。
    """

    def __init__(self, category: str) -> None:
        super().__init__()
        self.category = category

    def filter(self, record: logging.LogRecord) -> bool:
        return classify_logger_category(record.name) == self.category


class TransferAccessFilter(logging.Filter):
    """
    EN: Leaves out access lines of received parts of an upload. There can be tens of thousands, they hide everything
        else, and writing each of them makes all requests wait while the disk is busy with the upload itself.
        Failed requests are still logged.
    JA: アップロードの一部を受け取っただけのアクセス記録を除く。数万行になってほかの記録を埋もれさせるうえ、ディスクが
        アップロードの書き込みで混んでいる間は、1 行書くたびにすべてのリクエストを待たせるため。
        失敗したリクエストは今までどおり記録する。
    """

    def filter(self, record: logging.LogRecord) -> bool:
        if not isinstance(record.args, tuple) or len(record.args) != 5:
            return True
        _client, method, path, _version, status = record.args
        return not (method == "PUT" and status == 200 and _RE_TRANSFER_PATH.match(str(path)))


class MaskingFormatter(logging.Formatter):
    """
    EN: Formatter applying sensitive data masking to formatted messages and exception stack traces.
    JA: 例外スタックトレースを含む最終フォーマット済み文字列にも機密マスクを適用するフォーマッタ。
    """

    def format(self, record: logging.LogRecord) -> str:
        formatted = super().format(record)
        return mask_sensitive_text(formatted)


def _collect_open_handler_paths() -> set[Path]:
    """
    EN: Collect resolved filesystem paths of all currently open FileHandlers to prevent archiving collisions.
    JA: 現在オープンされている全 FileHandler の実パス集合を返す (圧縮除外用)。
    """
    open_paths: set[Path] = set()
    root = logging.getLogger()
    loggers: list[logging.Logger] = [root]
    for candidate in list(logging.Logger.manager.loggerDict.values()):
        if isinstance(candidate, logging.Logger):
            loggers.append(candidate)
    for lg in loggers:
        for handler in list(lg.handlers):
            if isinstance(handler, logging.FileHandler) and handler.stream is not None:
                try:
                    open_paths.add(Path(handler.baseFilename).resolve())
                except OSError:
                    continue
    return open_paths


def _append_file_to_zip(zip_path: Path, src_file: Path, arcname: str) -> bool:
    """
    EN: Safely append a single log file into a zip archive and delete the original source file.
    JA: 単一ログファイルを zip アーカイブへ安全に追記し、元ファイルを削除する。
    """
    try:
        zip_path.parent.mkdir(parents=True, exist_ok=True)
        src_size = src_file.stat().st_size
    except OSError:
        return False

    try:
        with open(src_file, "rb") as src_stream:
            already_stored = False
            target_arcname = arcname
            if zip_path.exists():
                try:
                    with zipfile.ZipFile(zip_path, mode="r") as existing_zf:
                        if arcname in existing_zf.namelist():
                            info = existing_zf.getinfo(arcname)
                            if info.file_size == src_size:
                                already_stored = True
                            else:
                                target_arcname = f"{arcname}.{int(time.time())}"
                except (OSError, zipfile.BadZipFile):
                    # 破損 zip があった場合は新規作成で復旧できるよう退避名を割り当てる
                    zip_path = zip_path.with_name(f"{zip_path.stem}_{int(time.time())}.zip")

            if not already_stored:
                with zipfile.ZipFile(zip_path, mode="a", compression=zipfile.ZIP_DEFLATED) as zf:
                    with zf.open(target_arcname, mode="w") as dest_stream:
                        shutil.copyfileobj(src_stream, dest_stream, length=64 * 1024)
    except OSError:
        return False

    try:
        src_file.unlink()
        return True
    except OSError:
        # Windows で別プロセスが読み取りハンドルを保持していた場合は次回実行時に再削除する
        return False


def archive_and_cleanup_logs(
    log_dir: Optional[Union[str, Path]] = None,
    retention_days: Optional[int] = None,
    *,
    today_str: Optional[str] = None,
) -> dict[str, int]:
    """
    EN: Compress historical logs from previous days into monthly zip archives and purge expired files.
    JA: 前日以前の過去ログを zip 圧縮して archive/YYYY-MM/ 配下へ移動し、期限切れ zip を削除する。
    """
    base_dir = _resolve_base_log_dir(log_dir)
    effective_retention = (
        _config_mod.settings.LOG_RETENTION_DAYS if retention_days is None else max(0, int(retention_days))
    )
    resolved_today_str = today_str or datetime.now().strftime("%Y-%m-%d")
    try:
        today_date = date.fromisoformat(resolved_today_str)
    except ValueError:
        today_date = datetime.now().date()
        resolved_today_str = today_date.isoformat()

    archive_root = base_dir / "archive"
    try:
        archive_root.mkdir(parents=True, exist_ok=True)
    except OSError:
        return {"archived_files": 0, "deleted_archives": 0}

    active_open_paths = _collect_open_handler_paths()
    now_ts = time.time()
    stale_undated_cutoff = now_ts - (2 * 86400)
    archived_count = 0
    deleted_count = 0

    # 1) 各サブディレクトリおよびルート直下の過去 .log を走査・圧縮
    scan_targets: list[tuple[str, Path, bool]] = [
        ("app", base_dir / "app", True),
        ("client", base_dir / "client", True),
        ("tasks", base_dir / "tasks", True),
        ("audit", base_dir / "audit", True),
        ("instances", base_dir / "instances", False),  # 日付なし <server_id>.log は稼働インスタンス用に保持
        ("server", base_dir / "server", False),  # 日付なし nextjs.log は稼働 Next.js 用に保持
        ("app", base_dir, True),  # 旧構成のルート直下ログも2日経過時に自動回収
    ]

    for archive_prefix, folder, allow_stale_undated in scan_targets:
        try:
            if not folder.is_dir() or folder.is_symlink():
                continue
            entries = sorted(folder.iterdir(), key=lambda p: p.name)
        except OSError:
            continue

        for entry in entries:
            try:
                if entry.is_symlink() or not entry.is_file():
                    continue
                resolved_entry = entry.resolve()
                if resolved_entry in active_open_paths:
                    continue
            except OSError:
                continue

            dated_match = _RE_DATED_LOG.fullmatch(entry.name)
            target_date_str: Optional[str] = None
            if dated_match:
                candidate_date_str = dated_match.group("date")
                try:
                    file_date = date.fromisoformat(candidate_date_str)
                except ValueError:
                    file_date = None
                if file_date is not None and file_date < today_date:
                    target_date_str = candidate_date_str
            elif allow_stale_undated and _RE_UNDATED_LOG.fullmatch(entry.name):
                try:
                    st = entry.stat()
                except OSError:
                    continue
                mtime_date = datetime.fromtimestamp(st.st_mtime).date()
                if st.st_mtime <= stale_undated_cutoff and mtime_date < today_date:
                    target_date_str = mtime_date.isoformat()

            if not target_date_str:
                continue

            month_str = target_date_str[:7]
            zip_path = archive_root / month_str / f"{archive_prefix}_{target_date_str}.zip"
            if _append_file_to_zip(zip_path, entry, entry.name):
                archived_count += 1

    # 2) LOG_RETENTION_DAYS を超過した zip アーカイブを自動削除
    if effective_retention > 0:
        cutoff_date = today_date - timedelta(days=effective_retention)
        cutoff_mtime = now_ts - (effective_retention * 86400)
        try:
            month_dirs = sorted(archive_root.iterdir(), key=lambda p: p.name)
        except OSError:
            month_dirs = []

        for month_dir in month_dirs:
            try:
                if month_dir.is_symlink():
                    continue
                if month_dir.is_file() and month_dir.suffix.lower() == ".zip":
                    zip_candidates = [month_dir]
                    is_subdir = False
                elif month_dir.is_dir():
                    zip_candidates = sorted(month_dir.iterdir(), key=lambda p: p.name)
                    is_subdir = True
                else:
                    continue
            except OSError:
                continue

            for zf_path in zip_candidates:
                try:
                    if zf_path.is_symlink() or not zf_path.is_file() or zf_path.suffix.lower() != ".zip":
                        continue
                    expired = False
                    m = _RE_ARCHIVE_ZIP_DATE.search(zf_path.name)
                    if m:
                        try:
                            zip_date = date.fromisoformat(m.group("date"))
                            expired = zip_date < cutoff_date
                        except ValueError:
                            expired = zf_path.stat().st_mtime < cutoff_mtime
                    else:
                        expired = zf_path.stat().st_mtime < cutoff_mtime

                    if expired:
                        zf_path.unlink(missing_ok=True)
                        deleted_count += 1
                except OSError:
                    continue

            if is_subdir:
                try:
                    if not any(month_dir.iterdir()):
                        month_dir.rmdir()
                except OSError:
                    pass

    return {"archived_files": archived_count, "deleted_archives": deleted_count}


class SafeRotatingFileHandler(RotatingFileHandler):
    """
    EN: Rotating file handler with file-size splitting, retention-based purge, and Windows lock resilience.
    JA: サイズ上限分割、保持日数削除、および Windows ロック耐性を備えたファイルハンドラ。
    """

    def __init__(
        self,
        filename: Union[str, Path],
        *,
        maxBytes: int = 10_485_760,
        backupCount: int = 30,
        retention_days: int = 14,
        encoding: str = "utf-8",
        delay: bool = False,
    ) -> None:
        self.retention_days = max(0, int(retention_days))
        self._rollover_retry_after: float = 0.0
        log_path = Path(filename)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        effective_max_bytes = max(0, int(maxBytes))
        effective_backups = max(1, int(backupCount)) if effective_max_bytes > 0 else 0
        super().__init__(
            filename=str(log_path),
            mode="a",
            maxBytes=effective_max_bytes,
            backupCount=effective_backups,
            encoding=encoding,
            delay=delay,
        )
        self._cleanup_expired_logs()

    def shouldRollover(self, record: logging.LogRecord) -> int:
        if self._rollover_retry_after > 0.0 and time.monotonic() < self._rollover_retry_after:
            return 0
        try:
            return super().shouldRollover(record)
        except OSError:
            return 0

    def doRollover(self) -> None:
        try:
            super().doRollover()
            self._rollover_retry_after = 0.0
        except OSError as exc:
            # Windows のファイルロック (PermissionError / WinError 32) 等が発生しても
            # アプリケーションを停止させず、ストリームを再オープンしてログ記録を継続する。
            self._rollover_retry_after = time.monotonic() + 5.0
            if self.stream is None:
                try:
                    self.stream = self._open()
                except OSError:
                    pass
            try:
                sys.stderr.write(f"[SectorTail Logging] Log rollover deferred due to OS error: {exc}\n")
            except OSError:
                pass
        finally:
            self._cleanup_expired_logs()

    def emit(self, record: logging.LogRecord) -> None:
        try:
            super().emit(record)
        except OSError:
            if self.stream is None:
                try:
                    self.stream = self._open()
                except OSError:
                    pass

    def _cleanup_expired_logs(self) -> None:
        """
        EN: Safely remove rotated log files that have exceeded the retention threshold.
        JA: LOG_RETENTION_DAYS を超過したローテーション済みログファイルを安全に削除する。
        """
        if self.retention_days <= 0:
            return
        cutoff = time.time() - (self.retention_days * 86400)
        base_path = Path(self.baseFilename)
        parent = base_path.parent
        prefix = f"{base_path.name}."
        try:
            if not parent.is_dir():
                return
            for candidate in parent.iterdir():
                if not candidate.name.startswith(prefix):
                    continue
                try:
                    if candidate.is_file() and candidate.stat().st_mtime < cutoff:
                        candidate.unlink(missing_ok=True)
                except OSError:
                    continue
        except OSError:
            return


class DailyCategoryFileHandler(SafeRotatingFileHandler):
    """
    EN: Date-partitioned rotating file handler with automatic daily rollover and zip compression triggers.
    JA: 日付別ファイル名 (<prefix>_YYYY-MM-DD.log) と日次自動 zip 圧縮トリガーを備えたハンドラ。
    """

    def __init__(
        self,
        *,
        log_root: Path,
        subdir: str,
        prefix: str,
        maxBytes: int = 10_485_760,
        backupCount: int = 30,
        retention_days: int = 14,
        encoding: str = "utf-8",
        delay: bool = False,
    ) -> None:
        self._log_root = log_root.resolve()
        self._target_dir = self._log_root / subdir
        self._prefix = prefix
        self._current_date = datetime.now().strftime("%Y-%m-%d")
        initial_file = self._target_dir / f"{self._prefix}_{self._current_date}.log"
        super().__init__(
            initial_file,
            maxBytes=maxBytes,
            backupCount=backupCount,
            retention_days=retention_days,
            encoding=encoding,
            delay=delay,
        )

    def _rotate_date_if_needed(self, record: logging.LogRecord) -> None:
        record_date = time.strftime("%Y-%m-%d", time.localtime(record.created))
        if record_date == self._current_date:
            return

        if self.stream is not None:
            try:
                self.flush()
                self.stream.close()
            except OSError:
                pass
            self.stream = None

        self._current_date = record_date
        self._rollover_retry_after = 0.0
        next_path = self._target_dir / f"{self._prefix}_{record_date}.log"
        try:
            next_path.parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        self.baseFilename = os.fspath(next_path.resolve())

        log_root_key = str(self._log_root)
        if _LAST_ARCHIVE_RUN_BY_DIR.get(log_root_key) != record_date:
            _LAST_ARCHIVE_RUN_BY_DIR[log_root_key] = record_date
            try:
                archive_and_cleanup_logs(
                    self._log_root,
                    retention_days=self.retention_days,
                    today_str=record_date,
                )
            except Exception:  # noqa: BLE001
                pass

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._rotate_date_if_needed(record)
        except OSError:
            pass
        super().emit(record)


def _logger_fatal(self: logging.Logger, msg: object, *args: object, **kwargs: Any) -> None:
    """
    EN: Helper method to log critical messages at FATAL (CRITICAL) severity.
    JA: FATAL (logging.CRITICAL) レベルでログ出力するヘルパーメソッド。
    """
    if self.isEnabledFor(logging.CRITICAL):
        self._log(logging.CRITICAL, msg, args, **kwargs)


class SectorTailLogger(logging.Logger):
    """
    EN: Extended Logger class providing first-class support for fatal() log calls.
    JA: fatal() メソッドを正式サポートする拡張 Logger クラス。
    """

    fatal = _logger_fatal


# 既存インスタンスおよび新規インスタンスの双方で logger.fatal(...) を利用可能にする
logging.Logger.fatal = _logger_fatal  # type: ignore[method-assign]
logging.setLoggerClass(SectorTailLogger)


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """
    EN: Retrieve a logger instance configured with fatal helper support.
    JA: FATAL ヘルパー対応のロガーを取得する。
    """
    return logging.getLogger(name)


def log_fatal(logger_or_msg: Any, *args: object, **kwargs: Any) -> None:
    """
    EN: Helper function to log fatal messages accepting either logger instance or raw message.
    JA: ロガーインスタンスまたは直接メッセージを受け取って FATAL ログを出力するヘルパー関数。
    """
    if isinstance(logger_or_msg, logging.Logger):
        target_logger = logger_or_msg
        if not args:
            return
        msg, rest = args[0], args[1:]
    else:
        target_logger = logging.getLogger("app.core")
        msg, rest = logger_or_msg, args
    kwargs.setdefault("stacklevel", 2)
    target_logger.critical(msg, *rest, **kwargs)


def fatal(msg: object, *args: object, **kwargs: Any) -> None:
    """
    EN: Helper function to log fatal messages directly to the default core application logger.
    JA: アプリケーション共通ロガーで FATAL (CRITICAL) ログを出力するヘルパー関数。
    """
    kwargs.setdefault("stacklevel", 2)
    logging.getLogger("app.core").critical(msg, *args, **kwargs)


def unify_uvicorn_loggers() -> None:
    """
    EN: Integrate Uvicorn and FastAPI framework loggers into the root logging configuration.
    JA: Uvicorn / FastAPI の標準ロガーをルートロガーのフォーマッタ・ハンドラへ統合する。
    """
    for name in _UNIFIED_LOGGER_NAMES:
        uv_logger = logging.getLogger(name)
        for handler in list(uv_logger.handlers):
            uv_logger.removeHandler(handler)
            if isinstance(handler, logging.FileHandler):
                handler.close()
        uv_logger.filters.clear()
        uv_logger.propagate = True
        uv_logger.setLevel(logging.NOTSET)
    logging.getLogger("uvicorn.access").addFilter(TransferAccessFilter())

    for noisy_name in _NOISY_THIRD_PARTY_LOGGERS:
        noisy_logger = logging.getLogger(noisy_name)
        if noisy_logger.level == logging.NOTSET:
            noisy_logger.setLevel(logging.WARNING)


def apply_runtime_log_settings(log_level: str, retention_days: int, max_bytes: int) -> None:
    """
    EN: Apply updated log settings to the live root logger handlers.
    JA: 更新後のログ設定を稼働中のルートハンドラへ即時反映する。
    """
    resolved_level = resolve_log_level(log_level)
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG if resolved_level == logging.DEBUG else logging.INFO)

    for handler in root_logger.handlers:
        if isinstance(handler, DailyCategoryFileHandler):
            handler.retention_days = retention_days
            handler.maxBytes = max_bytes
            handler.setLevel(logging.DEBUG if resolved_level == logging.DEBUG else logging.INFO)
        elif isinstance(handler, logging.StreamHandler):
            handler.setLevel(resolved_level)


def setup_logging(
    *,
    log_level: Optional[Union[str, int]] = None,
    log_dir: Optional[Union[str, Path]] = None,
    log_max_bytes: Optional[int] = None,
    log_retention_days: Optional[int] = None,
) -> None:
    """
    EN: Initialize console streaming, category-partitioned file handlers, and log archive management.
    JA: コンソール出力、責務別ファイルハンドラ、および過去ログ自動圧縮を初期化する。
    """
    cfg = _config_mod.settings
    console_level = resolve_log_level(cfg.LOG_LEVEL if log_level is None else log_level)
    resolved_dir = _resolve_base_log_dir(log_dir)
    max_bytes = cfg.LOG_MAX_BYTES if log_max_bytes is None else max(0, int(log_max_bytes))
    retention_days = cfg.LOG_RETENTION_DAYS if log_retention_days is None else max(0, int(log_retention_days))

    formatter = MaskingFormatter(LOG_FORMAT)
    sensitive_filter = SensitiveDataFilter()

    root_logger = logging.getLogger()
    for existing in list(root_logger.handlers):
        root_logger.removeHandler(existing)
        if isinstance(existing, logging.FileHandler):
            try:
                existing.close()
            except OSError:
                pass
    root_logger.filters.clear()
    # ファイル側には常に DEBUG 以上を記録するため、ルートロガーは DEBUG を通過させる
    root_logger.setLevel(logging.DEBUG)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(console_level)
    console_handler.setFormatter(formatter)
    console_handler.addFilter(sensitive_filter)
    root_logger.addHandler(console_handler)

    try:
        ensure_log_directories(resolved_dir)
        today_str = datetime.now().strftime("%Y-%m-%d")
        _LAST_ARCHIVE_RUN_BY_DIR[str(resolved_dir)] = today_str
        archive_and_cleanup_logs(
            resolved_dir,
            retention_days=retention_days,
            today_str=today_str,
        )
    except OSError as exc:
        logging.getLogger("app.logging").warning("Log directory initialization warning for %s: %s", resolved_dir, exc)

    backup_count = max(retention_days * 3, 20) if retention_days > 0 else 20
    for category_key, subdir, prefix, delay_open in CATEGORY_FILE_SPECS:
        try:
            file_handler = DailyCategoryFileHandler(
                log_root=resolved_dir,
                subdir=subdir,
                prefix=prefix,
                maxBytes=max_bytes,
                backupCount=backup_count,
                retention_days=retention_days,
                encoding="utf-8",
                delay=delay_open,
            )
            file_handler.setLevel(logging.DEBUG)
            file_handler.setFormatter(formatter)
            file_handler.addFilter(CategoryFilter(category_key))
            file_handler.addFilter(sensitive_filter)
            root_logger.addHandler(file_handler)
        except OSError as exc:
            logging.getLogger("app.logging").warning(
                "Category file logging disabled for %s/%s due to OS error: %s",
                subdir,
                prefix,
                exc,
            )

    unify_uvicorn_loggers()
