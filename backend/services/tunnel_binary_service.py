# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tunnel binary discovery, OS/arch compatibility inspection, and SHA-256 verified official release installer.
JA: 外部トンネルバイナリ検出・OS/アーキテクチャ適合判定・SHA-256 検証付き公式リリース導入サービス。
"""

from __future__ import annotations

import hashlib
import hmac
import os
import platform
import shutil
import stat
import tarfile
import zipfile
from pathlib import Path
from typing import Any, Callable, Optional

import httpx
from core.config import APP_VERSION, is_container_environment, settings
from core.logging import get_logger
from core.platform_utils import is_termux

from services.mod_download_guard import stream_mod_download, validate_mod_download_url
from services.path_safety import UnsafePathError, resolve_within, validate_archive_members

logger = get_logger(__name__)

PROVIDERS: tuple[str, ...] = ("playit", "cloudflared", "frpc")
_MAX_BINARY_DOWNLOAD_BYTES = 256 * 1024 * 1024
_USER_AGENT = f"SectorTail/{APP_VERSION}"

_PROVIDER_SPECS: dict[str, dict[str, str]] = {
    "playit": {
        "repo": "playit-cloud/playit-agent",
        "official_url": "https://playit.gg/download",
    },
    "cloudflared": {
        "repo": "cloudflare/cloudflared",
        "official_url": "https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/",
    },
    "frpc": {
        "repo": "fatedier/frp",
        "official_url": "https://github.com/fatedier/frp/releases",
    },
}


def get_tunnels_root() -> Path:
    """
    EN: Return the protected managed root directory for tunnel binaries and runtime state files.
    JA: トンネルバイナリおよびランタイム状態ファイルを保管する保護済みルートディレクトリを返す。
    """
    return Path(settings.DATA_DIR).resolve() / "tunnels"


def get_bin_dir() -> Path:
    """
    EN: Return and ensure the managed tunnel binary installation directory under data/tunnels/bin.
    JA: data/tunnels/bin 配下のマネージドトンネルバイナリ格納ディレクトリを作成・返却する。
    """
    bin_dir = resolve_within(get_tunnels_root(), "bin")
    bin_dir.mkdir(parents=True, exist_ok=True)
    return bin_dir


def detect_platform_info() -> dict[str, Any]:
    """
    EN: Inspect normalized OS, CPU architecture, container mode, and Termux environment traits.
    JA: 正規化済み OS・CPU アーキテクチャ・コンテナ有無・Termux 環境フラグを検出して返す。
    """
    sys_name = platform.system().lower()
    if sys_name.startswith("win"):
        norm_os = "windows"
    elif sys_name == "darwin":
        norm_os = "darwin"
    else:
        norm_os = "linux"

    machine = platform.machine().lower()
    if machine in {"x86_64", "amd64", "x64"}:
        norm_arch = "amd64"
    elif machine in {"aarch64", "arm64"}:
        norm_arch = "arm64"
    elif machine.startswith("arm"):
        norm_arch = "arm"
    else:
        norm_arch = machine or "unknown"

    return {
        "os": norm_os,
        "arch": norm_arch,
        "is_termux": is_termux(),
        "is_container": is_container_environment(),
    }


def _executable_name(provider: str, norm_os: str) -> str:
    return f"{provider}.exe" if norm_os == "windows" else provider


def _is_installable_on_platform(provider: str, plat: dict[str, Any]) -> tuple[bool, str]:
    if plat["arch"] not in {"amd64", "arm64"}:
        return False, "network.tunnels.note_unsupported_arch"
    if plat["is_termux"] and provider == "cloudflared":
        return False, "network.tunnels.note_termux_pkg"
    if plat["is_termux"]:
        return False, "network.tunnels.note_termux_pkg"
    return True, ""


def detect_binary(provider: str) -> dict[str, Any]:
    """
    EN: Detect whether a tunnel binary exists in host PATH or managed data/tunnels/bin directory.
    JA: ホスト PATH または data/tunnels/bin 配下からトンネルバイナリの導入状態を検出する。
    """
    if provider not in PROVIDERS:
        raise ValueError("i18n:api.network.invalid_provider")

    plat = detect_platform_info()
    exe_name = _executable_name(provider, plat["os"])
    installable, note = _is_installable_on_platform(provider, plat)
    official_url = _PROVIDER_SPECS[provider]["official_url"]

    sys_path = shutil.which(provider) or shutil.which(exe_name)
    if sys_path and Path(sys_path).is_file():
        return {
            "provider": provider,
            "installed": True,
            "source": "system_path",
            "path": sys_path,
            "installable": installable,
            "platform_note": note,
            "official_url": official_url,
        }

    managed_path = resolve_within(get_bin_dir(), exe_name)
    if managed_path.is_file():
        return {
            "provider": provider,
            "installed": True,
            "source": "managed",
            "path": str(managed_path),
            "installable": installable,
            "platform_note": note,
            "official_url": official_url,
        }

    return {
        "provider": provider,
        "installed": False,
        "source": "missing",
        "path": "",
        "installable": installable,
        "platform_note": note,
        "official_url": official_url,
    }


def list_binary_statuses() -> list[dict[str, Any]]:
    """
    EN: Return installation and platform availability metadata for all supported tunnel providers.
    JA: サポート対象となる全トンネルプロバイダのバイナリ検出状況と対応可否一覧を返す。
    """
    return [detect_binary(p) for p in PROVIDERS]


def verify_file_sha256(file_path: Path, expected_hex: str) -> bool:
    """
    EN: Compute SHA-256 of a downloaded file in streaming chunks and compare in constant time.
    JA: ダウンロード済みファイルの SHA-256 ダイジェストをチャンク計算し、定数時間比較で検証する。
    """
    clean_expected = str(expected_hex or "").strip().lower()
    if len(clean_expected) != 64:
        return False
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return hmac.compare_digest(h.hexdigest().lower(), clean_expected)


def _match_release_asset(provider: str, assets: list[dict[str, Any]], norm_os: str, norm_arch: str) -> dict[str, Any] | None:
    if provider == "playit":
        candidates = (
            [f"playit-{norm_os}-{norm_arch}", f"playit_{norm_os}_{norm_arch}"]
            if norm_os != "windows"
            else [f"playit-{norm_os}-x86_64.exe", "playit-windows-amd64.exe", "playit.exe"]
        )
        for asset in assets:
            name = str(asset.get("name") or "")
            low = name.lower()
            if any(c in low for c in candidates) and not low.endswith(".deb"):
                return asset
        for asset in assets:
            low = str(asset.get("name") or "").lower()
            if norm_os in low and (norm_arch in low or ("x86_64" in low and norm_arch == "amd64")) and not low.endswith(".deb"):
                return asset
        return None

    if provider == "cloudflared":
        ext = ".exe" if norm_os == "windows" else ""
        target = f"cloudflared-{norm_os}-{norm_arch}{ext}"
        for asset in assets:
            if str(asset.get("name") or "").lower() == target:
                return asset
        return None

    if provider == "frpc":
        ext = ".zip" if norm_os == "windows" else ".tar.gz"
        for asset in assets:
            low = str(asset.get("name") or "").lower()
            if f"_{norm_os}_{norm_arch}" in low and low.endswith(ext):
                return asset
        return None

    return None


def _extract_digest_from_asset(asset: dict[str, Any]) -> str:
    raw = str(asset.get("digest") or "").strip()
    if raw.lower().startswith("sha256:"):
        return raw.split(":", 1)[1].strip()
    if len(raw) == 64:
        return raw
    return ""


def _parse_checksums_text(text: str, filename: str) -> str:
    target = filename.strip()
    for line in text.splitlines():
        parts = line.strip().split()
        if len(parts) >= 2 and len(parts[0]) == 64:
            cand_name = parts[-1].lstrip("*").rsplit("/", 1)[-1]
            if cand_name == target:
                return parts[0].lower()
    return ""


async def _resolve_expected_sha256(
    asset: dict[str, Any],
    assets: list[dict[str, Any]],
    *,
    client: httpx.AsyncClient,
) -> str:
    direct = _extract_digest_from_asset(asset)
    if direct:
        return direct

    asset_name = str(asset.get("name") or "")
    for sibling in assets:
        sib_name = str(sibling.get("name") or "").lower()
        sib_url = str(sibling.get("browser_download_url") or "")
        if not sib_url:
            continue
        if (
            sib_name == f"{asset_name.lower()}.sha256"
            or "checksums" in sib_name
            or "sha256sum" in sib_name
        ):
            safe_url = await validate_mod_download_url(sib_url, resolve_dns=True)
            resp = await client.get(safe_url, headers={"User-Agent": _USER_AGENT})
            resp.raise_for_status()
            parsed = _parse_checksums_text(resp.text, asset_name)
            if parsed:
                return parsed
            tokens = resp.text.strip().split()
            if tokens and len(tokens[0]) == 64 and sib_name.endswith(".sha256"):
                return tokens[0].lower()
    return ""


def _extract_frpc_from_archive(archive_path: Path, dest_binary: Path, exe_name: str) -> None:
    if archive_path.name.lower().endswith(".zip"):
        with zipfile.ZipFile(archive_path, "r") as zf:
            infos = zf.infolist()
            validate_archive_members(archive_path.parent, [i.filename for i in infos])
            for info in infos:
                mode = (info.external_attr >> 16) & 0o170000
                if mode == stat.S_IFLNK:
                    raise ValueError("i18n:api.network.binary_checksum_mismatch")
                if info.filename.replace("\\", "/").rsplit("/", 1)[-1].lower() == exe_name.lower():
                    if info.file_size > _MAX_BINARY_DOWNLOAD_BYTES:
                        raise ValueError("i18n:api.network.binary_download_failed")
                    tmp_out = dest_binary.with_name(f".{dest_binary.name}.extract")
                    tmp_out.write_bytes(zf.read(info.filename))
                    os.replace(tmp_out, dest_binary)
                    return
        raise ValueError("i18n:api.network.binary_not_found")

    with tarfile.open(archive_path, "r:gz") as tf:
        members = tf.getmembers()
        validate_archive_members(archive_path.parent, [m.name for m in members])
        for member in members:
            if member.issym() or member.islnk():
                raise ValueError("i18n:api.network.binary_checksum_mismatch")
            if member.isfile() and member.name.replace("\\", "/").rsplit("/", 1)[-1].lower() == exe_name.lower():
                if member.size > _MAX_BINARY_DOWNLOAD_BYTES:
                    raise ValueError("i18n:api.network.binary_download_failed")
                src_f = tf.extractfile(member)
                if src_f is None:
                    break
                with src_f:
                    tmp_out = dest_binary.with_name(f".{dest_binary.name}.extract")
                    with open(tmp_out, "wb") as out_f:
                        shutil.copyfileobj(src_f, out_f)
                os.replace(tmp_out, dest_binary)
                return
    raise ValueError("i18n:api.network.binary_not_found")


async def install_provider_binary(
    provider: str,
    *,
    client_factory: Optional[Callable[..., httpx.AsyncClient]] = None,
) -> dict[str, Any]:
    """
    EN: Download official GitHub release binary for provider, enforce SHA-256 verification, and install to data/tunnels/bin.
    JA: 公式 GitHub Releases からトンネルバイナリを取得し SHA-256 検証に合格した場合のみ data/tunnels/bin へ導入する。
    """
    if provider not in PROVIDERS:
        raise ValueError("i18n:api.network.invalid_provider")

    plat = detect_platform_info()
    installable, _note = _is_installable_on_platform(provider, plat)
    if not installable:
        raise ValueError("i18n:api.network.binary_platform_unsupported")

    repo = _PROVIDER_SPECS[provider]["repo"]
    release_api = f"https://api.github.com/repos/{repo}/releases/latest"

    def _client_ctx() -> httpx.AsyncClient:
        if client_factory is not None:
            return client_factory(timeout=20.0)
        return httpx.AsyncClient(timeout=20.0)

    async with _client_ctx() as client:
        rel_resp = await client.get(
            release_api,
            headers={"Accept": "application/vnd.github+json", "User-Agent": _USER_AGENT},
        )
        rel_resp.raise_for_status()
        release = rel_resp.json()
        assets = release.get("assets") or []
        asset = _match_release_asset(provider, assets, plat["os"], plat["arch"])
        if not asset or not asset.get("browser_download_url"):
            raise ValueError("i18n:api.network.binary_platform_unsupported")

        expected_sha256 = await _resolve_expected_sha256(asset, assets, client=client)
        if not expected_sha256:
            raise ValueError("i18n:api.network.binary_checksum_mismatch")

        safe_dl_url = await validate_mod_download_url(str(asset["browser_download_url"]), resolve_dns=True)

    bin_dir = get_bin_dir()
    exe_name = _executable_name(provider, plat["os"])
    dest_path = resolve_within(bin_dir, exe_name)
    asset_name = os.path.basename(str(asset.get("name") or exe_name))
    try:
        part_path = resolve_within(bin_dir, f".{asset_name}.part")
    except UnsafePathError as exc:
        raise ValueError("i18n:api.network.binary_download_failed") from exc

    try:
        await stream_mod_download(
            safe_dl_url,
            part_path,
            max_bytes=_MAX_BINARY_DOWNLOAD_BYTES,
            client_factory=client_factory,
        )
        if not verify_file_sha256(part_path, expected_sha256):
            raise ValueError("i18n:api.network.binary_checksum_mismatch")

        if provider == "frpc":
            _extract_frpc_from_archive(part_path, dest_path, exe_name)
            part_path.unlink(missing_ok=True)
        else:
            os.replace(part_path, dest_path)

        if plat["os"] != "windows":
            os.chmod(dest_path, 0o755)
    finally:
        if part_path.exists():
            part_path.unlink(missing_ok=True)

    return detect_binary(provider)
