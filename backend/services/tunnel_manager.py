# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Encrypted config store and cross-platform subprocess lifecycle manager for playit.gg, cloudflared, and frpc tunnels.
JA: playit.gg・cloudflared・frpc 外部トンネルの暗号化設定管理およびクロスプラットフォームサブプロセス制御サービス。
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Optional

import database
from core.crypto import decrypt_dict, encrypt_dict
from core.logging import get_logger
from models import TunnelEndpoint
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services.path_safety import resolve_within
from services.tunnel_binary_service import PROVIDERS, detect_binary, get_tunnels_root

logger = get_logger(__name__)

_SECRET_KEYS: frozenset[str] = frozenset({"secret", "token", "auth_token"})
_UNSAFE_VALUE_RE = re.compile(r"[\r\n\x00]")
_TRYCLOUDFLARE_RE = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")
_PLAYIT_ADDR_RE = re.compile(r"([a-zA-Z0-9.-]+\.(?:joinmc\.link|at\.ply\.gg|ply\.gg)(?::\d+)?)")
_PLAYIT_CLAIM_RE = re.compile(r"(https://playit\.gg/claim/[A-Za-z0-9_-]+)")
_HOST_CLEAN_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,253}$")

_RUNNING_PROCS: dict[str, asyncio.subprocess.Process] = {}
_READER_TASKS: dict[str, asyncio.Task[Any]] = {}
_RUNTIME_FILES: dict[str, list[Path]] = {}


def _runtime_dir() -> Path:
    rdir = resolve_within(get_tunnels_root(), "runtime")
    rdir.mkdir(parents=True, exist_ok=True)
    return rdir


def _cleanup_runtime_files(endpoint_id: str) -> None:
    for p in _RUNTIME_FILES.pop(endpoint_id, []):
        try:
            if p.exists():
                p.unlink()
        except OSError:
            pass


def validate_tunnel_config(provider: str, raw_config: dict[str, Any]) -> dict[str, Any]:
    """
    EN: Validate and normalize provider-specific tunnel configuration fields, blocking control/newline injection.
    JA: トンネルプロバイダ別設定の型・範囲検証と制御文字・改行インジェクション遮断を行う。
    """
    if provider not in PROVIDERS:
        raise ValueError("i18n:api.network.invalid_provider")
    cleaned: dict[str, Any] = {}
    for k, v in (raw_config or {}).items():
        key = str(k).strip()
        if not key:
            continue
        if isinstance(v, str):
            val = v.strip()
            if _UNSAFE_VALUE_RE.search(val):
                raise ValueError("i18n:api.network.invalid_tunnel_config")
            cleaned[key] = val
        elif isinstance(v, (int, bool)) and not isinstance(v, float):
            cleaned[key] = v

    if provider == "frpc":
        srv_addr = str(cleaned.get("server_addr") or "")
        if srv_addr and not _HOST_CLEAN_RE.match(srv_addr):
            raise ValueError("i18n:api.network.invalid_tunnel_config")
        for pkey in ("server_port", "remote_port"):
            if pkey in cleaned and cleaned[pkey] not in ("", None):
                try:
                    pval = int(cleaned[pkey])
                except (TypeError, ValueError) as exc:
                    raise ValueError("i18n:api.network.invalid_tunnel_config") from exc
                if not (1 <= pval <= 65535):
                    raise ValueError("i18n:api.network.invalid_tunnel_config")
                cleaned[pkey] = pval

    if provider == "cloudflared" and cleaned.get("hostname"):
        host = str(cleaned["hostname"])
        if not _HOST_CLEAN_RE.match(host):
            raise ValueError("i18n:api.network.invalid_tunnel_config")

    return cleaned


def encrypt_tunnel_config(config: dict[str, Any]) -> str:
    """
    EN: Encrypt validated tunnel configuration dictionary via HKDF Fernet.
    JA: 検証済みトンネル設定辞書を HKDF Fernet で暗号化する。
    """
    return encrypt_dict(config)


def decrypt_tunnel_config(encrypted: str) -> dict[str, Any]:
    """
    EN: Decrypt stored tunnel configuration back into a dictionary for runtime execution.
    JA: DB 保存済みの暗号化トンネル設定を実行時用に復号する。
    """
    return decrypt_dict(encrypted)


