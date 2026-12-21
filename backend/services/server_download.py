# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Minecraft server distribution downloader fetching official, modded, and proxy server executables.
JA: 公式、Mod、およびプロキシサーバー実行ファイルを配布元から取得するダウンロードサービス。
"""

import asyncio
import ipaddress
import os
import platform
import re
import stat
import tempfile
import time
import xml.etree.ElementTree as ET
from typing import Any, Dict, Optional
from urllib.parse import urlencode, urljoin, urlparse

import database as _db_mod
import httpx
from core.config import settings
from core.logging import get_logger
from core.platform_utils import is_termux
from models import MinecraftServer

from services.java_manager import ensure_java
from services.neoforge_version import derive_mc_version as _neoforge_derive_mc_version

# NeoForge / Forge: ダウンロード・インストールの主要イベントを通知センター /
# 通知タブへ反映させるため、既存バックアップと同じ NotificationService を再利用する。
from services.notification_service import NotificationService
from services.path_safety import resolve_within, safe_extract_zip
from services.server_download_jobs import (
    DownloadTimeoutError,
    ThrottledSetupNotifier,
    cleanup_job_temp_files,
    ensure_active_job,
    get_active_job,
    register_subprocess,
    register_temp_path,
    release_active_job,
    stream_url_to_file_with_resilience,
    terminate_job_subprocesses,
    unregister_subprocess,
)
from services.task_manager import TaskManager
from services.webhook_guard import _check_host_literal_or_none, is_always_blocked_ip, validate_webhook_url

logger = get_logger(__name__)

# ──────────────────────────────────────────────────────────────────
# 1. サーバー種別 (Category) とサーバーアプリケーション (server_type) 定義
# ──────────────────────────────────────────────────────────────────
SERVER_CATEGORIES: tuple[str, ...] = (
    "official",
    "mod",
    "plugin",
    "proxy",
    "crossplay",
    "hybrid",
)

SERVER_TYPES_BY_CATEGORY: Dict[str, tuple[str, ...]] = {
    "official": ("vanilla", "bedrock"),
    "mod": ("forge", "neoforge", "fabric"),
    "plugin": ("paper", "purpur", "folia"),
    "proxy": (
        "velocity",
        "bungeecord",
        "waterdogpe",
        "viaproxy",
    ),
    "crossplay": (
        "geyser_standalone",
        "bedrock_connect",
        "mc_xbox_broadcast",
    ),
    "hybrid": ("youer",),
}

SERVER_TYPE_LABELS: Dict[str, str] = {
    "vanilla": "Java Vanilla",
    "bedrock": "Bedrock",
    "forge": "Forge",
    "neoforge": "NeoForge",
    "fabric": "Fabric",
    "paper": "Paper",
    "purpur": "Purpur",
    "folia": "Folia",
    "velocity": "Velocity",
    "bungeecord": "BungeeCord",
    "youer": "Youer",
    "geyser_standalone": "Geyser Standalone",
    "bedrock_connect": "BedrockConnect",
    "mc_xbox_broadcast": "MCXboxBroadcast Standalone",
    "waterdogpe": "WaterdogPE",
    "viaproxy": "ViaProxy",
}

SERVER_CATEGORY_MAP: Dict[str, str] = {
    stype: category for category, stypes in SERVER_TYPES_BY_CATEGORY.items() for stype in stypes
}

ALLOWED_SERVER_TYPES: set[str] = set(SERVER_CATEGORY_MAP.keys())

# ── 公式 API エンドポイント定数 ──
MOJANG_MANIFEST_URL = "https://launchermeta.mojang.com/mc/game/version_manifest_v2.json"
PAPERMC_FILL_V3_BASE = "https://fill.papermc.io/v3"
PAPER_FILL_V3_BASE = "https://fill.papermc.io/v3/projects/paper"
FOLIA_FILL_V3_BASE = "https://fill.papermc.io/v3/projects/folia"
VELOCITY_FILL_V3_BASE = "https://fill.papermc.io/v3/projects/velocity"
# 既存コード互換定数
PAPER_API_V2_BASE = PAPER_FILL_V3_BASE
FOLIA_API_BASE = FOLIA_FILL_V3_BASE
VELOCITY_API_BASE = VELOCITY_FILL_V3_BASE
PURPUR_API_BASE = "https://api.purpurmc.org/v2/purpur"
BUNGEECORD_JENKINS_BASE = "https://hub.spigotmc.org/jenkins/job/BungeeCord"
BUNGEECORD_DEFAULT_ARTIFACT_PATH = "bootstrap/target/BungeeCord.jar"
YOUER_API_BASE = "https://api.mohistmc.com"
GEYSER_API_BASE = "https://download.geysermc.org/v2/projects/geyser"
GITHUB_API_BASE = "https://api.github.com"
NEOFORGE_MAVEN_BASE = "https://maven.neoforged.net/releases/net/neoforged/neoforge"
NEOFORGE_METADATA_XML_URL = f"{NEOFORGE_MAVEN_BASE}/maven-metadata.xml"
FORGE_MAVEN_BASE = "https://maven.minecraftforge.net/net/minecraftforge/forge"
FORGE_METADATA_XML_URL = f"{FORGE_MAVEN_BASE}/maven-metadata.xml"
FABRIC_META_BASE = "https://meta.fabricmc.net/v2/versions"
MOJANG_BEDROCK_LINKS_URL = "https://net-secondary.web.minecraft-services.net/api/v1.0/download/links"
BEDROCK_OSS_VERSIONS_URL = "https://raw.githubusercontent.com/Bedrock-OSS/BDS-Versions/main/versions.json"
BEDROCK_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+\.\d+$")


def normalize_bedrock_version(version: Optional[str]) -> str:
    """
    EN: Return a canonical 4-segment Bedrock Dedicated Server version or empty string for automatic latest resolution.
    JA: Bedrock 専用サーバーの正規 4 セグメントバージョンを返し、空文字・チャンネル予約語・非 4 セグメント値は空文字へ正規化する。
    """
    ver_raw = (version or "").strip()
    if not ver_raw or ver_raw.lower() in {"latest", "stable", "preview"}:
        return ""
    if BEDROCK_VERSION_RE.fullmatch(ver_raw):
        return ver_raw
    return ""

API_USER_AGENT = "SectorTail/1.0 (https://github.com/Sectorsky/SectorTail)"
DEFAULT_API_HEADERS: Dict[str, str] = {
    "User-Agent": API_USER_AGENT,
    "Accept": "application/json, application/xml, text/xml, text/plain, */*",
}
# Bedrock 公式配布元 (minecraft.net) の CDN 遮断を避けるため標準ブラウザ互換ヘッダを送信する
BROWSER_DOWNLOAD_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
BROWSER_DOWNLOAD_HEADERS: Dict[str, str] = {
    "User-Agent": BROWSER_DOWNLOAD_USER_AGENT,
    "Accept": "application/octet-stream, text/html, application/xhtml+xml, */*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "identity",
}


class InvalidDownloadRequestError(ValueError):
    """
    EN: Exception indicating invalid server type, version string, or suspected traversal/SSRF payload.
    JA: 不正なサーバー種別、バージョン文字列、またはトラバーサル/SSRF 疑いの入力エラー例外。
    """


class VersionNotFoundError(ValueError):
    """
    EN: Exception indicating requested version or build does not exist on distribution API.
    JA: 要求されたバージョンまたはビルドが配布元 API 上に存在しない場合のエラー例外。
    """


def get_server_category(server_type: str) -> Optional[str]:
    """
    EN: Return server distribution category ('official', 'mod', 'plugin', 'proxy', 'hybrid') for type.
    JA: サーバー種別に対応するカテゴリ ('official'|'mod'|'plugin'|'proxy'|'hybrid') を返す。
    """
    return SERVER_CATEGORY_MAP.get((server_type or "").strip().lower())


def default_jar_filename_for_type(
    server_type: str,
    version: str = "",
    build: Optional[str | int] = None,
) -> str:
    """
    EN: Return default target executable filename for specified server platform type.
    JA: 指定されたサーバープラットフォーム種別ごとの既定保存ファイル名を返す。
    """
    stype = (server_type or "").strip().lower()
    ver = (version or "").strip()
    b_str = str(build).strip() if build is not None and str(build).strip() != "" else ""

    if stype == "bedrock":
        return f"bedrock-server-{ver or 'latest'}.zip"
    if stype == "fabric":
        return "fabric-server.jar"
    if stype == "bungeecord":
        return "BungeeCord.jar"
    if stype == "purpur":
        if ver and b_str and b_str.lower() != "latest":
            return f"purpur-{ver}-{b_str}.jar"
        return f"purpur-{ver}.jar" if ver else "purpur.jar"
    if stype == "paper":
        if ver and b_str:
            return f"paper-{ver}-{b_str}.jar"
        return "server.jar"
    if stype == "folia":
        if ver and b_str:
            return f"folia-{ver}-{b_str}.jar"
        return f"folia-{ver}.jar" if ver else "folia.jar"
    if stype == "velocity":
        if ver and b_str:
            return f"velocity-{ver}-{b_str}.jar"
        return f"velocity-{ver}.jar" if ver else "velocity.jar"
    if stype == "youer":
        if ver and b_str and b_str.lower() != "latest":
            return f"youer-{ver}-{b_str}.jar"
        return f"youer-{ver}.jar" if ver else "youer.jar"
    if stype == "neoforge" and ver:
        return f"neoforge-{ver}-installer.jar"
    if stype == "forge" and ver and b_str:
        return f"forge-{ver}-{b_str}-installer.jar"
    if stype == "geyser_standalone":
        if ver and b_str and b_str.lower() != "latest":
            return f"Geyser-Standalone-{ver}-{b_str}.jar"
        return f"Geyser-Standalone-{ver}.jar" if ver else "Geyser-Standalone.jar"
    if stype == "bedrock_connect":
        return f"BedrockConnect-{ver}.jar" if ver else "BedrockConnect.jar"
    if stype == "mc_xbox_broadcast":
        return f"MCXboxBroadcastStandalone-{ver}.jar" if ver else "MCXboxBroadcastStandalone.jar"
    if stype == "waterdogpe":
        return f"Waterdog-{ver}.jar" if ver else "Waterdog.jar"
    if stype == "viaproxy":
        return f"ViaProxy-{ver}.jar" if ver else "ViaProxy.jar"
    return "server.jar"


# ──────────────────────────────────────────────────────────────────
# セキュリティ検証ヘルパー (パストラバーサル / SSRF 防御)
# ──────────────────────────────────────────────────────────────────
_SAFE_VERSION_TOKEN_RE = re.compile(r"^[A-Za-z0-9._+-]{1,128}$")
_SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9._+-]{1,200}$")
_SAFE_JENKINS_REL_RE = re.compile(r"^[A-Za-z0-9._/-]{1,256}$")


def _validate_version_token(value: Optional[str], field_name: str = "version") -> str:
    """
    EN: Validate version or build token preventing path traversal and URL injection attacks.
    JA: パストラバーサルおよび URL 注入攻撃を防ぐため、バージョン識別子を安全に検証する。
    """
    token = (value or "").strip()
    if not token:
        raise InvalidDownloadRequestError(f"{field_name} is required")
    if token in (".", "..") or ".." in token or "/" in token or "\\" in token or "\x00" in token:
        raise InvalidDownloadRequestError(f"Unsafe {field_name}: {value!r}")
    if not _SAFE_VERSION_TOKEN_RE.match(token):
        raise InvalidDownloadRequestError(f"Invalid {field_name}: {value!r}")
    return token


def _validate_safe_filename(filename: Optional[str], fallback: str = "server.jar") -> str:
    """
    EN: Validate filename token rejecting directory separators and traversal patterns.
    JA: ディレクトリ区切り文字や相対トラバーサル表記を拒絶してファイル名を検証する。
    """
    cand = (filename or "").strip() or fallback
    if (
        cand in (".", "..")
        or ".." in cand
        or "/" in cand
        or "\\" in cand
        or "\x00" in cand
        or not _SAFE_FILENAME_RE.match(cand)
    ):
        raise InvalidDownloadRequestError(f"Unsafe filename: {filename!r}")
    return cand


def _validate_jenkins_relative_path(
    rel_path: Optional[str],
    default: str = BUNGEECORD_DEFAULT_ARTIFACT_PATH,
) -> str:
    """Jenkins API の relativePath を検証し、安全な .jar 相対パスのみ許可する。"""
    cand = (rel_path or "").strip()
    if not cand:
        return default
    if (
        cand.startswith("/")
        or "\\" in cand
        or ".." in cand
        or not cand.endswith(".jar")
        or not _SAFE_JENKINS_REL_RE.match(cand)
    ):
        logger.warning("Unsafe Jenkins artifact relativePath %r ignored; falling back to %s", rel_path, default)
        return default
    return cand


def _validate_safe_download_url(url: str) -> str:
    """
    EN: Validate external download URL scheme and destination address against SSRF attacks.
    JA: SSRF 攻撃を防ぐため、外部ダウンロード URL のスキームおよび接続先安全性を検証する。
    """
    cleaned = (url or "").strip()
    if not cleaned or len(cleaned) > 2048:
        raise InvalidDownloadRequestError("Download URL is empty or too long")
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in ("https", "http"):
        raise InvalidDownloadRequestError(f"Unsupported URL scheme: {parsed.scheme!r}")
    if parsed.username or parsed.password:
        raise InvalidDownloadRequestError("Credentials in URL are not allowed")
    host = (parsed.hostname or "").strip().rstrip(".").lower()
    if not host or host in ("localhost", "localhost.localdomain", "metadata.google.internal", "metadata.goog"):
        raise InvalidDownloadRequestError(f"Forbidden download host: {host!r}")
    try:
        ip_obj = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        ip_obj = None
    if ip_obj is not None and is_always_blocked_ip(ip_obj):
        raise InvalidDownloadRequestError(f"Forbidden IP address: {host!r}")
    literal_ok = _check_host_literal_or_none(host)
    if literal_ok is False:
        raise InvalidDownloadRequestError(f"Private or loopback IP address is forbidden: {host!r}")
    return cleaned


async def _check_redirect_safety(response: httpx.Response) -> None:
    """
    EN: Validate HTTP redirect target URLs before following to prevent open-redirect SSRF into internal networks.
    JA: 内部ネットワークへのオープンリダイレクト経由の SSRF を防止するため、リダイレクト先 URL を事前に検証する。
    """
    if response.is_redirect:
        location = response.headers.get("location")
        if location:
            target = urljoin(str(response.url), location)
            _validate_safe_download_url(target)
            ok, reason = await validate_webhook_url(target, resolve_dns=True)
            if not ok:
                raise InvalidDownloadRequestError(f"Unsafe redirect target: {reason}")


def _create_api_client(timeout: float = 20.0) -> httpx.AsyncClient:
    """
    EN: Create standard asynchronous HTTP client for external distribution API queries.
    JA: 外部配布元 API 問い合わせ用の標準非同期 HTTP クライアントを生成する。
    """
    return httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=True,
        headers=dict(DEFAULT_API_HEADERS),
        event_hooks={"response": [_check_redirect_safety]},
    )


async def _get_with_retry(
    client: httpx.AsyncClient,
    url: str,
    *,
    retries: int = 2,
    timeout: float = 20.0,
    headers: Optional[Dict[str, str]] = None,
) -> httpx.Response:
    """
    EN: Execute HTTP GET request with exponential backoff retry for transient network errors.
    JA: 一時的なネットワーク障害や HTTP 5xx に対して指数バックオフで再試行を行う GET ヘルパー。
    """
    _validate_safe_download_url(url)
    req_headers = dict(DEFAULT_API_HEADERS)
    if headers:
        req_headers.update(headers)
    last_exc: Optional[BaseException] = None
    for attempt in range(retries + 1):
        try:
            resp = await client.get(url, headers=req_headers, timeout=timeout, follow_redirects=True)
            if resp.status_code >= 500 and attempt < retries:
                logger.warning(
                    "Upstream HTTP %s from %s (attempt %d/%d)", resp.status_code, url, attempt + 1, retries + 1
                )
                await asyncio.sleep(0.25 * (attempt + 1))
                continue
            resp.raise_for_status()
            return resp
        except httpx.HTTPStatusError:
            raise
        except (httpx.HTTPError, OSError) as exc:
            last_exc = exc
            if attempt < retries:
                logger.warning("Transient HTTP error for %s (attempt %d/%d): %s", url, attempt + 1, retries + 1, exc)
                await asyncio.sleep(0.25 * (attempt + 1))
                continue
            raise
    if last_exc:
        raise last_exc
    raise RuntimeError(f"Failed to GET {url}")


def _version_sort_key(version_str: str) -> tuple:
    """
    EN: Return semantic version comparison sort key for ordering versions in descending order.
    JA: バージョン文字列を新しい順（降順）に並べるためのセマンティック比較ソートキーを返す。
    """
    parts = re.split(r"[.\-+_]", (version_str or "").strip())
    key: list[int] = []
    for p in parts:
        if p.isdigit():
            key.append(int(p))
        else:
            m = re.match(r"^(\d+)", p)
            key.append(int(m.group(1)) if m else -1)
    # プレリリース識別子 (rc / pre / beta / alpha / snapshot) を同番号の安定版より下位に置く
    lower = (version_str or "").lower()
    is_prerelease = any(tag in lower for tag in ("alpha", "beta", "rc", "pre", "snapshot"))
    return (tuple(key), 0 if is_prerelease else 1, version_str)


# ──────────────────────────────────────────────────────────────────
# NeoForge 用ヘルパー (URL 規則 / version 抽出 / 通知発行)
# ──────────────────────────────────────────────────────────────────
def _build_neoforge_installer_url(neoforge_version: str) -> str:
    """
    NeoForge installer jar のダウンロード URL を規則ベースで生成する。

        https://maven.neoforged.net/releases/net/neoforged/neoforge/<version>/neoforge-<version>-installer.jar

    URL 規則が将来変わった際にもここだけを見れば追跡できるよう、
    文字列組み立てはこの 1 箇所に集約している。
    """
    ver = _validate_version_token(neoforge_version, "neoforge_version")
    return f"{NEOFORGE_MAVEN_BASE}/{ver}/neoforge-{ver}-installer.jar"


def _extract_neoforge_version_from_server(server: MinecraftServer) -> Optional[str]:
    """
    server レコードから NeoForge version を取り出す。

    取得元の優先順:
        1. jar_file ("neoforge-21.1.95-installer.jar")
        2. jvm_args に "neoforge_version=21.1.95" の形で埋め込んだ値
    どちらも見つからなければ None。
    """
    m = re.search(
        r"neoforge-([\d.]+(?:-[A-Za-z0-9.]+)?)-installer\.jar",
        server.jar_file or "",
    )
    if m:
        return m.group(1)

    for part in (server.jvm_args or "").split():
        if part.startswith("neoforge_version="):
            return part.split("=", 1)[1] or None
    return None


def _looks_like_neoforge_version(version_str: str) -> bool:
    """
    EN: Determine whether string represents a NeoForge loader version rather than a Minecraft version.
    JA: 入力文字列が Minecraft バージョンではなく NeoForge ローダー自身のバージョンであるかを判定する。
    """
    v = (version_str or "").strip()
    if not v or v.startswith("1."):
        return False
    head = v.split("+", 1)[0].split("-", 1)[0]
    parts = head.split(".")
    if not parts or not parts[0].isdigit():
        return False
    major = int(parts[0])
    if major >= 26:
        # 新系列 calver: MC は 26.1 / 26.1.2 (2〜3要素)、NeoForge は 26.1.0.5 等 (4要素以上) または suffix 付き
        return len(parts) >= 4 or "-" in v
    # 旧系列: NeoForge は 20.4.237 / 21.1.95 (3要素以上)
    return len(parts) >= 3


async def _resolve_neoforge_version_for_mc(
    mc_version: str,
    client: httpx.AsyncClient,
) -> Optional[str]:
    """
    EN: Resolve latest compatible NeoForge loader version for given Minecraft version string.
    JA: 指定された Minecraft バージョンに対応する最新の NeoForge ローダーバージョンを解決する。
    """
    resp = await _get_with_retry(client, NEOFORGE_METADATA_XML_URL, timeout=20.0)
    root = ET.fromstring(resp.text)
    versioning = root.find("versioning")
    versions_el = versioning.find("versions") if versioning is not None else None
    if versions_el is None:
        return None
    candidates: list[str] = []
    for node in versions_el.findall("version"):
        if node.text and _neoforge_derive_mc_version(node.text.strip()) == mc_version:
            candidates.append(node.text.strip())
    if not candidates:
        return None
    stable = [c for c in candidates if "-" not in c]
    pool = stable if stable else candidates
    pool.sort(key=_version_sort_key, reverse=True)
    return pool[0]


def _i18n_message(key: str, **params: Any) -> str:
    """
    EN: Assemble parameterized i18n URL-encoded notification message string.
    JA: パラメータ付き i18n URL エンコード通知メッセージ文字列を組み立てる。
    """
    qs = urlencode({k: str(v) for k, v in params.items() if v is not None})
    return f"i18n:{key}" + (f"?{qs}" if qs else "")


async def _emit_server_setup_notification(
    *,
    server: MinecraftServer,
    status: str,
    progress: int,
    message: str,
    notif_id: Optional[str] = None,
    # 全体進捗 (progress) に加えて「現在ステージの内部進捗」を
    # detail JSON の sub_progress / sub_label_key として付与する。
    # UI (NotificationCenter / 通知一覧) は既にこのフィールドを描画可能。
    sub_progress: Optional[int] = None,
    sub_label_key: Optional[str] = None,
    clear_sub: bool = False,
    extra_detail: Optional[dict[str, Any]] = None,
) -> Optional[str]:
    """
    EN: Dispatch server creation download and installation progress updates to notification center.
    JA: サーバー作成時のダウンロードおよびインストール進捗状況を通知センターへ通知更新する。
    """
    title = _i18n_message(
        "servers.server_setup_notif_title",
        server=server.display_name or server.name or "",
    )
    try:
        async with _db_mod.AsyncSessionLocal() as session:
            if notif_id is None:
                notif = await NotificationService.create(
                    session,
                    type="server",
                    title=title,
                    message=message,
                    server_id=str(server.id),
                )
                notif_id = notif.id
            await NotificationService.update(
                session,
                notif_id,
                progress=max(0, min(100, int(progress))),
                status=status,
                message=message,
                sub_progress=sub_progress,
                sub_label_key=sub_label_key,
                clear_sub=clear_sub,
                extra_detail=extra_detail,
            )
            return notif_id
    except Exception as exc:  # noqa: BLE001
        logger.warning("Server setup notification emit failed (%s/%s): %s", server.id, status, str(exc))
        return notif_id


# ──────────────────────────────────────────────────────────────────
# 既存 Forge / Bedrock バージョン取得ヘルパー (後方互換維持)
# ──────────────────────────────────────────────────────────────────
async def _fetch_forge_versions(
    mc_version: str,
    client: Optional[httpx.AsyncClient] = None,
) -> Dict[str, Any]:
    meta_url = "https://files.minecraftforge.net/net/minecraftforge/forge/maven-metadata.json"
    promo_url = "https://files.minecraftforge.net/net/minecraftforge/forge/promotions_slim.json"

    async def _run(c: httpx.AsyncClient) -> Dict[str, Any]:
        try:
            resp = await c.get(meta_url, timeout=20, follow_redirects=True)
            resp.raise_for_status()
            data = resp.json()

            forge_builds: list[str] = data.get(mc_version, [])
            if not forge_builds:
                for key in data:
                    if key.startswith(mc_version):
                        forge_builds = data[key]
                        break

            # files.minecraftforge.net 側に未収録 (26.x 等) の場合は maven-metadata.xml を補完参照
            if not forge_builds:
                xml_resp = await c.get(FORGE_METADATA_XML_URL, timeout=20, follow_redirects=True)
                xml_resp.raise_for_status()
                root = ET.fromstring(xml_resp.text)
                versioning = root.find("versioning")
                versions_el = versioning.find("versions") if versioning is not None else None
                if versions_el is not None:
                    raw_all = [v.text.strip() for v in versions_el.findall("version") if v.text]
                    forge_builds = [v for v in raw_all if v.startswith(f"{mc_version}-")]

            if not forge_builds:
                return {"latest": None, "recommended": None, "versions": []}

            latest_ver = recommended_ver = None
            try:
                promo_resp = await c.get(promo_url, timeout=15, follow_redirects=True)
                if promo_resp.status_code == 200:
                    promos = promo_resp.json().get("promos", {})
                    latest_ver = promos.get(f"{mc_version}-latest")
                    recommended_ver = promos.get(f"{mc_version}-recommended")
            except (ValueError, httpx.HTTPError, OSError):
                pass

            def _strip_mc_prefix(full_ver: str) -> str:
                prefix = f"{mc_version}-"
                return full_ver[len(prefix) :] if full_ver.startswith(prefix) else full_ver

            cleaned_builds = [_strip_mc_prefix(b) for b in forge_builds]
            sorted_builds = sorted(
                cleaned_builds,
                key=lambda v: [int(x) for x in re.split(r"[.\-]", v) if x.isdigit()],
                reverse=True,
            )
            return {
                "latest": latest_ver or (sorted_builds[0] if sorted_builds else None),
                "recommended": recommended_ver,
                "versions": sorted_builds[:30],
            }
        except (OSError, httpx.HTTPError, ET.ParseError, ValueError) as e:
            logger.warning("Failed to fetch Forge versions for %s: %s", mc_version, e)
            return {"latest": None, "recommended": None, "versions": []}

    if client is not None:
        return await _run(client)
    async with _create_api_client(timeout=20.0) as owned_client:
        return await _run(owned_client)


def _bedrock_bin_dir(is_win: bool, channel: str) -> str:
    """
    EN: Return official Bedrock archive directory segment for OS and release channel.
    JA: OS およびリリースチャンネルに対応する Bedrock 公式配布ディレクトリ名を返す。
    """
    if channel == "preview":
        return "bin-win-preview" if is_win else "bin-linux-preview"
    return "bin-win" if is_win else "bin-linux"


def _extract_bedrock_version_from_url(url: str) -> str:
    """
    EN: Extract dotted numeric Bedrock version from archive filename URL when present.
    JA: Bedrock アーカイブ URL のファイル名からドット区切りバージョン番号を抽出する。
    """
    match = re.search(r"bedrock-server-([\d.]+)\.zip", url or "")
    return match.group(1) if match else ""


async def resolve_bedrock_download_target(
    client: httpx.AsyncClient,
    *,
    version: str = "",
    bedrock_manual_url: Optional[str] = None,
    bedrock_channel: Optional[str] = None,
    os_name: Optional[str] = None,
) -> dict[str, str]:
    """
    EN: Resolve Bedrock Dedicated Server download metadata across create, preview, and upgrade flows,
        falling back to the selected channel's latest release when a non-4-segment version string is supplied.
    JA: 新規作成・プレビュー・アップグレードで共通利用する Bedrock ダウンロード対象解決ヘルパー。
        非 4 セグメント文字列が渡された場合は警告ログを記録し、選択チャンネルの最新版へ安全にフォールバックする。
    """
    ver_raw = (version or "").strip()
    eff_ch = (
        "preview"
        if (bedrock_channel or "").strip().lower() == "preview" or ver_raw.lower() == "preview"
        else "stable"
    )
    manual_raw = (bedrock_manual_url or "").strip()
    if manual_raw:
        safe_url = _validate_safe_download_url(manual_raw)
        extracted = _extract_bedrock_version_from_url(safe_url)
        return {
            "version": extracted or "manual",
            "download_url": safe_url,
            "channel": eff_ch,
            "source": "manual",
        }

    normalized_ver = normalize_bedrock_version(ver_raw)
    if ver_raw and ver_raw.lower() not in {"latest", "stable", "preview"} and not normalized_ver:
        logger.warning(
            "Ignoring non-4-segment Bedrock version %r; falling back to latest %s release",
            ver_raw,
            eff_ch,
        )

    if normalized_ver:
        info = await fetch_bedrock_release_info(client, channel=eff_ch, os_name=os_name)
        if info and info.get("version") == normalized_ver:
            return {
                "version": normalized_ver,
                "download_url": _validate_safe_download_url(info["download_url"]),
                "channel": eff_ch,
                "source": info.get("source", "mojang"),
            }
        bv_tok = _validate_version_token(normalized_ver, "bedrock_version")
        bin_dir = _bedrock_bin_dir((os_name or platform.system()).lower() == "windows", eff_ch)
        explicit_url = _validate_safe_download_url(
            f"https://www.minecraft.net/bedrockdedicatedserver/{bin_dir}/bedrock-server-{bv_tok}.zip"
        )
        return {
            "version": normalized_ver,
            "download_url": explicit_url,
            "channel": eff_ch,
            "source": "explicit",
        }

    info = await fetch_bedrock_release_info(client, channel=eff_ch, os_name=os_name)
    if not info:
        raise VersionNotFoundError(_i18n_message("api.servers.bedrock_manual_url_failed"))
    return {
        "version": info["version"],
        "download_url": _validate_safe_download_url(info["download_url"]),
        "channel": eff_ch,
        "source": info.get("source", "mojang"),
    }


async def fetch_bedrock_release_info(
    client: httpx.AsyncClient,
    *,
    channel: str = "stable",
    os_name: Optional[str] = None,
) -> Optional[dict[str, str]]:
    """
    EN: Resolve latest Bedrock Dedicated Server version and canonical URL using Mojang's official links API
        with fallback to Bedrock-OSS versions metadata when upstream is unavailable.
    JA: Mojang 公式リンク API を主系として Bedrock 専用サーバーの最新バージョンと正規ダウンロード URL を解決し、
        上流障害時のみ Bedrock-OSS の versions.json へフォールバックする。
    """
    import json as _json
    import platform as _platform
    import subprocess as _subprocess

    eff_channel = "preview" if (channel or "").strip().lower() == "preview" else "stable"
    is_win = (os_name or _platform.system()).lower() == "windows"
    os_key = "windows" if is_win else "linux"
    if eff_channel == "preview":
        target_dl_type = "serverBedrockPreviewWindows" if is_win else "serverBedrockPreviewLinux"
    else:
        target_dl_type = "serverBedrockWindows" if is_win else "serverBedrockLinux"

    # EN: Query Mojang official Bedrock download links API first so canonical URLs and versions stay exact.
    # JA: 正規 URL と実バージョン番号を正確に取得するため、最初に Mojang 公式リンク API を参照する。
    try:
        resp = await client.get(
            MOJANG_BEDROCK_LINKS_URL,
            headers={"User-Agent": API_USER_AGENT, "Accept": "application/json"},
            follow_redirects=True,
            timeout=15.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            links = ((data or {}).get("result") or {}).get("links") or []
            if isinstance(links, list):
                for entry in links:
                    if not isinstance(entry, dict):
                        continue
                    if str(entry.get("downloadType") or "").strip() != target_dl_type:
                        continue
                    raw_url = str(entry.get("downloadUrl") or "").strip()
                    if not raw_url:
                        continue
                    safe_url = _validate_safe_download_url(raw_url)
                    ver = _extract_bedrock_version_from_url(safe_url)
                    if ver:
                        logger.info("Bedrock official[%s/%s]: %s", os_key, eff_channel, ver)
                        return {
                            "version": ver,
                            "download_url": safe_url,
                            "channel": eff_channel,
                            "source": "mojang",
                        }
            logger.warning("Bedrock official API returned 200 without matching link type=%s", target_dl_type)
        else:
            logger.warning("Bedrock official API returned HTTP %s", resp.status_code)
    except (OSError, httpx.HTTPError, ValueError, InvalidDownloadRequestError) as exc:
        logger.warning("Bedrock official API failed (%s): %s", type(exc).__name__, str(exc))

    # EN: Fall back to Bedrock-OSS metadata when the official API is unreachable.
    # JA: 公式 API 到達不能時のフォールバックとして Bedrock-OSS の versions.json を参照する。
    fallback_headers = {
        "User-Agent": "SectorTail-Server-Manager/1.0",
        "Accept": "application/json,text/plain,*/*",
    }

    def _build_oss_info(json_data: dict) -> Optional[dict[str, str]]:
        try:
            os_section = json_data.get(os_key, {})
            if not isinstance(os_section, dict):
                return None
            if eff_channel == "preview":
                candidate = os_section.get("preview")
            else:
                candidate = os_section.get("stable")
                if not candidate:
                    versions = os_section.get("versions", [])
                    if isinstance(versions, list) and versions:
                        candidate = versions[-1]
            if not candidate:
                return None
            version_str = _validate_version_token(str(candidate).strip(), "bedrock_version")
            bin_dir = _bedrock_bin_dir(is_win, eff_channel)
            url = _validate_safe_download_url(
                f"https://www.minecraft.net/bedrockdedicatedserver/{bin_dir}/bedrock-server-{version_str}.zip"
            )
            logger.info("Bedrock fallback[%s/%s]: %s", os_key, eff_channel, version_str)
            return {
                "version": version_str,
                "download_url": url,
                "channel": eff_channel,
                "source": "bedrock_oss",
            }
        except (ValueError, InvalidDownloadRequestError) as exc:
            logger.warning("Bedrock fallback parse error: %s", str(exc))
            return None

    try:
        resp = await client.get(
            BEDROCK_OSS_VERSIONS_URL,
            headers=fallback_headers,
            follow_redirects=True,
            timeout=20,
        )
        if resp.status_code == 200:
            try:
                json_data = resp.json()
            except ValueError:
                json_data = {}
            info = _build_oss_info(json_data)
            if info:
                return info
            logger.warning("Bedrock fallback httpx: JSON OK but no %s version found", eff_channel)
        else:
            logger.warning("Bedrock fallback httpx: HTTP %s", resp.status_code)
    except (OSError, httpx.HTTPError) as exc:
        logger.warning("Bedrock fallback httpx failed: %s: %s", type(exc).__name__, str(exc))

    try:
        curl_cmd = [
            "curl",
            "-s",
            "-L",
            "--max-time",
            "25",
            "-H",
            f"User-Agent: {fallback_headers['User-Agent']}",
            "-H",
            f"Accept: {fallback_headers['Accept']}",
            BEDROCK_OSS_VERSIONS_URL,
        ]
        loop = asyncio.get_running_loop()
        proc = await loop.run_in_executor(
            None,
            lambda: _subprocess.run(curl_cmd, capture_output=True, timeout=30),
        )
        if proc.returncode == 0:
            curl_output = proc.stdout.decode("utf-8", errors="replace")
            try:
                json_data = _json.loads(curl_output)
            except ValueError:
                json_data = {}
            info = _build_oss_info(json_data)
            if info:
                return info
            logger.warning("Bedrock fallback curl: JSON OK but no %s version found", eff_channel)
        else:
            stderr_out = proc.stderr.decode("utf-8", errors="replace")[:200]
            logger.warning("Bedrock fallback curl: exit %s: %s", proc.returncode, stderr_out)
    except FileNotFoundError:
        logger.warning("Bedrock fallback curl: not found")
    except (OSError, _subprocess.SubprocessError) as exc:
        logger.warning("Bedrock fallback curl failed: %s: %s", type(exc).__name__, str(exc))

    logger.error(
        "Bedrock fetch failed for channel=%s across official API and fallback sources. Please provide a manual download URL.",
        eff_channel,
    )
    return None


async def _fetch_bedrock_latest_version(
    client: httpx.AsyncClient,
    *,
    channel: str = "stable",
) -> Optional[str]:
    """
    EN: Return latest Bedrock Dedicated Server version string for the requested channel.
    JA: 指定チャンネルの最新 Bedrock Dedicated Server バージョン文字列を返す。
    """
    info = await fetch_bedrock_release_info(client, channel=channel)
    return info["version"] if info else None


# ──────────────────────────────────────────────────────────────────
# 2. 新規 5 サーバーアプリケーションのバージョン一覧・ビルド一覧取得
# ──────────────────────────────────────────────────────────────────
async def fetch_purpur_versions(client: Optional[httpx.AsyncClient] = None) -> list[str]:
    """
    EN: Fetch list of supported Minecraft versions from Purpur API in descending order.
    JA: Purpur API から対応 Minecraft バージョン一覧を新しい順（降順）で取得する。
    """

    async def _run(c: httpx.AsyncClient) -> list[str]:
        resp = await _get_with_retry(c, PURPUR_API_BASE, timeout=15.0)
        data = resp.json()
        raw = [str(v).strip() for v in data.get("versions", []) if v]
        return list(reversed(raw))

    if client is not None:
        return await _run(client)
    async with _create_api_client(timeout=15.0) as owned_client:
        return await _run(owned_client)


async def fetch_purpur_builds(
    version: str,
    client: Optional[httpx.AsyncClient] = None,
) -> Dict[str, Any]:
    """
    EN: Fetch list of available builds and latest build number for specified Purpur Minecraft version.
    JA: 指定された Minecraft バージョンの Purpur ビルド一覧および最新ビルド番号を取得する。
    """
    ver = _validate_version_token(version, "version")

    async def _run(c: httpx.AsyncClient) -> Dict[str, Any]:
        try:
            resp = await _get_with_retry(c, f"{PURPUR_API_BASE}/{ver}", timeout=15.0)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                raise VersionNotFoundError(f"Purpur version {ver} not found") from None
            raise
        data = resp.json()
        builds_obj = data.get("builds", {}) if isinstance(data, dict) else {}
        all_builds = [str(b).strip() for b in builds_obj.get("all", []) if b is not None and str(b).strip()]
        latest_raw = builds_obj.get("latest")
        latest = (
            str(latest_raw).strip()
            if latest_raw is not None and str(latest_raw).strip()
            else (all_builds[-1] if all_builds else None)
        )
        return {
            "builds": list(reversed(all_builds)),
            "latest": latest,
        }

    if client is not None:
        return await _run(client)
    async with _create_api_client(timeout=15.0) as owned_client:
        return await _run(owned_client)


def _papermc_version_sort_key(v: str) -> list[int]:
    """
    EN: Return semantic version comparison sort key for PaperMC versions.
    JA: PaperMC バージョン文字列のセマンティック降順ソート用キーを返す。
    """
    parts = str(v).replace("-", ".").split(".")
    res: list[int] = []
    for p in parts:
        try:
            res.append(int(p))
        except ValueError:
            res.append(0)
    return res


async def fetch_papermc_fill_versions(
    project: str,
    client: Optional[httpx.AsyncClient] = None,
) -> list[str]:
    """PaperMC Fill v3 API から指定プロジェクトのバージョン一覧を新しい順で取得する。"""
    proj = _validate_version_token(project, "project")
    url = f"{PAPERMC_FILL_V3_BASE}/projects/{proj}"

    async def _run(c: httpx.AsyncClient) -> list[str]:
        resp = await _get_with_retry(c, url, timeout=15.0)
        data = resp.json()
        versions_data = data.get("versions", {}) if isinstance(data, dict) else {}
        extracted: list[str] = []

        if isinstance(versions_data, dict):
            for group_versions in versions_data.values():
                if isinstance(group_versions, list):
                    for v in group_versions:
                        v_str = (
                            v
                            if isinstance(v, str)
                            else (v.get("version") or v.get("id") if isinstance(v, dict) else None)
                        )
                        if v_str and str(v_str).strip() and str(v_str).strip() not in extracted:
                            extracted.append(str(v_str).strip())
        elif isinstance(versions_data, list):
            for v in versions_data:
                v_str = v if isinstance(v, str) else (v.get("version") or v.get("id") if isinstance(v, dict) else None)
                if v_str and str(v_str).strip() and str(v_str).strip() not in extracted:
                    extracted.append(str(v_str).strip())

        stable = [
            v for v in extracted if not any(x in v.lower() for x in ["-rc", "-pre", "-snapshot", "-alpha", "-beta"])
        ]
        stable.sort(key=_papermc_version_sort_key, reverse=True)
        all_sorted = sorted(extracted, key=_papermc_version_sort_key, reverse=True)
        if stable:
            rem = [v for v in all_sorted if v not in stable]
            return stable + rem
        return all_sorted

    if client is not None:
        return await _run(client)
    async with _create_api_client(timeout=15.0) as owned_client:
        return await _run(owned_client)


async def fetch_papermc_fill_builds(
    project: str,
    version: str,
    client: Optional[httpx.AsyncClient] = None,
) -> Dict[str, Any]:
    """PaperMC Fill v3 API から指定バージョンのビルド一覧を取得する。"""
    proj = _validate_version_token(project, "project")
    ver = _validate_version_token(version, "version")
    url = f"{PAPERMC_FILL_V3_BASE}/projects/{proj}/versions/{ver}/builds"

    async def _run(c: httpx.AsyncClient) -> Dict[str, Any]:
        try:
            resp = await _get_with_retry(c, url, timeout=15.0)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                return {"builds": [], "latest": None}
            raise
        data = resp.json()

        raw_builds: list[Any] = []
        if isinstance(data, list):
            raw_builds = data
        elif isinstance(data, dict):
            if data.get("ok") is False:
                return {"builds": [], "latest": None}
            raw_builds = data.get("builds", [])

        items: list[Dict[str, Any]] = []
        for entry in raw_builds:
            if isinstance(entry, dict):
                b_num = entry.get("id") or entry.get("build")
                if b_num is None:
                    continue
                channel = str(entry.get("channel", "default")).upper()
                downloads = entry.get("downloads", {}) if isinstance(entry.get("downloads"), dict) else {}
                dl_info = downloads.get("server:default") or downloads.get("application") or {}
                dl_url = dl_info.get("url") if isinstance(dl_info, dict) else None
                dl_name = dl_info.get("name") if isinstance(dl_info, dict) else f"{proj}-{ver}-{b_num}.jar"
                items.append(
                    {
                        "build": int(b_num),
                        "channel": channel.lower(),
                        "promoted": False,
                        "downloads": downloads,
                        "download_url": dl_url,
                        "jar_name": dl_name,
                    }
                )
            elif isinstance(entry, int) or (isinstance(entry, str) and entry.isdigit()):
                b_int = int(entry)
                items.append(
                    {
                        "build": b_int,
                        "channel": "default",
                        "promoted": False,
                        "downloads": {},
                        "download_url": None,
                        "jar_name": f"{proj}-{ver}-{b_int}.jar",
                    }
                )

        items.sort(key=lambda x: x["build"], reverse=True)
        if not items:
            return {"builds": [], "latest": None}

        stable_items = [b for b in items if b.get("channel") in ("stable", "default")]
        latest_entry = stable_items[0] if stable_items else items[0]
        latest_entry["promoted"] = True

        return {
            "builds": items,
            "latest": latest_entry["build"],
            "latest_download_url": latest_entry.get("download_url"),
            "latest_jar_name": latest_entry.get("jar_name"),
        }

    if client is not None:
        return await _run(client)
    async with _create_api_client(timeout=15.0) as owned_client:
        return await _run(owned_client)


async def fetch_paper_versions(client: Optional[httpx.AsyncClient] = None) -> list[str]:
    """Paper のバージョン一覧を PaperMC Fill v3 API から新しい順で取得する。"""
    return await fetch_papermc_fill_versions("paper", client=client)


async def fetch_paper_builds(
    version: str,
    client: Optional[httpx.AsyncClient] = None,
) -> Dict[str, Any]:
    """指定バージョンの Paper ビルド一覧を PaperMC Fill v3 API から取得する。"""
    return await fetch_papermc_fill_builds("paper", version, client=client)


async def fetch_folia_versions(client: Optional[httpx.AsyncClient] = None) -> list[str]:
    """Folia の対応 Minecraft バージョン一覧を PaperMC Fill v3 API から新しい順で取得する。"""
    return await fetch_papermc_fill_versions("folia", client=client)


async def fetch_folia_builds(
    version: str,
    client: Optional[httpx.AsyncClient] = None,
) -> Dict[str, Any]:
    """指定バージョンの Folia ビルド一覧を PaperMC Fill v3 API から取得する。"""
    return await fetch_papermc_fill_builds("folia", version, client=client)


async def fetch_velocity_versions(client: Optional[httpx.AsyncClient] = None) -> list[str]:
    """Velocity 自身のバージョン一覧を PaperMC Fill v3 API から新しい順で取得する。"""
    return await fetch_papermc_fill_versions("velocity", client=client)


async def fetch_velocity_builds(
    version: str,
    client: Optional[httpx.AsyncClient] = None,
) -> Dict[str, Any]:
    """指定 Velocity バージョンのビルド一覧を PaperMC Fill v3 API から取得する。"""
    return await fetch_papermc_fill_builds("velocity", version, client=client)


async def fetch_bungeecord_versions(client: Optional[httpx.AsyncClient] = None) -> list[str]:
    """SpigotMC 公式 Jenkins API から BungeeCord の成功ビルド番号一覧を取得する。

    先頭に ``"latest"`` を含め、その後に新しい順の成功ビルド番号文字列を並べて返す。
    API 取得失敗時は安全側フォールバックとして ``["latest"]`` を返す。
    """
    jenkins_list_url = f"{BUNGEECORD_JENKINS_BASE}/api/json?tree=builds[number,result]{{0,40}}"

    async def _run(c: httpx.AsyncClient) -> list[str]:
        try:
            resp = await _get_with_retry(c, jenkins_list_url, timeout=15.0)
            data = resp.json()
            builds = data.get("builds", []) if isinstance(data, dict) else []
            success_numbers: list[int] = []
            for entry in builds:
                if not isinstance(entry, dict):
                    continue
                if entry.get("result") != "SUCCESS":
                    continue
                num = entry.get("number")
                if isinstance(num, int) or (isinstance(num, str) and num.isdigit()):
                    success_numbers.append(int(num))
            success_numbers = sorted(set(success_numbers), reverse=True)
            return ["latest", *[str(n) for n in success_numbers]]
        except (httpx.HTTPError, OSError, ValueError) as exc:
            logger.warning("BungeeCord Jenkins version list fetch failed, falling back to ['latest']: %s", exc)
            return ["latest"]

    if client is not None:
        return await _run(client)
    async with _create_api_client(timeout=15.0) as owned_client:
        return await _run(owned_client)


def _extract_youer_versions_payload(payload: Any) -> list[str]:
    """MohistMC Youer バージョン API の複数レスポンス形式からバージョン配列を抽出する。"""
    raw_items: Any = []
    if isinstance(payload, list):
        raw_items = payload
    elif isinstance(payload, dict):
        raw_items = payload.get("versions", [])
    if not isinstance(raw_items, list):
        return []

    extracted: list[str] = []
    for item in raw_items:
        val = ""
        if isinstance(item, str):
            val = item.strip()
        elif isinstance(item, dict):
            val = str(item.get("name") or item.get("version") or item.get("minecraft_version") or "").strip()
        if val and val not in extracted:
            extracted.append(val)
    return extracted


async def fetch_youer_versions(client: Optional[httpx.AsyncClient] = None) -> list[str]:
    """MohistMC 公式 REST API から Youer のバージョン一覧を新しい順で返す。"""
    primary_url = f"{YOUER_API_BASE}/project/youer/versions"

    async def _run(c: httpx.AsyncClient) -> list[str]:
        resp = await _get_with_retry(c, primary_url, timeout=15.0)
        versions = _extract_youer_versions_payload(resp.json())
        return sorted(versions, key=_version_sort_key, reverse=True)

    if client is not None:
        return await _run(client)
    async with _create_api_client(timeout=15.0) as owned_client:
        return await _run(owned_client)


def _build_github_api_headers() -> Dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": API_USER_AGENT,
    }
    tok = (getattr(settings, "GITHUB_TOKEN", None) or "").strip()
    if tok:
        headers["Authorization"] = f"Bearer {tok}"
    return headers


async def _fetch_github_releases(
    repo: str,
    client: Optional[httpx.AsyncClient] = None,
) -> list[Dict[str, Any]]:
    """
    EN: Fetch release list from GitHub Releases API for specified repository.
    JA: 指定リポジトリの GitHub Releases API からリリース一覧を取得する。
    """
    api_url = f"{GITHUB_API_BASE}/repos/{repo.strip('/')}/releases?per_page=30"
    headers = _build_github_api_headers()

    async def _run(c: httpx.AsyncClient) -> list[Dict[str, Any]]:
        try:
            resp = await _get_with_retry(c, api_url, headers=headers, timeout=15.0)
            data = resp.json()
            if isinstance(data, list):
                return [r for r in data if isinstance(r, dict) and not r.get("draft")]
            return []
        except (httpx.HTTPError, OSError, ValueError) as exc:
            logger.warning("GitHub releases fetch failed for %s: %s", repo, exc)
            return []

    if client is not None:
        return await _run(client)
    async with _create_api_client(timeout=15.0) as owned_client:
        return await _run(owned_client)


def _extract_github_release_tags(releases: list[Dict[str, Any]]) -> list[str]:
    """
    EN: Extract unique tag names preserving order from GitHub release objects.
    JA: GitHub リリースオブジェクトから重複を除き順序を維持してタグ名を抽出する。
    """
    tags: list[str] = []
    for r in releases:
        tag = r.get("tag_name")
        if isinstance(tag, str) and tag.strip() and tag.strip() not in tags:
            tags.append(tag.strip())
    return tags


async def fetch_geyser_versions(client: Optional[httpx.AsyncClient] = None) -> list[str]:
    """
    EN: Fetch available Geyser versions from GeyserMC v2 Download API.
    JA: GeyserMC v2 Download API から Geyser の利用可能バージョン一覧を新しい順で取得する。
    """

    async def _run(c: httpx.AsyncClient) -> list[str]:
        try:
            resp = await _get_with_retry(c, GEYSER_API_BASE, timeout=15.0)
            data = resp.json()
            raw_versions = data.get("versions", []) if isinstance(data, dict) else []
            if isinstance(raw_versions, list) and raw_versions:
                return list(reversed([str(v).strip() for v in raw_versions if str(v).strip()]))
            return ["latest"]
        except (httpx.HTTPError, OSError, ValueError) as exc:
            logger.warning("Geyser version fetch failed, falling back to ['latest']: %s", exc)
            return ["latest"]

    if client is not None:
        return await _run(client)
    async with _create_api_client(timeout=15.0) as owned_client:
        return await _run(owned_client)


async def fetch_geyser_builds(
    version: str,
    client: Optional[httpx.AsyncClient] = None,
) -> Dict[str, Any]:
    """
    EN: Fetch available build numbers for specified Geyser version.
    JA: 指定された Geyser バージョンのビルド番号一覧を新しい順で取得する。
    """
    eff_ver = (version or "").strip()

    async def _run(c: httpx.AsyncClient) -> Dict[str, Any]:
        target = eff_ver
        if not target or target.lower() == "latest":
            v_list = await fetch_geyser_versions(client=c)
            target = v_list[0] if v_list else "latest"

        api_url = f"{GEYSER_API_BASE}/versions/{target}"
        try:
            resp = await _get_with_retry(c, api_url, timeout=15.0)
            data = resp.json()
            raw_builds = data.get("builds", []) if isinstance(data, dict) else []
            build_nums: list[int] = []
            if isinstance(raw_builds, list):
                for b in raw_builds:
                    if isinstance(b, int):
                        build_nums.append(b)
                    elif isinstance(b, dict) and isinstance(b.get("build"), int):
                        build_nums.append(b["build"])
                    elif isinstance(b, str) and b.isdigit():
                        build_nums.append(int(b))
            build_nums.sort(reverse=True)
            build_strs = [str(n) for n in build_nums]
            return {"builds": build_strs, "latest": build_strs[0] if build_strs else None}
        except (httpx.HTTPError, OSError, ValueError) as exc:
            logger.warning("Geyser builds fetch failed for %s: %s", target, exc)
            return {"builds": [], "latest": None}

    if client is not None:
        return await _run(client)
    async with _create_api_client(timeout=15.0) as owned_client:
        return await _run(owned_client)


async def fetch_bedrock_connect_versions(client: Optional[httpx.AsyncClient] = None) -> list[str]:
    """
    EN: Fetch available release versions for BedrockConnect from GitHub Releases API.
    JA: GitHub Releases API から BedrockConnect のリリースバージョン一覧を取得する。
    """
    rels = await _fetch_github_releases("Pugmatt/BedrockConnect", client=client)
    tags = _extract_github_release_tags(rels)
    return tags if tags else ["latest"]


async def fetch_mc_xbox_broadcast_versions(client: Optional[httpx.AsyncClient] = None) -> list[str]:
    """
    EN: Fetch available release versions for MCXboxBroadcast from GitHub Releases API.
    JA: GitHub Releases API から MCXboxBroadcast のリリースバージョン一覧を取得する。
    """
    rels = await _fetch_github_releases("rtm516/MCXboxBroadcast", client=client)
    tags = _extract_github_release_tags(rels)
    return tags if tags else ["latest"]


async def fetch_waterdogpe_versions(client: Optional[httpx.AsyncClient] = None) -> list[str]:
    """
    EN: Fetch available release versions for WaterdogPE from GitHub Releases API.
    JA: GitHub Releases API から WaterdogPE のリリースバージョン一覧を取得する。
    """
    rels = await _fetch_github_releases("WaterdogPE/WaterdogPE", client=client)
    tags = _extract_github_release_tags(rels)
    return tags if tags else ["latest"]


async def fetch_viaproxy_versions(client: Optional[httpx.AsyncClient] = None) -> list[str]:
    """
    EN: Fetch available release versions for ViaProxy from GitHub Releases API.
    JA: GitHub Releases API から ViaProxy のリリースバージョン一覧を取得する。
    """
    rels = await _fetch_github_releases("ViaVersion/ViaProxy", client=client)
    tags = _extract_github_release_tags(rels)
    return tags if tags else ["latest"]


async def _resolve_geyser_url(
    c: httpx.AsyncClient,
    version: str = "",
    build: Optional[str | int] = None,
) -> str:
    """
    EN: Resolve standalone JAR download URL from GeyserMC API v2.
    JA: GeyserMC API v2 からスタンドアロン版 JAR のダウンロード URL を解決する。
    """
    eff_ver = (version or "").strip()
    if not eff_ver or eff_ver.lower() == "latest":
        v_list = await fetch_geyser_versions(client=c)
        if not v_list:
            raise VersionNotFoundError("No Geyser versions available")
        eff_ver = v_list[0]

    eff_build = str(build).strip() if build is not None and str(build).strip() != "" else ""
    if not eff_build or eff_build.lower() == "latest":
        b_info = await fetch_geyser_builds(eff_ver, client=c)
        latest_b = b_info.get("latest")
        if not latest_b:
            raise VersionNotFoundError(f"No builds found for Geyser {eff_ver}")
        eff_build = str(latest_b)

    url = f"{GEYSER_API_BASE}/versions/{eff_ver}/builds/{eff_build}/downloads/standalone"
    return _validate_safe_download_url(url)


async def _resolve_github_release_asset_url(
    c: httpx.AsyncClient,
    repo: str,
    tag: str,
    asset_filter: Any,
) -> str:
    """
    EN: Resolve browser download URL of specific release asset from GitHub repository.
    JA: GitHub リポジトリのリリースアセットから条件に一致するダウンロード URL を解決する。
    """
    releases = await _fetch_github_releases(repo, client=c)
    if not releases:
        raise VersionNotFoundError(f"No releases found for GitHub repo {repo}")

    target_rel = None
    eff_tag = (tag or "").strip()
    if not eff_tag or eff_tag.lower() == "latest":
        target_rel = releases[0]
    else:
        for r in releases:
            rtag = str(r.get("tag_name", "")).strip()
            if rtag == eff_tag or rtag.lstrip("v") == eff_tag.lstrip("v"):
                target_rel = r
                break

    if not target_rel:
        raise VersionNotFoundError(f"Release {tag} not found in {repo}")

    assets = target_rel.get("assets", [])
    if isinstance(assets, list):
        for a in assets:
            if not isinstance(a, dict):
                continue
            name = str(a.get("name", ""))
            dl_url = str(a.get("browser_download_url", ""))
            if asset_filter(name) and dl_url:
                return _validate_safe_download_url(dl_url)

    raise VersionNotFoundError(f"Matching asset not found in {repo} release {target_rel.get('tag_name')}")


# ──────────────────────────────────────────────────────────────────
# 3. 全サーバーアプリケーション統一 URL 解決関数 (プレビュー & 実 DL 共通)
# ──────────────────────────────────────────────────────────────────
async def _resolve_papermc_fill_v3_url(
    client: httpx.AsyncClient,
    project: str,
    version: str,
    build: Optional[str | int] = None,
) -> str:
    """PaperMC Fill v3 API (paper / folia / velocity) から最終ダウンロード URL を解決する。
    Fill v3 が一時的に利用不能な場合は PaperMC API v2 にフォールバックする。
    """
    proj = _validate_version_token(project, "project")
    ver = _validate_version_token(version, "version")

    explicit_build: Optional[int] = None
    if build is not None and str(build).strip() != "" and str(build).strip().lower() != "latest":
        b_tok = _validate_version_token(str(build), "build")
        if not b_tok.isdigit():
            raise InvalidDownloadRequestError(f"Invalid {proj} build number: {build!r}")
        explicit_build = int(b_tok)

    try:
        builds_data = await fetch_papermc_fill_builds(proj, ver, client=client)
        items = builds_data.get("builds", [])
        if not items:
            raise VersionNotFoundError(f"No builds found for {proj} {ver}")

        selected: Optional[Dict[str, Any]] = None
        if explicit_build is not None:
            selected = next((b for b in items if b["build"] == explicit_build), None)
            if selected is None:
                raise VersionNotFoundError(f"{proj} {ver} build {explicit_build} not found")
        else:
            latest_id = builds_data.get("latest")
            selected = next((b for b in items if b["build"] == latest_id), items[0])

        downloads = selected.get("downloads", {}) if isinstance(selected.get("downloads"), dict) else {}
        dl_info = downloads.get("server:default") or downloads.get("application") or {}
        dl_url = dl_info.get("url") if isinstance(dl_info, dict) else selected.get("download_url")

        if not dl_url:
            detail_url = f"{PAPERMC_FILL_V3_BASE}/projects/{proj}/versions/{ver}/builds/{selected['build']}"
            try:
                detail_resp = await _get_with_retry(client, detail_url, timeout=15.0)
                detail_data = detail_resp.json()
                dls = detail_data.get("downloads", {}) if isinstance(detail_data, dict) else {}
                d_info = dls.get("server:default") or dls.get("application") or {}
                dl_url = d_info.get("url") if isinstance(d_info, dict) else None
            except Exception as exc:  # noqa: BLE001
                logger.debug(
                    "PaperMC Fill v3 build detail fallback failed for %s %s build %s: %s",
                    proj,
                    ver,
                    selected["build"],
                    exc,
                )

        if dl_url:
            return _validate_safe_download_url(str(dl_url))
    except (httpx.HTTPError, OSError, ValueError, KeyError) as fill_exc:
        logger.debug("PaperMC Fill v3 URL lookup failed for %s %s (trying v2 fallback): %s", proj, ver, fill_exc)
        return await _resolve_papermc_v2_jar_url(
            client,
            base_url=f"https://api.papermc.io/v2/projects/{proj}",
            project=proj,
            version=ver,
            build=explicit_build,
            prefer_default_channel=True,
        )

    jar_name = selected.get("jar_name") or f"{proj}-{ver}-{selected['build']}.jar"
    fallback_url = (
        f"https://fill-data.papermc.io/v3/projects/{proj}/versions/{ver}/builds/"
        f"{selected['build']}/downloads/{jar_name}"
    )
    return _validate_safe_download_url(fallback_url)


async def _resolve_papermc_v2_jar_url(
    client: httpx.AsyncClient,
    *,
    base_url: str,
    project: str,
    version: str,
    build: Optional[str | int] = None,
    prefer_default_channel: bool = True,
) -> str:
    """PaperMC API v2 (paper / folia / velocity) から最終ダウンロード URL を解決する (フォールバック用)。"""
    ver = _validate_version_token(version, "version")
    builds_url = f"{base_url}/versions/{ver}/builds"
    try:
        resp = await _get_with_retry(client, builds_url, timeout=15.0)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            raise VersionNotFoundError(f"{project} version {ver} not found") from None
        raise

    data = resp.json()
    builds = data.get("builds", []) if isinstance(data, dict) else []
    if not builds:
        raise VersionNotFoundError(f"No builds found for {project} {ver}")

    selected_entry: Optional[Dict[str, Any]] = None
    if build is not None and str(build).strip() != "" and str(build).strip().lower() != "latest":
        target_b = _validate_version_token(str(build), "build")
        for entry in builds:
            if isinstance(entry, dict) and str(entry.get("build")) == target_b:
                selected_entry = entry
                break
            if isinstance(entry, int) and str(entry) == target_b:
                selected_entry = {"build": entry, "downloads": {}}
                break
        if selected_entry is None:
            raise VersionNotFoundError(f"{project} {ver} build {target_b} not found")
    else:
        dict_builds = [b for b in builds if isinstance(b, dict) and b.get("build") is not None]
        if dict_builds:
            if prefer_default_channel:
                default_builds = [b for b in dict_builds if b.get("channel") in ("default", "stable")]
                selected_entry = default_builds[-1] if default_builds else dict_builds[-1]
            else:
                selected_entry = dict_builds[-1]
        else:
            last_raw = builds[-1]
            selected_entry = {"build": last_raw, "downloads": {}}

    build_num_raw = selected_entry.get("build")
    build_number = _validate_version_token(str(build_num_raw), "build")
    downloads = selected_entry.get("downloads", {})
    app_dl = downloads.get("application", {}) if isinstance(downloads, dict) else {}
    raw_name = app_dl.get("name") if isinstance(app_dl, dict) else None
    fallback_name = f"{project}-{ver}-{build_number}.jar"
    file_name = _validate_safe_filename(raw_name or fallback_name, fallback_name)
    return _validate_safe_download_url(f"{base_url}/versions/{ver}/builds/{build_number}/downloads/{file_name}")


async def _resolve_paper_url(
    client: httpx.AsyncClient,
    version: str,
    build: Optional[str | int] = None,
) -> str:
    """Paper の URL 解決: PaperMC Fill v3 API を使用する。"""
    return await _resolve_papermc_fill_v3_url(client, "paper", version, build=build)


async def _resolve_purpur_url(
    client: httpx.AsyncClient,
    version: str,
    build: Optional[str | int] = None,
) -> str:
    """
    EN: Resolve direct download URL for Purpur server build executable.
    JA: Purpur サーバービルド実行ファイルの直接ダウンロード URL を解決する。
    """
    ver = _validate_version_token(version, "version")
    if build is not None and str(build).strip() != "" and str(build).strip().lower() != "latest":
        b_tok = _validate_version_token(str(build), "build")
        return _validate_safe_download_url(f"{PURPUR_API_BASE}/{ver}/{b_tok}/download")

    try:
        resp = await _get_with_retry(client, f"{PURPUR_API_BASE}/{ver}", timeout=15.0)
        data = resp.json()
        latest_build = (data.get("builds", {}) if isinstance(data, dict) else {}).get("latest")
        if latest_build is not None and str(latest_build).strip():
            b_tok = _validate_version_token(str(latest_build), "build")
            return _validate_safe_download_url(f"{PURPUR_API_BASE}/{ver}/{b_tok}/download")
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            raise VersionNotFoundError(f"Purpur version {ver} not found") from None
        logger.warning("Purpur build metadata lookup failed for %s, using /latest/download: %s", ver, exc)
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Purpur build metadata lookup failed for %s, using /latest/download: %s", ver, exc)

    return _validate_safe_download_url(f"{PURPUR_API_BASE}/{ver}/latest/download")


async def _resolve_bungeecord_url(
    client: httpx.AsyncClient,
    version: str = "",
    build: Optional[str | int] = None,
) -> str:
    """SpigotMC 公式 Jenkins API から BungeeCord.jar のアーティファクト URL を解決する。"""
    raw_target = str(build if build is not None and str(build).strip() != "" else (version or "latest")).strip()
    if raw_target.startswith("#"):
        raw_target = raw_target[1:].strip()

    if raw_target == "" or raw_target.lower() == "latest":
        api_url = f"{BUNGEECORD_JENKINS_BASE}/lastSuccessfulBuild/api/json"
        try:
            resp = await _get_with_retry(client, api_url, timeout=15.0)
            data = resp.json()
            build_num = data.get("number") if isinstance(data, dict) else None
            rel_path = BUNGEECORD_DEFAULT_ARTIFACT_PATH
            for art in data.get("artifacts", []) if isinstance(data, dict) else []:
                if isinstance(art, dict) and art.get("fileName") == "BungeeCord.jar":
                    rel_path = _validate_jenkins_relative_path(art.get("relativePath"))
                    break
            if build_num is not None and str(build_num).isdigit():
                return _validate_safe_download_url(f"{BUNGEECORD_JENKINS_BASE}/{int(build_num)}/artifact/{rel_path}")
        except (httpx.HTTPError, OSError, ValueError) as exc:
            logger.warning("BungeeCord lastSuccessfulBuild lookup failed, using direct fallback URL: %s", exc)
        return _validate_safe_download_url(
            f"{BUNGEECORD_JENKINS_BASE}/lastSuccessfulBuild/artifact/{BUNGEECORD_DEFAULT_ARTIFACT_PATH}"
        )

    if not raw_target.isdigit() or len(raw_target) > 10:
        raise InvalidDownloadRequestError(f"Invalid BungeeCord build number: {raw_target!r}")

    build_num_str = str(int(raw_target))
    rel_path = BUNGEECORD_DEFAULT_ARTIFACT_PATH
    try:
        resp = await _get_with_retry(client, f"{BUNGEECORD_JENKINS_BASE}/{build_num_str}/api/json", timeout=15.0)
        data = resp.json()
        for art in data.get("artifacts", []) if isinstance(data, dict) else []:
            if isinstance(art, dict) and art.get("fileName") == "BungeeCord.jar":
                rel_path = _validate_jenkins_relative_path(art.get("relativePath"))
                break
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            raise VersionNotFoundError(f"BungeeCord build {build_num_str} not found") from None
        logger.warning(
            "BungeeCord build %s metadata lookup failed, using default relativePath: %s",
            build_num_str,
            exc,
        )
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning(
            "BungeeCord build %s metadata lookup failed, using default relativePath: %s",
            build_num_str,
            exc,
        )

    return _validate_safe_download_url(f"{BUNGEECORD_JENKINS_BASE}/{build_num_str}/artifact/{rel_path}")


def _extract_youer_build_id(entry: Any) -> Optional[str]:
    """
    EN: Extract build identifier token from Youer build descriptor object.
    JA: Youer ビルドオブジェクトからビルド識別子文字列を抽出する。
    """
    if isinstance(entry, (int, str)):
        val = str(entry).strip()
        try:
            return _validate_version_token(val, "build")
        except InvalidDownloadRequestError:
            return None
    if not isinstance(entry, dict):
        return None
    raw = entry.get("id")
    if raw is None:
        raw = entry.get("number")
    if raw is None:
        raw = entry.get("build")
    if raw is None:
        raw = entry.get("name")
    if raw is None:
        raw = entry.get("build_number")
    if raw is None or str(raw).strip() == "":
        return None
    try:
        return _validate_version_token(str(raw).strip(), "build")
    except InvalidDownloadRequestError:
        return None


async def fetch_youer_builds(
    version: str,
    client: Optional[httpx.AsyncClient] = None,
) -> list[str]:
    """MohistMC 公式 REST API から Youer の指定バージョンのビルド一覧を新しい順で返す。"""
    ver = _validate_version_token(version, "version")
    builds_url = f"{YOUER_API_BASE}/project/youer/{ver}/builds"

    async def _run(c: httpx.AsyncClient) -> list[str]:
        resp = await _get_with_retry(c, builds_url, timeout=15.0)
        payload = resp.json()
        entries = (
            payload if isinstance(payload, list) else (payload.get("builds", []) if isinstance(payload, dict) else [])
        )
        builds: list[str] = []
        if isinstance(entries, list):
            for entry in entries:
                b_id = _extract_youer_build_id(entry)
                if b_id and b_id not in builds:
                    builds.append(b_id)
        return list(reversed(builds))

    if client is not None:
        return await _run(client)
    async with _create_api_client(timeout=15.0) as owned_client:
        return await _run(owned_client)


async def _resolve_youer_url(
    client: Optional[httpx.AsyncClient],
    version: str,
    build: Optional[str | int] = None,
) -> str:
    """MohistMC 公式 REST API から Youer のダウンロード URL を解決する。

    ビルド指定がない場合 ("latest" または None / 空文字) は、
    無駄な事前 API コールを行わず公式の最新ビルド直リンクを直接返す。
    特定のビルド番号 (数値) が指定されている場合のみ、指定ビルドの直リンクを返す。
    "server" や "latest" 等の非数値が渡された場合は最新ビルド直リンクにフォールバックする。
    """
    ver = _validate_version_token(version, "version")
    b_str = str(build).strip() if build is not None else ""
    if b_str and b_str.lower() not in ("latest", "server", "none", ""):
        if b_str.isdigit():
            b_tok = _validate_version_token(b_str, "build")
            return _validate_safe_download_url(f"{YOUER_API_BASE}/project/youer/{ver}/builds/{b_tok}/download")
        logger.warning("Ignoring non-numeric Youer build '%s' for version %s, using latest", b_str, ver)

    return _validate_safe_download_url(f"{YOUER_API_BASE}/project/youer/{ver}/builds/latest/download")


async def resolve_download_url(
    server_type: str,
    version: str = "",
    *,
    build: Optional[str | int] = None,
    forge_version: Optional[str] = None,
    neoforge_version: Optional[str] = None,
    loader_version: Optional[str] = None,
    installer_version: Optional[str] = None,
    bedrock_manual_url: Optional[str] = None,
    bedrock_channel: Optional[str] = None,
    allow_latest_fallback: bool = False,
    client: Optional[httpx.AsyncClient] = None,
) -> str:
    """
    EN: Resolve canonical download URL across all server platform types without downloading files.
    JA: 全プラットフォーム種別に対して、実体をダウンロードせず最終ダウンロード URL を解決する。
    """
    stype = (server_type or "").strip().lower()
    if stype not in ALLOWED_SERVER_TYPES:
        raise InvalidDownloadRequestError(f"Unsupported server_type: {server_type!r}")

    ver_raw = (version or "").strip()

    # ── HTTP 通信不要で確定できるケースはクライアント生成前に即時解決 ──
    if stype == "neoforge":
        nf_explicit = (neoforge_version or loader_version or "").strip()
        if nf_explicit:
            return _build_neoforge_installer_url(nf_explicit)
        if ver_raw and _looks_like_neoforge_version(ver_raw):
            return _build_neoforge_installer_url(ver_raw)

    if stype == "forge":
        fv_explicit = (forge_version or loader_version or (str(build) if build is not None else "")).strip()
        if ver_raw and fv_explicit:
            mc_tok = _validate_version_token(ver_raw, "version")
            fv_tok = _validate_version_token(fv_explicit, "forge_version")
            installer_name = f"forge-{mc_tok}-{fv_tok}-installer.jar"
            return _validate_safe_download_url(f"{FORGE_MAVEN_BASE}/{mc_tok}-{fv_tok}/{installer_name}")

    if stype == "fabric":
        fb_loader = (loader_version or "").strip()
        fb_installer = (installer_version or "").strip()
        if ver_raw and fb_loader and fb_installer:
            mc_tok = _validate_version_token(ver_raw, "version")
            ld_tok = _validate_version_token(fb_loader, "loader_version")
            in_tok = _validate_version_token(fb_installer, "installer_version")
            return _validate_safe_download_url(f"{FABRIC_META_BASE}/loader/{mc_tok}/{ld_tok}/{in_tok}/server/jar")

    if stype == "bedrock":
        if bedrock_manual_url and bedrock_manual_url.strip():
            return _validate_safe_download_url(bedrock_manual_url.strip())

    async def _resolve_with_client(c: httpx.AsyncClient) -> str:
        if stype == "vanilla":
            resp = await _get_with_retry(c, MOJANG_MANIFEST_URL, timeout=15.0)
            data = resp.json()
            versions = data.get("versions", [])
            ver_info = None
            if ver_raw and ver_raw.lower() != "latest":
                mc_tok = _validate_version_token(ver_raw, "version")
                ver_info = next((v for v in versions if v.get("id") == mc_tok), None)
                if not ver_info and allow_latest_fallback:
                    latest_rel = data.get("latest", {}).get("release", "")
                    ver_info = next((v for v in versions if v.get("id") == latest_rel), None)
            else:
                latest_rel = data.get("latest", {}).get("release", "")
                ver_info = next((v for v in versions if v.get("id") == latest_rel), None)

            if not ver_info or not ver_info.get("url"):
                raise VersionNotFoundError(f"Version {ver_raw or 'latest'} not found in Mojang manifest")

            ver_detail_url = _validate_safe_download_url(str(ver_info["url"]))
            ver_resp = await _get_with_retry(c, ver_detail_url, timeout=15.0)
            dl_url = ver_resp.json().get("downloads", {}).get("server", {}).get("url")
            if not dl_url:
                raise VersionNotFoundError(f"Server download URL not available for Vanilla {ver_info.get('id')}")
            return _validate_safe_download_url(str(dl_url))

        if stype == "paper":
            return await _resolve_paper_url(c, ver_raw, build=build)

        if stype == "purpur":
            return await _resolve_purpur_url(c, ver_raw, build=build)

        if stype == "folia":
            return await _resolve_papermc_fill_v3_url(
                c,
                project="folia",
                version=ver_raw,
                build=build,
            )

        if stype == "velocity":
            eff_ver = ver_raw
            if not eff_ver or eff_ver.lower() == "latest":
                v_list = await fetch_velocity_versions(client=c)
                if not v_list:
                    raise VersionNotFoundError("No Velocity versions available")
                eff_ver = v_list[0]
            return await _resolve_papermc_fill_v3_url(
                c,
                project="velocity",
                version=eff_ver,
                build=build,
            )

        if stype == "bungeecord":
            return await _resolve_bungeecord_url(c, ver_raw, build=build)

        if stype == "youer":
            return await _resolve_youer_url(c, ver_raw, build=build)

        if stype == "geyser_standalone":
            return await _resolve_geyser_url(c, ver_raw, build=build)

        if stype == "bedrock_connect":
            return await _resolve_github_release_asset_url(
                c,
                "Pugmatt/BedrockConnect",
                ver_raw,
                lambda name: name.endswith(".jar") and "setup" not in name.lower(),
            )

        if stype == "mc_xbox_broadcast":
            return await _resolve_github_release_asset_url(
                c,
                "rtm516/MCXboxBroadcast",
                ver_raw,
                lambda name: name.endswith(".jar") and "standalone" in name.lower(),
            )

        if stype == "waterdogpe":
            return await _resolve_github_release_asset_url(
                c,
                "WaterdogPE/WaterdogPE",
                ver_raw,
                lambda name: name.endswith(".jar"),
            )

        if stype == "viaproxy":
            return await _resolve_github_release_asset_url(
                c,
                "ViaVersion/ViaProxy",
                ver_raw,
                lambda name: (
                    name.endswith(".jar") and "+java8" not in name and "-sources" not in name and "-javadoc" not in name
                ),
            )

        if stype == "forge":
            mc_tok = _validate_version_token(ver_raw, "version")
            fv_meta = await _fetch_forge_versions(mc_tok, client=c)
            resolved_fv = (
                fv_meta.get("recommended")
                or fv_meta.get("latest")
                or (fv_meta["versions"][0] if fv_meta.get("versions") else None)
            )
            if not resolved_fv:
                raise VersionNotFoundError(f"No Forge version found for MC {mc_tok}")
            fv_tok = _validate_version_token(str(resolved_fv), "forge_version")
            installer_name = f"forge-{mc_tok}-{fv_tok}-installer.jar"
            return _validate_safe_download_url(f"{FORGE_MAVEN_BASE}/{mc_tok}-{fv_tok}/{installer_name}")

        if stype == "neoforge":
            mc_tok = _validate_version_token(ver_raw, "version")
            resolved_nf = await _resolve_neoforge_version_for_mc(mc_tok, c)
            if not resolved_nf:
                raise VersionNotFoundError(f"No NeoForge version found for MC {mc_tok}")
            return _build_neoforge_installer_url(resolved_nf)

        if stype == "fabric":
            mc_tok = _validate_version_token(ver_raw, "version")
            fb_loader = (loader_version or "").strip()
            fb_installer = (installer_version or "").strip()

            if not fb_loader:
                try:
                    r_ld = await _get_with_retry(c, f"{FABRIC_META_BASE}/loader/{mc_tok}", timeout=15.0)
                    loaders = r_ld.json()
                    if isinstance(loaders, list) and loaders:
                        stable_ld = next(
                            (
                                e["loader"]["version"]
                                for e in loaders
                                if isinstance(e, dict)
                                and isinstance(e.get("loader"), dict)
                                and e["loader"].get("stable")
                            ),
                            None,
                        )
                        fb_loader = stable_ld or loaders[0]["loader"]["version"]
                except (httpx.HTTPError, OSError, ValueError, KeyError) as exc:
                    logger.warning("Fabric loader list error for %s: %s", mc_tok, exc)

            if not fb_installer:
                try:
                    r_in = await _get_with_retry(c, f"{FABRIC_META_BASE}/installer", timeout=15.0)
                    installers = r_in.json()
                    if isinstance(installers, list) and installers:
                        stable_in = next(
                            (i["version"] for i in installers if isinstance(i, dict) and i.get("stable")),
                            None,
                        )
                        fb_installer = stable_in or installers[0]["version"]
                except (httpx.HTTPError, OSError, ValueError, KeyError) as exc:
                    logger.warning("Fabric installer list error: %s", exc)

            if not fb_loader or not fb_installer:
                raise VersionNotFoundError(
                    f"Could not resolve Fabric versions for MC {mc_tok}: "
                    f"loader={fb_loader!r} installer={fb_installer!r}"
                )

            ld_tok = _validate_version_token(fb_loader, "loader_version")
            in_tok = _validate_version_token(fb_installer, "installer_version")
            return _validate_safe_download_url(f"{FABRIC_META_BASE}/loader/{mc_tok}/{ld_tok}/{in_tok}/server/jar")

        if stype == "bedrock":
            target = await resolve_bedrock_download_target(
                c,
                version=ver_raw,
                bedrock_channel=bedrock_channel,
            )
            return target["download_url"]

        raise InvalidDownloadRequestError(f"Unsupported server_type: {stype}")

    if client is not None:
        return await _resolve_with_client(client)
    async with _create_api_client(timeout=20.0) as owned_client:
        return await _resolve_with_client(owned_client)


def extract_filename_from_resolved_url(
    server_type: str,
    download_url: str,
    version: str = "",
) -> str:
    """
    EN: Infer representative filename from resolved distribution download URL.
    JA: 解決済み配布元 URL から表示・保存用の代表ファイル名を推定抽出する。
    """
    stype = (server_type or "").strip().lower()
    tail = urlparse(download_url).path.rstrip("/").rsplit("/", 1)[-1]
    if tail.endswith((".jar", ".zip")):
        try:
            return _validate_safe_filename(tail)
        except InvalidDownloadRequestError:
            pass
    return default_jar_filename_for_type(stype, version)


# ──────────────────────────────────────────────────────────────────
# リアルタイム進捗ヘルパー
#   - ダウンロード進捗は 1% 刻みの更新が頻発するため、TaskManager への反映を
#     時間ベース (0.15s 毎) でスロットルしつつ「必ず変化のたびに細かく記録」する。
#   - 通知レコードは (全体進捗, ステージ内進捗) の 2 層で更新する。
#     * インストーラ不要 (vanilla/paper/purpur/folia/velocity/bungeecord/youer/fabric/bedrock):
#       DL 進捗を 1〜100 に直結。
#     * インストーラ必要 (forge/neoforge): DL = 1〜60%、install = 60〜100% に
#       線形マッピングする。これで 1% → 100% へのジャンプが解消される。
# ──────────────────────────────────────────────────────────────────
_DL_PROGRESS_MIN_INTERVAL = 0.15  # TaskManager 更新の最短間隔 (秒)


class _ProgressReporter:
    """
    EN: Progress reporting callback helper tracking byte download chunks.
    JA: ダウンロードチャンク受信バイト数を追跡する進捗レポーターヘルパー。
    """

    def __init__(self, task_id: str, *, detail: str = "") -> None:
        self._task_id = task_id
        self._detail = detail
        self._last_emit = 0.0
        self._last_pct = -1

    def emit(self, pct: int, *, force: bool = False) -> None:
        pct = max(0, min(100, int(pct)))
        now = asyncio.get_running_loop().time()
        if not force and pct != 100 and (now - self._last_emit) < _DL_PROGRESS_MIN_INTERVAL:
            return
        if pct == self._last_pct:
            return
        self._last_pct = pct
        self._last_emit = now
        TaskManager.update(self._task_id, pct, self._detail)


def _installer_overall(downloaded_ratio: float) -> int:
    """
    EN: Scale installer download progress percentage into overall server setup progress range.
    JA: インストーラーダウンロード進捗率をサーバーセットアップ全体の進捗パーセンテージへ変換する。
    """
    return max(1, min(60, 1 + int(max(0.0, min(1.0, downloaded_ratio)) * 59)))


def _extract_embedded_build_from_jar(server_type: str, mc_version: str, jar_file: str) -> Optional[str]:
    """
    EN: Extract embedded build integer from server jar filename string.
    JA: サーバー JAR ファイル名文字列から埋め込みビルド番号数値を抽出する。
    """
    jf = (jar_file or "").strip()
    if not jf:
        return None
    ver_esc = re.escape(mc_version) if mc_version else r"[\w.+-]+"
    pattern = rf"^{re.escape(server_type)}-{ver_esc}-([A-Za-z0-9._+-]+)\.jar$"
    m = re.match(pattern, jf)
    if m:
        candidate = m.group(1).strip()
        # "server", "latest", "release", "installer" などのキーワードはビルド番号ではない
        if candidate.lower() in ("server", "latest", "release", "installer"):
            return None
        # Youer のビルド識別子は数字 (MohistMC のビルド番号) のみ許可
        if server_type == "youer" and not candidate.isdigit():
            return None
        return candidate
    if server_type == "paper":
        m_legacy = re.search(r"paper-[\d.]+-(.+?)\.jar", jf)
        if m_legacy and m_legacy.group(1).isdigit():
            return m_legacy.group(1)
    return None


async def _stream_direct_jar_download(
    *,
    client: httpx.AsyncClient,
    dl_url: str,
    jar_path: str,
    task_label: str,
    server: MinecraftServer,
    server_type: str,
    version_display: str,
    notify_progress_cb: Any,
    fallback_url: Optional[str] = None,
    initial_task_id: str = "",
    cancel_event: Optional[asyncio.Event] = None,
    deadline_monotonic: Optional[float] = None,
) -> None:
    """
    EN: Stream download server JAR executable atomically with stall timeouts, IPv4 fallback, and progress reporting.
    JA: 無進捗タイムアウト・IPv4 フォールバック・進捗報告を伴い、単一サーバー JAR 実行ファイルをアトミックに保存する。
    """
    del client  # EN: Resilient streaming constructs profile-specific httpx clients via server_download.httpx.AsyncClient. / JA: 耐障害ストリーミング内でプロファイル別のクライアントを生成する。
    existing_task = TaskManager.get(initial_task_id) if initial_task_id else None
    if existing_task is not None and existing_task.status in ("running", "cancelling"):
        task_id = existing_task.id
        TaskManager.update(task_id, 1, dl_url)
    else:
        task_id = TaskManager.create(
            label=task_label,
            task_type="download",
            server_id=server.id,
            detail=dl_url,
        ).id

    await notify_progress_cb(
        1,
        "servers.server_setup_downloading",
        force=True,
        server=server.display_name or server.name or "",
        type=server_type,
        version=version_display,
        sub_progress=0,
        sub_label_key="tasks.phase_downloading",
    )
    reporter = _ProgressReporter(task_id, detail=dl_url)

    urls_to_try = [dl_url]
    if fallback_url and fallback_url != dl_url:
        urls_to_try.append(fallback_url)

    req_headers = (
        dict(BROWSER_DOWNLOAD_HEADERS)
        if server_type in ("bedrock", "youer")
        else {
            "User-Agent": API_USER_AGENT,
            "Accept": "application/octet-stream, */*",
        }
    )

    async def _on_progress(downloaded: int, total: int) -> None:
        if total > 0:
            pct = max(1, int(downloaded * 100 / total))
            reporter.emit(pct)
            await notify_progress_cb(
                max(1, pct),
                "servers.server_setup_downloading",
                server=server.display_name or server.name or "",
                type=server_type,
                version=version_display,
                sub_progress=pct,
                sub_label_key="tasks.phase_downloading",
            )

    try:
        await stream_url_to_file_with_resilience(
            urls=urls_to_try,
            dest_path=jar_path,
            server_id=str(server.id),
            headers=req_headers,
            validate_url_fn=_validate_safe_download_url,
            validate_redirect_fn=_check_redirect_safety,
            client_cls=httpx.AsyncClient,
            cancel_event=cancel_event,
            on_progress=_on_progress,
            deadline_monotonic=deadline_monotonic,
        )
        reporter.emit(100, force=True)
        TaskManager.done(task_id)
    except asyncio.CancelledError:
        TaskManager.cancel(task_id, "i18n:tasks.status_cancelled")
        raise
    except Exception as exc:
        TaskManager.error(task_id, str(exc)[:200])
        raise


async def _run_modloader_installer(
    *,
    server: MinecraftServer,
    server_type: str,
    server_dir: str,
    installer_name: str,
    java_ver_to_use: str,
    version_display: str,
    install_task_label: str,
    notify_progress_cb: Any,
    notif_id_getter: Any,
    cancel_event: asyncio.Event,
    deadline_monotonic: float,
    require_user_jvm_args: bool = False,
) -> tuple[bool, bool]:
    """
    EN: Execute Forge or NeoForge `--installServer` subprocess with cancellation, Java resolution, and artifact validation.
    JA: Forge および NeoForge の `--installServer` サブプロセスを Java 解決・キャンセル監視・生成物検証付きで実行する。
    """
    server_id = str(server.id)
    retry_detail = {"retry_endpoint": f"/servers/{server_id}/download-jar"}
    install_task = TaskManager.create(
        label=install_task_label,
        task_type="install",
        server_id=server.id,
        detail="i18n:tasks.phase_installing",
    )
    TaskManager.update(install_task.id, 1, "i18n:tasks.phase_installing")

    await notify_progress_cb(
        60,
        "servers.server_setup_installing",
        force=True,
        server=server.display_name or server.name or "",
        type=server_type,
        version=version_display,
        sub_progress=0,
        sub_label_key="tasks.phase_installing",
    )

    if cancel_event.is_set():
        TaskManager.cancel(install_task.id, "i18n:tasks.status_cancelled")
        raise asyncio.CancelledError()

    try:
        java_path = await ensure_java(java_ver_to_use)
    except asyncio.CancelledError:
        TaskManager.cancel(install_task.id, "i18n:tasks.status_cancelled")
        raise
    except Exception as java_exc:  # noqa: BLE001
        TaskManager.error(install_task.id, f"java resolve failed: {str(java_exc)}")
        await _emit_server_setup_notification(
            server=server,
            status="failed",
            progress=0,
            message=_i18n_message(
                "servers.server_setup_install_failed",
                server=server.display_name or server.name or "",
                type=server_type,
                reason=f"java_resolve: {str(java_exc)}"[:120],
            ),
            notif_id=notif_id_getter(),
            clear_sub=True,
            extra_detail=retry_detail,
        )
        return False, True

    env = os.environ.copy()
    if java_path and java_path != "java":
        java_bin_dir = os.path.dirname(java_path)
        java_home_dir = os.path.dirname(java_bin_dir)
        env["JAVA_HOME"] = java_home_dir
        path_key = next((k for k in env.keys() if k.upper() == "PATH"), "PATH")
        env[path_key] = f"{java_bin_dir}{os.pathsep}{env.get(path_key, '')}"

    logger.info("Running %s --installServer in %s with Java %s", install_task_label, server_dir, java_path)
    try:
        proc = await asyncio.create_subprocess_exec(
            java_path,
            "-jar",
            installer_name,
            "--installServer",
            cwd=server_dir,
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
    except Exception as spawn_exc:  # noqa: BLE001
        TaskManager.error(install_task.id, f"spawn failed: {str(spawn_exc)}")
        await _emit_server_setup_notification(
            server=server,
            status="failed",
            progress=0,
            message=_i18n_message(
                "servers.server_setup_install_failed",
                server=server.display_name or server.name or "",
                type=server_type,
                reason=f"installer_spawn: {str(spawn_exc)}"[:120],
            ),
            notif_id=notif_id_getter(),
            clear_sub=True,
            extra_detail=retry_detail,
        )
        return False, True

    register_subprocess(server_id, proc)
    install_lines = 0
    install_last_pct = -1

    async def _read_install_output() -> None:
        nonlocal install_lines, install_last_pct
        assert proc.stdout is not None
        while True:
            if cancel_event.is_set():
                raise asyncio.CancelledError()
            remaining = deadline_monotonic - time.monotonic()
            if remaining <= 0:
                raise DownloadTimeoutError("total", int(settings.SERVER_DOWNLOAD_TOTAL_TIMEOUT_SECONDS))
            line = await asyncio.wait_for(proc.stdout.readline(), timeout=max(0.5, remaining))
            if not line:
                break
            decoded = line.decode(errors="replace").strip()
            if decoded:
                install_lines += 1
                sub_pct = min(95, int(install_lines * 2))
                TaskManager.update(install_task.id, max(1, sub_pct), decoded[:60])
                if sub_pct - install_last_pct >= 2:
                    install_last_pct = sub_pct
                    await notify_progress_cb(
                        60 + int(sub_pct * 0.35),
                        "servers.server_setup_installing",
                        server=server.display_name or server.name or "",
                        type=server_type,
                        version=version_display,
                        sub_progress=sub_pct,
                        sub_label_key="tasks.phase_installing",
                    )

    try:
        remaining = max(0.5, deadline_monotonic - time.monotonic())
        await asyncio.wait_for(asyncio.gather(_read_install_output(), proc.wait()), timeout=remaining)
    except asyncio.TimeoutError as exc:
        job = get_active_job(server_id)
        if job is not None:
            await terminate_job_subprocesses(job)
        TaskManager.error(install_task.id, "installer timeout")
        raise DownloadTimeoutError("total", int(settings.SERVER_DOWNLOAD_TOTAL_TIMEOUT_SECONDS)) from exc
    except asyncio.CancelledError:
        job = get_active_job(server_id)
        if job is not None:
            await terminate_job_subprocesses(job)
        TaskManager.cancel(install_task.id, "i18n:tasks.status_cancelled")
        raise
    finally:
        unregister_subprocess(server_id, proc)

    if proc.returncode != 0:
        logger.error("%s installer failed (rc=%s)", install_task_label, proc.returncode)
        TaskManager.error(install_task.id, f"exit code: {proc.returncode}")
        await _emit_server_setup_notification(
            server=server,
            status="failed",
            progress=0,
            message=_i18n_message(
                "servers.server_setup_install_failed",
                server=server.display_name or server.name or "",
                type=server_type,
                reason=f"exit code: {proc.returncode}",
            ),
            notif_id=notif_id_getter(),
            clear_sub=True,
            extra_detail=retry_detail,
        )
        return False, True

    run_script_win = os.path.join(server_dir, "run.bat")
    run_script_linux = os.path.join(server_dir, "run.sh")
    libraries_dir = os.path.join(server_dir, "libraries")
    user_jvm_args = os.path.join(server_dir, "user_jvm_args.txt")

    has_run_script = os.path.isfile(run_script_win) or os.path.isfile(run_script_linux)
    has_libraries = os.path.isdir(libraries_dir)
    has_user_jvm_args = os.path.isfile(user_jvm_args) if require_user_jvm_args else False

    if not (has_run_script or has_user_jvm_args) and not has_libraries:
        logger.error(
            "%s installer ran but expected artifacts not found. Contents: %s",
            install_task_label,
            os.listdir(server_dir),
        )
        TaskManager.error(install_task.id, "artifacts_missing")
        await _emit_server_setup_notification(
            server=server,
            status="failed",
            progress=0,
            message=_i18n_message(
                "servers.server_setup_install_failed",
                server=server.display_name or server.name or "",
                type=server_type,
                reason="artifacts_missing",
            ),
            notif_id=notif_id_getter(),
            clear_sub=True,
            extra_detail=retry_detail,
        )
        return False, True

    if os.path.isfile(run_script_linux):
        try:
            st = os.stat(run_script_linux)
            os.chmod(run_script_linux, st.st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
            logger.info("chmod +x applied to %s", run_script_linux)
        except OSError as e:
            logger.warning("chmod failed: %s", str(e))

    logger.info(
        "%s server setup complete at %s (run_script=%s, libraries=%s)",
        install_task_label,
        server_dir,
        has_run_script,
        has_libraries,
    )
    TaskManager.update(install_task.id, 100, "i18n:tasks.status_done")
    TaskManager.done(install_task.id)
    await _emit_server_setup_notification(
        server=server,
        status="success",
        progress=100,
        message=_i18n_message(
            "servers.server_setup_completed",
            server=server.display_name or server.name or "",
            type=server_type,
            version=version_display,
        ),
        notif_id=notif_id_getter(),
        clear_sub=True,
    )
    return True, True


def _create_or_reuse_download_task(
    initial_task_id: str,
    *,
    label: str,
    server_id: str,
    detail: str,
) -> str:
    """
    EN: Reuse pre-created setup task when still active or allocate a new download task entry.
    JA: 事前作成済みのセットアップタスクが稼働中であれば再利用し、未作成時は新規ダウンロードタスクを作成する。
    """
    existing = TaskManager.get(initial_task_id) if initial_task_id else None
    if existing is not None and existing.status in ("running", "cancelling"):
        TaskManager.update(existing.id, 1, detail)
        return existing.id
    return TaskManager.create(
        label=label,
        task_type="download",
        server_id=server_id,
        detail=detail,
    ).id


async def _download_jar_for_server(
    server: MinecraftServer,
    initial_task_id: str = "",
    *,
    bedrock_manual_url_override: Optional[str] = None,
    bedrock_channel: Optional[str] = None,
    preserve_existing_configs: bool = False,
    persist_resolved_version: bool = True,
    raise_on_error: bool = False,
) -> bool:
    server_id = str(server.id)
    server_dir = server.directory
    mc_version = (server.mc_version or "").strip()
    server_type = server.server_type.lower()
    os.makedirs(server_dir, exist_ok=True)

    job = ensure_active_job(server_id, initial_task_id)
    retry_detail = {"retry_endpoint": f"/servers/{server_id}/download-jar"}
    deadline_monotonic = time.monotonic() + float(settings.SERVER_DOWNLOAD_TOTAL_TIMEOUT_SECONDS)

    # 作成〜ダウンロード〜初期セットアップまでを 1 つの通知で表現する。
    # タイトル/本文は i18n キー形式で発行し、UI 側の表示言語に追従させる。
    notifier = ThrottledSetupNotifier(
        emit_fn=lambda **kw: _emit_server_setup_notification(**kw),
        server=server,
        server_type=server_type,
    )
    failure_notified = False

    await notifier.notify(
        1,
        "servers.server_setup_preparing",
        force=True,
        server=server.display_name or server.name or "",
        type=server_type,
    )

    if initial_task_id:
        TaskManager.update(initial_task_id, 1, "i18n:servers.server_setup_preparing")

    async def _notify_progress(
        overall: int,
        message_key: str,
        *,
        sub_progress: Optional[int] = None,
        sub_label_key: Optional[str] = None,
        clear_sub: bool = False,
        force: bool = False,
        **msg_params: Any,
    ) -> None:
        """
        EN: Update notification center progress percentage for server setup notification with throttling.
        JA: サーバーセットアップ通知の進捗パーセンテージをスロットル付きで通知センターへ更新通知する。
        """
        await notifier.notify(
            overall,
            message_key,
            sub_progress=sub_progress,
            sub_label_key=sub_label_key,
            clear_sub=clear_sub,
            force=force,
            **msg_params,
        )

    def _check_cancelled() -> None:
        if job.cancel_event.is_set():
            raise asyncio.CancelledError()

    try:
        _check_cancelled()
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(
                float(settings.SERVER_DOWNLOAD_STALL_TIMEOUT_SECONDS),
                connect=float(settings.SERVER_DOWNLOAD_CONNECT_TIMEOUT_SECONDS),
            ),
            follow_redirects=True,
            headers=dict(BROWSER_DOWNLOAD_HEADERS),
            event_hooks={"response": [_check_redirect_safety]},
        ) as client:
            if server_type in (
                "paper",
                "vanilla",
                "purpur",
                "folia",
                "velocity",
                "bungeecord",
                "youer",
                "geyser_standalone",
                "bedrock_connect",
                "mc_xbox_broadcast",
                "waterdogpe",
                "viaproxy",
            ):
                build_hint = _extract_embedded_build_from_jar(server_type, mc_version, server.jar_file or "")
                dl_url = await resolve_download_url(
                    server_type,
                    mc_version,
                    build=build_hint,
                    allow_latest_fallback=(server_type == "vanilla"),
                    client=client,
                )
                _check_cancelled()

                target_name = _validate_safe_filename(
                    server.jar_file or default_jar_filename_for_type(server_type, mc_version, build_hint),
                    default_jar_filename_for_type(server_type, mc_version, build_hint),
                )
                jar_path = str(resolve_within(server_dir, target_name))
                label_title = SERVER_TYPE_LABELS.get(server_type, server_type.capitalize())
                ver_display = mc_version or ("latest" if server_type == "bungeecord" else "")
                task_label = f"{label_title} {ver_display}".strip()
                if build_hint:
                    task_label = f"{task_label} build-{build_hint}"

                logger.info("Downloading %s JAR (%s) → %s", label_title, dl_url, jar_path)
                await _stream_direct_jar_download(
                    client=client,
                    dl_url=dl_url,
                    jar_path=jar_path,
                    task_label=task_label,
                    server=server,
                    server_type=server_type,
                    version_display=ver_display,
                    notify_progress_cb=_notify_progress,
                    initial_task_id=initial_task_id,
                    cancel_event=job.cancel_event,
                    deadline_monotonic=deadline_monotonic,
                )

            elif server_type == "forge":
                # ──────────────────────────────────────────────────────────────
                # Forge ダウンロード + --installServer 実行
                #   ダウンロード: 1〜60% / 初期セットアップ: 60〜100%
                # ──────────────────────────────────────────────────────────────
                forge_version = ""
                m = re.search(r"(?:neo)?forge-[\d.]+-(.+?)-installer\.jar", server.jar_file or "")
                if m:
                    forge_version = m.group(1)

                installer_url = await resolve_download_url(
                    "forge",
                    mc_version,
                    forge_version=forge_version or None,
                    client=client,
                )
                _check_cancelled()
                installer_name = _validate_safe_filename(installer_url.rsplit("/", 1)[-1])
                m_resolved = re.search(r"forge-[\d.]+-(.+?)-installer\.jar", installer_name)
                if m_resolved:
                    forge_version = m_resolved.group(1)
                installer_path = str(resolve_within(server_dir, installer_name))

                logger.info("Downloading Forge installer: %s", installer_url)
                forge_task_id = _create_or_reuse_download_task(
                    initial_task_id,
                    label=f"Forge {mc_version}-{forge_version}",
                    server_id=server.id,
                    detail=installer_url,
                )

                await _notify_progress(
                    1,
                    "servers.server_setup_downloading",
                    force=True,
                    server=server.display_name or server.name or "",
                    type=server_type,
                    version=f"{mc_version}-{forge_version}",
                    sub_progress=0,
                    sub_label_key="tasks.phase_downloading",
                )
                reporter = _ProgressReporter(forge_task_id, detail=installer_url)

                async def _on_forge_progress(downloaded: int, total: int) -> None:
                    if total > 0:
                        ratio = downloaded / total
                        dl_pct = max(1, int(ratio * 100))
                        reporter.emit(dl_pct)
                        await _notify_progress(
                            _installer_overall(ratio),
                            "servers.server_setup_downloading",
                            server=server.display_name or server.name or "",
                            type=server_type,
                            version=f"{mc_version}-{forge_version}",
                            sub_progress=dl_pct,
                            sub_label_key="tasks.phase_downloading",
                        )

                try:
                    await stream_url_to_file_with_resilience(
                        urls=[installer_url],
                        dest_path=installer_path,
                        server_id=server_id,
                        headers=dict(BROWSER_DOWNLOAD_HEADERS),
                        validate_url_fn=_validate_safe_download_url,
                        validate_redirect_fn=_check_redirect_safety,
                        client_cls=httpx.AsyncClient,
                        cancel_event=job.cancel_event,
                        on_progress=_on_forge_progress,
                        deadline_monotonic=deadline_monotonic,
                    )
                    reporter.emit(100, force=True)
                    TaskManager.done(forge_task_id)
                except asyncio.CancelledError:
                    TaskManager.cancel(forge_task_id, "i18n:tasks.status_cancelled")
                    raise
                except Exception as exc:
                    TaskManager.error(forge_task_id, str(exc)[:200])
                    raise

                # Forge 26.x 系は Java 25 を要求する
                java_ver_to_use = mc_version
                if (mc_version and mc_version.startswith("26.")) or (forge_version and forge_version.startswith("26.")):
                    java_ver_to_use = "26.1"

                ok, notified = await _run_modloader_installer(
                    server=server,
                    server_type=server_type,
                    server_dir=server_dir,
                    installer_name=installer_name,
                    java_ver_to_use=java_ver_to_use,
                    version_display=f"{mc_version}-{forge_version}",
                    install_task_label=f"Forge {mc_version}-{forge_version}",
                    notify_progress_cb=_notify_progress,
                    notif_id_getter=lambda: notifier.notif_id,
                    cancel_event=job.cancel_event,
                    deadline_monotonic=deadline_monotonic,
                )
                failure_notified = notified and not ok
                return ok

            elif server_type == "neoforge":
                neoforge_version = _extract_neoforge_version_from_server(server)
                if not neoforge_version:
                    msg = (
                        "NeoForge version is not specified. Expected jar_file "
                        "'neoforge-<version>-installer.jar' or jvm_args "
                        "'neoforge_version=<version>'."
                    )
                    raise ValueError(msg)

                installer_url = await resolve_download_url(
                    "neoforge",
                    mc_version,
                    neoforge_version=neoforge_version,
                    client=client,
                )
                _check_cancelled()
                installer_name = _validate_safe_filename(installer_url.rsplit("/", 1)[-1])
                installer_path = str(resolve_within(server_dir, installer_name))

                logger.info("Downloading NeoForge installer: %s", installer_url)
                neoforge_dl_task_id = _create_or_reuse_download_task(
                    initial_task_id,
                    label=f"NeoForge {neoforge_version}",
                    server_id=server.id,
                    detail=installer_url,
                )

                await _notify_progress(
                    1,
                    "servers.server_setup_downloading",
                    force=True,
                    server=server.display_name or server.name or "",
                    type=server_type,
                    version=neoforge_version,
                    sub_progress=0,
                    sub_label_key="tasks.phase_downloading",
                )
                reporter = _ProgressReporter(neoforge_dl_task_id, detail=installer_url)

                async def _on_nf_progress(downloaded: int, total: int) -> None:
                    if total > 0:
                        ratio = downloaded / total
                        dl_pct = max(1, int(ratio * 100))
                        reporter.emit(dl_pct)
                        await _notify_progress(
                            _installer_overall(ratio),
                            "servers.server_setup_downloading",
                            server=server.display_name or server.name or "",
                            type=server_type,
                            version=neoforge_version,
                            sub_progress=dl_pct,
                            sub_label_key="tasks.phase_downloading",
                        )

                try:
                    await stream_url_to_file_with_resilience(
                        urls=[installer_url],
                        dest_path=installer_path,
                        server_id=server_id,
                        headers=dict(BROWSER_DOWNLOAD_HEADERS),
                        validate_url_fn=_validate_safe_download_url,
                        validate_redirect_fn=_check_redirect_safety,
                        client_cls=httpx.AsyncClient,
                        cancel_event=job.cancel_event,
                        on_progress=_on_nf_progress,
                        deadline_monotonic=deadline_monotonic,
                    )
                    reporter.emit(100, force=True)
                    TaskManager.done(neoforge_dl_task_id)
                except asyncio.CancelledError:
                    TaskManager.cancel(neoforge_dl_task_id, "i18n:tasks.status_cancelled")
                    raise
                except Exception as dl_exc:  # noqa: BLE001
                    TaskManager.error(neoforge_dl_task_id, str(dl_exc)[:200])
                    await _emit_server_setup_notification(
                        server=server,
                        status="failed",
                        progress=0,
                        message=_i18n_message(
                            "servers.server_setup_download_failed",
                            server=server.display_name or server.name or "",
                            type=server_type,
                            reason=str(dl_exc)[:120],
                        ),
                        notif_id=notifier.notif_id,
                        clear_sub=True,
                        extra_detail=retry_detail,
                    )
                    failure_notified = True
                    raise

                # NeoForge は Minecraft 1.20.2+ / Java 21+ 要求のため mc_version を渡す
                java_ver_to_use = mc_version or "1.20.2"
                ok, notified = await _run_modloader_installer(
                    server=server,
                    server_type=server_type,
                    server_dir=server_dir,
                    installer_name=installer_name,
                    java_ver_to_use=java_ver_to_use,
                    version_display=neoforge_version,
                    install_task_label=f"NeoForge {neoforge_version}",
                    notify_progress_cb=_notify_progress,
                    notif_id_getter=lambda: notifier.notif_id,
                    cancel_event=job.cancel_event,
                    deadline_monotonic=deadline_monotonic,
                    require_user_jvm_args=True,
                )
                failure_notified = notified and not ok
                return ok

            elif server_type == "fabric":
                def _parse_fabric_args(jvm_args_str: str):
                    loader = installer = None
                    for part in (jvm_args_str or "").split():
                        if part.startswith("fabric_loader="):
                            loader = part.split("=", 1)[1]
                        elif part.startswith("fabric_installer="):
                            installer = part.split("=", 1)[1]
                    return loader, installer

                # EN: Prefer dedicated columns (`fabric_loader_version` / `fabric_installer_version`), falling back to `jvm_args` metadata.
                # JA: 専用カラム (fabric_loader_version / fabric_installer_version) を優先し、未設定時は jvm_args から読み取る。
                fabric_loader_ver = getattr(server, "fabric_loader_version", "") or ""
                fabric_installer_ver = getattr(server, "fabric_installer_version", "") or ""
                if not fabric_loader_ver or not fabric_installer_ver:
                    _fb_loader, _fb_installer = _parse_fabric_args(server.jvm_args)
                    fabric_loader_ver = fabric_loader_ver or _fb_loader or ""
                    fabric_installer_ver = fabric_installer_ver or _fb_installer or ""

                fabric_jar_url = await resolve_download_url(
                    "fabric",
                    mc_version,
                    loader_version=fabric_loader_ver or None,
                    installer_version=fabric_installer_ver or None,
                    client=client,
                )
                _check_cancelled()
                url_parts = urlparse(fabric_jar_url).path.strip("/").split("/")
                if len(url_parts) >= 6:
                    fabric_loader_ver = url_parts[-4]
                    fabric_installer_ver = url_parts[-3]

                logger.info("Downloading Fabric server jar from: %s", fabric_jar_url)
                task_fab_id = _create_or_reuse_download_task(
                    initial_task_id,
                    label=f"Fabric {mc_version} loader-{fabric_loader_ver}",
                    server_id=server.id,
                    detail=fabric_jar_url,
                )
                await _notify_progress(
                    1,
                    "servers.server_setup_downloading",
                    force=True,
                    server=server.display_name or server.name or "",
                    type=server_type,
                    version=f"{mc_version} loader-{fabric_loader_ver}",
                    sub_progress=0,
                    sub_label_key="tasks.phase_downloading",
                )
                reporter = _ProgressReporter(task_fab_id, detail=fabric_jar_url)
                target_jar_name = _validate_safe_filename(server.jar_file or "fabric-server.jar", "fabric-server.jar")
                target_jar = str(resolve_within(server_dir, target_jar_name))

                async def _on_fab_progress(downloaded_fab: int, total_fab: int) -> None:
                    if total_fab > 0:
                        pct = max(1, int(downloaded_fab * 100 / total_fab))
                        reporter.emit(pct)
                        await _notify_progress(
                            max(1, pct),
                            "servers.server_setup_downloading",
                            server=server.display_name or server.name or "",
                            type=server_type,
                            version=f"{mc_version} loader-{fabric_loader_ver}",
                            sub_progress=pct,
                            sub_label_key="tasks.phase_downloading",
                        )

                try:
                    await stream_url_to_file_with_resilience(
                        urls=[fabric_jar_url],
                        dest_path=target_jar,
                        server_id=server_id,
                        headers={"User-Agent": API_USER_AGENT, "Accept": "application/octet-stream, */*"},
                        validate_url_fn=_validate_safe_download_url,
                        validate_redirect_fn=_check_redirect_safety,
                        client_cls=httpx.AsyncClient,
                        cancel_event=job.cancel_event,
                        on_progress=_on_fab_progress,
                        deadline_monotonic=deadline_monotonic,
                    )
                    reporter.emit(100, force=True)
                    TaskManager.done(task_fab_id)
                except asyncio.CancelledError:
                    TaskManager.cancel(task_fab_id, "i18n:tasks.status_cancelled")
                    raise
                except Exception as exc:
                    TaskManager.error(task_fab_id, str(exc)[:200])
                    raise

                logger.info("Fabric server jar saved → %s", target_jar)

                for d in ["mods", "config"]:
                    os.makedirs(os.path.join(server_dir, d), exist_ok=True)

                with open(os.path.join(server_dir, ".fabric_versions"), "w", encoding="utf-8") as fh:
                    fh.write(f"{mc_version},{fabric_loader_ver},{fabric_installer_ver}\n")

                # 解決した Fabric バージョンを専用カラムへ永続化し、
                # jvm_args にメタ情報が残らないようにする。
                try:
                    server.fabric_loader_version = fabric_loader_ver
                    server.fabric_installer_version = fabric_installer_ver
                    # jvm_args からメタトークンを除去してクリーン化
                    server.jvm_args = " ".join(
                        t
                        for t in (server.jvm_args or "").split()
                        if not t.startswith(("fabric_loader=", "fabric_installer="))
                    )
                    async with _db_mod.AsyncSessionLocal() as session:
                        from sqlalchemy import update as _sa_update

                        await session.execute(
                            _sa_update(MinecraftServer)
                            .where(MinecraftServer.id == server.id)
                            .values(
                                fabric_loader_version=fabric_loader_ver,
                                fabric_installer_version=fabric_installer_ver,
                                jvm_args=server.jvm_args,
                            )
                        )
                        await session.commit()
                except Exception as _persist_exc:  # noqa: BLE001
                    logger.warning("Fabric meta persist failed: %s", str(_persist_exc))

                logger.info(
                    "Fabric server setup complete at %s (mc=%s loader=%s installer=%s)",
                    server_dir,
                    mc_version,
                    fabric_loader_ver,
                    fabric_installer_ver,
                )

            elif server_type == "bedrock":
                # EN: Bedrock Dedicated Server Linux binaries require x86_64 glibc; reject cleanly on Termux/bionic.
                # JA: 公式 Bedrock Dedicated Server は x86_64 glibc 前提であり、ARM + bionic の Termux では実行不可のため早期拒否する。
                if is_termux():
                    raise ValueError(_i18n_message("api.servers.bedrock_not_supported_termux"))
                is_win = platform.system().lower() == "windows"

                if bedrock_manual_url_override is not None:
                    _manual_url = bedrock_manual_url_override.strip() or None
                else:
                    _manual_url = None
                    for _part in (server.jvm_args or "").split():
                        if _part.startswith("bedrock_manual_url="):
                            _manual_url = _part.split("=", 1)[1]
                            break

                _eff_channel = (bedrock_channel or "").strip().lower()
                if _eff_channel not in ("stable", "preview"):
                    _eff_channel = "stable"
                    for _part in (server.jvm_args or "").split():
                        if _part.startswith("bedrock_channel="):
                            _parsed_ch = _part.split("=", 1)[1].strip().lower()
                            if _parsed_ch in ("stable", "preview"):
                                _eff_channel = _parsed_ch
                            break

                dl_url = await resolve_download_url(
                    "bedrock",
                    mc_version if mc_version and mc_version != "latest" else "latest",
                    bedrock_manual_url=_manual_url,
                    bedrock_channel=_eff_channel,
                    client=client,
                )
                _check_cancelled()
                if _manual_url:
                    from services.webhook_guard import validate_webhook_url

                    ok, reason = await validate_webhook_url(dl_url, resolve_dns=True)
                    if not ok:
                        raise InvalidDownloadRequestError(f"Unsafe manual Bedrock download URL: {reason}")
                _m = re.search(r"bedrock-server-([\d.]+)\.zip", dl_url)
                bedrock_version = _m.group(1) if _m else ("manual" if _manual_url else "")
                if _manual_url:
                    logger.info("Bedrock: using manual URL: %s", dl_url)

                logger.info("Downloading Bedrock server ZIP (v%s) → %s", bedrock_version, server_dir)
                task_id = _create_or_reuse_download_task(
                    initial_task_id,
                    label=f"Bedrock {bedrock_version or 'latest'}",
                    server_id=server.id,
                    detail=dl_url,
                )
                TaskManager.update(task_id, 5, dl_url)
                await _notify_progress(
                    1,
                    "servers.server_setup_downloading",
                    force=True,
                    server=server.display_name or server.name or "",
                    type=server_type,
                    version=bedrock_version,
                    sub_progress=0,
                    sub_label_key="tasks.phase_downloading",
                )
                reporter = _ProgressReporter(task_id, detail=dl_url)
                max_dl_bytes = min(
                    int(getattr(settings, "IMPORT_MAX_ARCHIVE_BYTES", settings.IMPORT_MAX_EXTRACT_BYTES)),
                    2 * 1024 * 1024 * 1024,
                )
                tmp_zip_fd, tmp_zip_path = tempfile.mkstemp(prefix="sectortail-bedrock-", suffix=".zip")
                os.close(tmp_zip_fd)
                register_temp_path(server_id, tmp_zip_path)

                async def _on_bedrock_progress(downloaded: int, total: int) -> None:
                    if total > 0:
                        ratio = downloaded / total
                        # EN: Retain headroom above 80% for archive extraction phases.
                        # JA: アーカイブ展開処理が残るためダウンロード進捗は 5〜80% の範囲で報告する。
                        pct = max(5, int(5 + ratio * 75))
                        reporter.emit(pct)
                        await _notify_progress(
                            pct,
                            "servers.server_setup_downloading",
                            server=server.display_name or server.name or "",
                            type=server_type,
                            version=bedrock_version,
                            sub_progress=max(1, int(ratio * 100)),
                            sub_label_key="tasks.phase_downloading",
                        )

                try:
                    final_url, resp_headers, _downloaded_bytes = await stream_url_to_file_with_resilience(
                        urls=[dl_url],
                        dest_path=tmp_zip_path,
                        server_id=server_id,
                        headers=dict(BROWSER_DOWNLOAD_HEADERS),
                        validate_url_fn=_validate_safe_download_url,
                        validate_redirect_fn=_check_redirect_safety,
                        client_cls=httpx.AsyncClient,
                        max_bytes=max_dl_bytes,
                        oversize_error_msg="Bedrock archive exceeds maximum allowed download size",
                        cancel_event=job.cancel_event,
                        on_progress=_on_bedrock_progress,
                        deadline_monotonic=deadline_monotonic,
                    )
                    reporter.emit(80, force=True)
                    _check_cancelled()

                    if not bedrock_version:
                        for src in [final_url, resp_headers.get("content-disposition", "")]:
                            m = re.search(r"bedrock-server-([\d.]+)\.zip", src)
                            if m:
                                bedrock_version = m.group(1)
                                break

                    TaskManager.update(task_id, 82, "i18n:tasks.phase_extracting")
                    await _notify_progress(
                        82,
                        "servers.server_setup_extracting",
                        force=True,
                        server=server.display_name or server.name or "",
                        type=server_type,
                        version=bedrock_version,
                        sub_progress=0,
                        sub_label_key="tasks.phase_extracting",
                    )

                    _preserved_configs: dict[str, bytes] = {}
                    if preserve_existing_configs:
                        for _cfg_name in ("server.properties", "allowlist.json", "permissions.json"):
                            _cfg_path = os.path.join(server_dir, _cfg_name)
                            if os.path.isfile(_cfg_path):
                                try:
                                    with open(_cfg_path, "rb") as _cf:
                                        _preserved_configs[_cfg_name] = _cf.read()
                                except OSError as _cfg_exc:
                                    logger.warning("Failed to snapshot %s before Bedrock upgrade: %s", _cfg_name, str(_cfg_exc))

                    def _extract_bedrock_zip(zip_file_path: str, dest_dir: str, tid: str) -> None:
                        TaskManager.update(tid, 85, "i18n:tasks.phase_extracting")
                        safe_extract_zip(
                            zip_file_path,
                            dest_dir,
                            max_bytes=int(settings.IMPORT_MAX_EXTRACT_BYTES),
                            max_entries=int(settings.IMPORT_MAX_ENTRIES),
                            max_ratio=int(settings.IMPORT_MAX_COMPRESSION_RATIO),
                            reject_symlinks=True,
                        )
                        TaskManager.update(tid, 98, "i18n:tasks.phase_extracting")

                    await asyncio.to_thread(_extract_bedrock_zip, tmp_zip_path, server_dir, task_id)
                    if _preserved_configs:
                        for _cfg_name, _cfg_bytes in _preserved_configs.items():
                            _cfg_path = os.path.join(server_dir, _cfg_name)
                            try:
                                with open(_cfg_path, "wb") as _cf:
                                    _cf.write(_cfg_bytes)
                            except OSError as _cfg_exc:
                                logger.warning("Failed to restore %s after Bedrock upgrade: %s", _cfg_name, str(_cfg_exc))
                    _check_cancelled()
                except asyncio.CancelledError:
                    TaskManager.cancel(task_id, "i18n:tasks.status_cancelled")
                    raise
                except Exception as exc:
                    TaskManager.error(task_id, str(exc)[:200])
                    raise
                finally:
                    if os.path.exists(tmp_zip_path):
                        try:
                            os.unlink(tmp_zip_path)
                        except OSError:
                            pass

                # ZIP 展開で上書きされた管理値 (server-port / server-portv6 / server-name) を再適用する
                try:
                    from services.server_properties import sync_server_properties

                    _props_exist = os.path.isfile(os.path.join(server_dir, "server.properties"))
                    sync_server_properties(server, create=not _props_exist)
                    logger.info(
                        "Re-synced server.properties after Bedrock ZIP extraction (server=%s, create=%s)",
                        getattr(server, "name", ""),
                        not _props_exist,
                    )
                except Exception as _sync_exc:  # noqa: BLE001
                    logger.warning("Post-extraction properties sync failed: %s", str(_sync_exc))

                TaskManager.update(task_id, 99, "i18n:tasks.phase_finalizing")
                await _notify_progress(
                    99,
                    "servers.server_setup_extracting",
                    force=True,
                    server=server.display_name or server.name or "",
                    type=server_type,
                    version=bedrock_version,
                    sub_progress=100,
                    sub_label_key="tasks.phase_extracting",
                )

                if not is_win:
                    exe_path = os.path.join(server_dir, "bedrock_server")
                    if os.path.exists(exe_path):
                        st = os.stat(exe_path)
                        os.chmod(exe_path, st.st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
                        logger.info("chmod +x applied: %s", exe_path)

                if bedrock_version:
                    with open(os.path.join(server_dir, ".bedrock_version"), "w", encoding="utf-8") as vf:
                        vf.write(bedrock_version)
                    try:
                        server._resolved_bedrock_version = bedrock_version
                    except (AttributeError, TypeError):
                        pass
                    if BEDROCK_VERSION_RE.fullmatch(bedrock_version):
                        # EN: Sync resolved Bedrock version onto the server record and DB so creation matches upgrades.
                        # JA: 新規作成直後とアップグレード後の DB 状態を揃えるため、解決済み Bedrock 版数を mc_version へも記録する。
                        mc_version = bedrock_version
                        try:
                            server.mc_version = bedrock_version
                        except (AttributeError, TypeError):
                            pass
                        if persist_resolved_version and server_id:
                            try:
                                async with _db_mod.AsyncSessionLocal() as session:
                                    from sqlalchemy import update as _sa_update

                                    await session.execute(
                                        _sa_update(MinecraftServer)
                                        .where(MinecraftServer.id == server.id)
                                        .values(mc_version=bedrock_version)
                                    )
                                    await session.commit()
                            except Exception as _persist_exc:  # noqa: BLE001
                                logger.warning("Bedrock version DB persist failed: %s", str(_persist_exc))

                logger.info("Bedrock server ready at %s (v%s)", server_dir, bedrock_version)
                TaskManager.update(task_id, 100, "i18n:tasks.status_done")
                TaskManager.done(task_id)

            else:
                raise InvalidDownloadRequestError(f"Unknown server type: {server_type}")

        if initial_task_id:
            t_init = TaskManager.get(initial_task_id)
            if t_init and t_init.status in ("running", "cancelling"):
                TaskManager.done(initial_task_id)

        logger.info("Download complete: %s", server_dir)
        await _emit_server_setup_notification(
            server=server,
            status="success",
            progress=100,
            message=_i18n_message(
                "servers.server_setup_completed",
                server=server.display_name or server.name or "",
                type=server_type,
                version=mc_version,
            ),
            notif_id=notifier.notif_id,
            clear_sub=True,
        )
        return True
    except asyncio.CancelledError:
        logger.info("Download cancelled for server %s", server.id)
        await terminate_job_subprocesses(job)
        for t in TaskManager.list_all():
            if str(t.server_id) == server_id and t.status in ("running", "cancelling"):
                TaskManager.cancel(t.id, "i18n:tasks.status_cancelled")
        await _emit_server_setup_notification(
            server=server,
            status="cancelled",
            progress=0,
            message=_i18n_message(
                "servers.server_setup_cancelled",
                server=server.display_name or server.name or "",
                type=server_type,
            ),
            notif_id=notifier.notif_id,
            clear_sub=True,
            extra_detail=retry_detail,
        )
        return False
    except DownloadTimeoutError as exc:
        logger.error("Download timeout (%s/%ss) for server %s: %s", exc.kind, exc.timeout_seconds, server.id, str(exc))
        for t in TaskManager.list_all():
            if str(t.server_id) == server_id and t.status in ("running", "cancelling"):
                TaskManager.error(t.id, str(exc)[:200])
        timeout_key = "servers.server_setup_timeout_total" if exc.kind == "total" else "servers.server_setup_timeout_stall"
        await _emit_server_setup_notification(
            server=server,
            status="failed",
            progress=0,
            message=_i18n_message(
                timeout_key,
                server=server.display_name or server.name or "",
                type=server_type,
                seconds=exc.timeout_seconds,
            ),
            notif_id=notifier.notif_id,
            clear_sub=True,
            extra_detail=retry_detail,
        )
        if raise_on_error:
            raise
        return False
    except Exception as e:  # noqa: BLE001
        logger.error("Download failed for server %s: %s", server.id, str(e))
        for t in TaskManager.list_all():
            if str(t.server_id) == server_id and t.status in ("running", "cancelling"):
                TaskManager.error(t.id, str(e)[:200])
        if not failure_notified:
            await _emit_server_setup_notification(
                server=server,
                status="failed",
                progress=0,
                message=_i18n_message(
                    "servers.server_setup_failed",
                    server=server.display_name or server.name or "",
                    type=server_type,
                    reason=str(e)[:180],
                ),
                notif_id=notifier.notif_id,
                clear_sub=True,
                extra_detail=retry_detail,
            )
        if raise_on_error:
            raise
        return False
    finally:
        cleanup_job_temp_files(server_id)
        release_active_job(server_id, job)