def mask_tunnel_config(provider: str, config: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
    """
    EN: Strip secret keys from tunnel configuration and return (has_secret, sanitized_summary).
    JA: トンネル設定からシークレット値を除去し、(シークレット保持有無, 非機密サマリー辞書) を返す。
    """
    has_secret = any(bool(config.get(sk)) for sk in _SECRET_KEYS)
    summary: dict[str, Any] = {}
    for k, v in config.items():
        if k in _SECRET_KEYS:
            continue
        summary[k] = v
    if provider == "frpc":
        summary.setdefault("server_port", 7000)
    return has_secret, summary


def merge_tunnel_config(provider: str, existing_encrypted: str, incoming: dict[str, Any]) -> str:
    """
    EN: Merge updated configuration with existing encrypted secrets when secret fields are left blank.
    JA: 更新時にシークレット項目が空欄の場合は既存暗号化値を保持したまま設定をマージ暗号化する。
    """
    prev = decrypt_tunnel_config(existing_encrypted)
    validated = validate_tunnel_config(provider, incoming)
    merged = dict(prev)
    for k, v in validated.items():
        if k in _SECRET_KEYS and not v:
            continue
        merged[k] = v
    return encrypt_tunnel_config(merged)


def serialize_tunnel_endpoint(row: TunnelEndpoint) -> dict[str, Any]:
    """
    EN: Convert a TunnelEndpoint ORM row into an API-safe masked dictionary without secret fields.
    JA: TunnelEndpoint ORM 行をシークレット非公開の API レスポンス用辞書へシリアライズする。
    """
    cfg = decrypt_tunnel_config(row.config_encrypted or "")
    has_secret, summary = mask_tunnel_config(row.provider, cfg)
    return {
        "id": str(row.id),
        "name": row.name,
        "provider": row.provider,
        "target_type": row.target_type,
        "server_id": row.server_id,
        "protocol": row.protocol,
        "local_port": int(row.local_port),
        "enabled": bool(row.enabled),
        "auto_start": bool(row.auto_start),
        "has_secret": has_secret,
        "config_summary": summary,
        "public_address": row.public_address or "",
        "status": row.status or "stopped",
        "last_error": row.last_error or "",
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


def _write_secure_runtime_file(endpoint_id: str, suffix: str, content: str) -> Path:
    rdir = _runtime_dir()
    file_path = resolve_within(rdir, f"tunnel-{endpoint_id}-{suffix}")
    file_path.write_text(content, encoding="utf-8")
    if os.name != "nt":
        os.chmod(file_path, 0o600)
    _RUNTIME_FILES.setdefault(endpoint_id, []).append(file_path)
    return file_path


def _build_launch_spec(row: TunnelEndpoint, cfg: dict[str, Any], bin_path: str) -> tuple[list[str], str]:
    """
    EN: Construct argv list and initial known public address for playit, cloudflared, or frpc.
    JA: プロバイダ別の起動コマンド引数リストと事前確定可能な公開アドレス文字列を構築する。
    """
    eid = str(row.id)
    local_port = int(row.local_port)

    if row.provider == "playit":
        secret = str(cfg.get("secret") or "")
        if secret:
            secret_file = _write_secure_runtime_file(eid, "playit.secret", secret)
            return [bin_path, "--secret_path", str(secret_file), "-s"], row.public_address or ""
        return [bin_path, "--stdout"], row.public_address or ""

    if row.provider == "cloudflared":
        token = str(cfg.get("token") or "")
        hostname = str(cfg.get("hostname") or "")
        if token:
            tok_file = _write_secure_runtime_file(eid, "cf.token", token)
            public = f"https://{hostname}" if hostname and not hostname.startswith("http") else hostname
            return [bin_path, "tunnel", "--no-autoupdate", "run", "--token-file", str(tok_file)], public
        return [bin_path, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{local_port}"], ""

    if row.provider == "frpc":
        srv_addr = str(cfg.get("server_addr") or "")
        srv_port = int(cfg.get("server_port") or 7000)
        remote_port = int(cfg.get("remote_port") or local_port)
        auth_token = str(cfg.get("auth_token") or "")
        if not srv_addr:
            raise ValueError("i18n:api.network.invalid_tunnel_config")

        proto = "udp" if row.protocol == "udp" else "tcp"
        lines = [
            f'serverAddr = "{srv_addr}"',
            f"serverPort = {srv_port}",
        ]
        if auth_token:
            lines.extend(['auth.method = "token"', f'auth.token = "{auth_token}"'])

        if row.protocol == "both":
            for sub_p in ("tcp", "udp"):
                lines.extend(
                    [
                        "",
                        "[[proxies]]",
                        f'name = "st-{eid[:8]}-{sub_p}"',
                        f'type = "{sub_p}"',
                        'localIP = "127.0.0.1"',
                        f"localPort = {local_port}",
                        f"remotePort = {remote_port}",
                    ]
                )
        else:
            lines.extend(
                [
                    "",
                    "[[proxies]]",
                    f'name = "st-{eid[:8]}"',
                    f'type = "{proto}"',
                    'localIP = "127.0.0.1"',
                    f"localPort = {local_port}",
                    f"remotePort = {remote_port}",
                ]
            )
        toml_path = _write_secure_runtime_file(eid, "frpc.toml", "\n".join(lines) + "\n")
        return [bin_path, "-c", str(toml_path)], f"{srv_addr}:{remote_port}"

    raise ValueError("i18n:api.network.invalid_provider")


def _extract_public_address(provider: str, line: str) -> str:
    if provider == "cloudflared":
        m = _TRYCLOUDFLARE_RE.search(line)
        return m.group(0) if m else ""
    if provider == "playit":
        m = _PLAYIT_ADDR_RE.search(line)
        if m:
            return m.group(1)
        claim = _PLAYIT_CLAIM_RE.search(line)
        return claim.group(1) if claim else ""
    return ""


async def _update_endpoint_db(endpoint_id: str, **fields: Any) -> None:
    try:
        async with database.AsyncSessionLocal() as session:
            res = await session.execute(select(TunnelEndpoint).where(TunnelEndpoint.id == endpoint_id))
            row = res.scalar_one_or_none()
            if row is None:
                return
            for k, v in fields.items():
                setattr(row, k, v)
            await session.commit()
    except Exception as exc:  # noqa: BLE001
        logger.debug("Failed updating tunnel DB state for %s: %s", endpoint_id, exc)


async def _monitor_tunnel_output(endpoint_id: str, provider: str, proc: asyncio.subprocess.Process) -> None:
    try:
        if proc.stdout is not None:
            while True:
                raw_line = await proc.stdout.readline()
                if not raw_line:
                    break
                text = raw_line.decode("utf-8", errors="replace").strip()
                addr = _extract_public_address(provider, text)
                if addr:
                    await _update_endpoint_db(endpoint_id, public_address=addr)
        rc = await proc.wait()
        if _RUNNING_PROCS.get(endpoint_id) is proc:
            _RUNNING_PROCS.pop(endpoint_id, None)
            _cleanup_runtime_files(endpoint_id)
            if rc != 0:
                await _update_endpoint_db(
                    endpoint_id,
                    status="error",
                    last_error=f"Process exited with code {rc}",
                )
            else:
                await _update_endpoint_db(endpoint_id, status="stopped")
    except asyncio.CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.debug("Tunnel output monitor error for %s: %s", endpoint_id, exc)


def _subprocess_creation_kwargs() -> dict[str, Any]:
    if os.name == "nt":
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        return {"creationflags": flags}
    return {"start_new_session": True}


async def start_tunnel(endpoint_id: str, db: Optional[AsyncSession] = None) -> dict[str, Any]:
    """
    EN: Launch configured tunnel binary subprocess cleanly and persist live runtime status.
    JA: 設定済みトンネルエンドポイントの外部バイナリサブプロセスを起動し稼働状態を更新する。
    """
    async def _run(session: AsyncSession) -> dict[str, Any]:
        res = await session.execute(select(TunnelEndpoint).where(TunnelEndpoint.id == endpoint_id))
        row = res.scalar_one_or_none()
        if row is None:
            raise FileNotFoundError("i18n:api.network.tunnel_not_found")

        existing = _RUNNING_PROCS.get(str(row.id))
        if existing is not None and existing.returncode is None:
            return serialize_tunnel_endpoint(row)

        bin_info = detect_binary(row.provider)
        if not bin_info["installed"] or not bin_info["path"]:
            raise ValueError("i18n:api.network.binary_not_found")
        bin_path = bin_info["path"]
        if not Path(bin_path).is_file():
            resolved = shutil.which(bin_path)
            if not resolved:
                raise ValueError("i18n:api.network.binary_not_found")
            bin_path = resolved

        cfg = decrypt_tunnel_config(row.config_encrypted or "")
        argv, initial_public = _build_launch_spec(row, cfg, bin_path)

        try:
            proc = await asyncio.create_subprocess_exec(
                *argv,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                stdin=asyncio.subprocess.DEVNULL,
                **_subprocess_creation_kwargs(),
            )
        except OSError as exc:
            _cleanup_runtime_files(str(row.id))
            row.status = "error"
            row.last_error = str(exc)[:300]
            await session.commit()
            raise ValueError("i18n:api.network.tunnel_start_failed") from exc

        _RUNNING_PROCS[str(row.id)] = proc
        row.status = "running"
        row.last_error = ""
        if initial_public:
            row.public_address = initial_public
        await session.commit()
        await session.refresh(row)

        task = asyncio.create_task(_monitor_tunnel_output(str(row.id), row.provider, proc))
        _READER_TASKS[str(row.id)] = task
        return serialize_tunnel_endpoint(row)

    if db is not None:
        return await _run(db)
    async with database.AsyncSessionLocal() as session:
        return await _run(session)


async def stop_tunnel(endpoint_id: str, db: Optional[AsyncSession] = None) -> dict[str, Any] | None:
    """
    EN: Terminate running tunnel subprocess cleanly, remove transient secret files, and mark stopped.
    JA: 稼働中のトンネルサブプロセスを終了して一時機密ファイルを削除し、DB 状態を stopped に更新する。
    """
    proc = _RUNNING_PROCS.pop(endpoint_id, None)
    reader = _READER_TASKS.pop(endpoint_id, None)
    if reader is not None and not reader.done():
        reader.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await reader

    if proc is not None and proc.returncode is None:
        try:
            proc.terminate()
            await asyncio.wait_for(proc.wait(), timeout=3.0)
        except (asyncio.TimeoutError, ProcessLookupError):
            with contextlib.suppress(ProcessLookupError, OSError):
                proc.kill()
                await proc.wait()

    _cleanup_runtime_files(endpoint_id)

    async def _update(session: AsyncSession) -> dict[str, Any] | None:
        res = await session.execute(select(TunnelEndpoint).where(TunnelEndpoint.id == endpoint_id))
        row = res.scalar_one_or_none()
        if row is None:
            return None
        row.status = "stopped"
        row.last_error = ""
        await session.commit()
        await session.refresh(row)
        return serialize_tunnel_endpoint(row)

    if db is not None:
        return await _update(db)
    async with database.AsyncSessionLocal() as session:
        return await _update(session)


async def stop_tunnels_for_server(server_id: str, db: Optional[AsyncSession] = None) -> None:
    """
    EN: Stop all active tunnel endpoints linked to a deleted or stopped server instance.
    JA: 削除または停止対象のサーバーに紐付くアクティブなトンネルをすべて安全に停止する。
    """
    async def _list(session: AsyncSession) -> list[str]:
        res = await session.execute(select(TunnelEndpoint.id).where(TunnelEndpoint.server_id == server_id))
        return [str(x) for x in res.scalars().all()]

    if db is not None:
        ids = await _list(db)
    else:
        async with database.AsyncSessionLocal() as session:
            ids = await _list(session)
    for eid in ids:
        await stop_tunnel(eid, db=db)


async def auto_start_tunnels() -> None:
    """
    EN: Launch enabled auto-start tunnel endpoints asynchronously on backend startup.
    JA: バックエンド起動時に auto_start が有効なトンネルエンドポイントを非同期起動する。
    """
    try:
        async with database.AsyncSessionLocal() as session:
            res = await session.execute(
                select(TunnelEndpoint.id).where(
                    TunnelEndpoint.enabled.is_(True),
                    TunnelEndpoint.auto_start.is_(True),
                )
            )
            ids = [str(x) for x in res.scalars().all()]
        for eid in ids:
            try:
                await start_tunnel(eid)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Auto-start tunnel %s failed: %s", eid, exc)
    except Exception as exc:  # noqa: BLE001
        logger.debug("auto_start_tunnels skipped: %s", exc)


async def stop_all_tunnels() -> None:
    """
    EN: Gracefully terminate every active tunnel subprocess during backend shutdown.
    JA: バックエンド終了時に稼働中の全トンネルサブプロセスを確実に終了させる。
    """
    for eid in list(_RUNNING_PROCS.keys()):
        try:
            await stop_tunnel(eid)
        except Exception as exc:  # noqa: BLE001
            logger.debug("stop_all_tunnels warning for %s: %s", eid, exc)
