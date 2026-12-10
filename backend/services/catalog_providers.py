# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Hangar (PaperMC API v1) and SpigotMC (Spiget API v2) plugin catalog search, detail, and update adapter.
JA: Hangar (PaperMC API v1) および SpigotMC (Spiget API v2) プラグインカタログの検索・詳細・更新確認アダプタ。
"""

from __future__ import annotations

import asyncio
import base64
import json
import re
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import quote

import httpx
from core.config import APP_VERSION, settings
from core.logging import get_logger

from services.path_safety import UnsafePathError, resolve_within

logger = get_logger(__name__)

HANGAR_API = "https://hangar.papermc.io/api/v1"
SPIGET_API = "https://api.spiget.org/v2"
_UPSTREAM_TIMEOUT = 10.0
_USER_AGENT = f"SectorTail/{APP_VERSION}"

_HANGAR_SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
_SPIGOT_ID_RE = re.compile(r"^\d{1,12}$")
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9_.-]+")


def validate_hangar_slug(raw_id: str) -> str:
    """
    EN: Validate a Hangar project slug strictly against path traversal and unexpected characters.
    JA: Hangar プロジェクトスラッグを検証しパストラバーサルや不正文字を拒否する。
    """
    cleaned = str(raw_id or "").strip()
    if not _HANGAR_SLUG_RE.match(cleaned) or cleaned in {".", ".."} or ".." in cleaned:
        raise ValueError("i18n:api.mods.invalid_identifier")
    return cleaned


def validate_spigot_id(raw_id: str) -> str:
    """
    EN: Validate a numeric SpigotMC / Spiget resource ID before embedding in upstream URLs.
    JA: 外部 API URL へ組み込む前に SpigotMC / Spiget リソース ID が数値形式であることを検証する。
    """
    cleaned = str(raw_id or "").strip()
    if not _SPIGOT_ID_RE.match(cleaned):
        raise ValueError("i18n:api.mods.invalid_identifier")
    return cleaned


def get_hangar_platform(server_type: str) -> str:
    """
    EN: Map SectorTail server_type to the corresponding Hangar platform identifier.
    JA: SectorTail のサーバー種別を Hangar API のプラットフォーム識別子へ対応付ける。
    """
    st = (server_type or "").strip().lower()
    if st == "velocity":
        return "VELOCITY"
    if st in {"bungeecord", "waterfall"}:
        return "WATERFALL"
    return "PAPER"


def _make_client(client_factory: Optional[Callable[..., httpx.AsyncClient]]) -> httpx.AsyncClient:
    if client_factory is not None:
        return client_factory(timeout=_UPSTREAM_TIMEOUT)
    return httpx.AsyncClient(timeout=_UPSTREAM_TIMEOUT)


def _normalize_hangar_avatar(raw_url: Any) -> Optional[str]:
    text = str(raw_url or "").strip()
    if not text:
        return None
    if text.startswith("https://"):
        return text
    if text.startswith("/"):
        return f"https://hangar.papermc.io{text}"
    return None


def _normalize_spigot_icon(icon_obj: Any) -> Optional[str]:
    if not isinstance(icon_obj, dict):
        return None
    raw_url = str(icon_obj.get("url") or "").strip()
    if raw_url.startswith("https://"):
        return raw_url
    if raw_url.startswith("http://"):
        return f"https://{raw_url[7:]}"
    if raw_url:
        return f"https://www.spigotmc.org/{raw_url.lstrip('/')}"
    raw_data = str(icon_obj.get("data") or "").strip()
    if raw_data and len(raw_data) < 65536:
        return raw_data if raw_data.startswith("data:image/") else f"data:image/png;base64,{raw_data}"
    return None


def _is_spigot_external_or_paid(resource: dict[str, Any]) -> bool:
    if bool(resource.get("premium")) or bool(resource.get("external")):
        return True
    file_info = resource.get("file") if isinstance(resource.get("file"), dict) else {}
    ftype = str(file_info.get("type") or "").strip().lower()
    if ftype == "external" or bool(file_info.get("externalUrl")):
        return True
    return False


def _sanitize_jar_filename(title: str, version_label: str, fallback: str) -> str:
    base = _SAFE_FILENAME_RE.sub("-", (title or fallback).strip()).strip(".-") or fallback
    ver = _SAFE_FILENAME_RE.sub("-", (version_label or "").strip()).strip(".-")
    joined = f"{base}-{ver}" if ver else base
    return f"{joined[:80]}.jar"


# ────────────────────────────────────────────────────────────
# EN: Hangar (PaperMC API v1) search, detail, and dependency adapter
# JA: Hangar (PaperMC API v1) 検索・詳細・依存解決アダプタ
# ────────────────────────────────────────────────────────────
async def search_hangar(
    query: str,
    *,
    server_type: str,
    version: Optional[str] = None,
    sort: str = "relevance",
    limit: int = 50,
    offset: int = 0,
    client_factory: Optional[Callable[..., httpx.AsyncClient]] = None,
) -> dict[str, Any]:
    """
    EN: Search Hangar projects compatible with the target server platform and Minecraft version.
    JA: 対象サーバーのプラットフォームおよび Minecraft バージョンに適合する Hangar プロジェクトを検索する。
    """
    platform = get_hangar_platform(server_type)
    sort_map = {
        "relevance": "-stars",
        "downloads": "-downloads",
        "updated": "-updated",
        "newest": "-newest",
    }
    params: dict[str, Any] = {
        "limit": min(max(limit, 1), 50),
        "offset": max(offset, 0),
        "sort": sort_map.get(sort, "-stars"),
        "platform": platform,
    }
    if query:
        params["query"] = query
    if version:
        params["version"] = version

    async with _make_client(client_factory) as client:
        resp = await client.get(f"{HANGAR_API}/projects", params=params, headers={"User-Agent": _USER_AGENT})
        resp.raise_for_status()
        data = resp.json()

    hits: list[dict[str, Any]] = []
    for item in data.get("result") or []:
        ns = item.get("namespace") if isinstance(item.get("namespace"), dict) else {}
        slug = str(ns.get("slug") or item.get("name") or "")
        owner = str(ns.get("owner") or "")
        stats = item.get("stats") if isinstance(item.get("stats"), dict) else {}
        hits.append(
            {
                "id": slug,
                "provider": "hangar",
                "project_type": "plugin",
                "slug": slug,
                "title": item.get("name") or slug,
                "description": item.get("description") or "",
                "author": owner,
                "downloads": int(stats.get("downloads") or 0),
                "icon_url": _normalize_hangar_avatar(item.get("avatarUrl")),
                "supported_versions": [],
                "loaders": [platform.lower()],
                "external_only": False,
                "premium": False,
            }
        )

    pagination = data.get("pagination") if isinstance(data.get("pagination"), dict) else {}
    return {"hits": hits, "total": int(pagination.get("count") or len(hits))}


async def get_hangar_details(
    slug: str,
    *,
    server_type: str,
    mc_version: str = "",
    client_factory: Optional[Callable[..., httpx.AsyncClient]] = None,
) -> dict[str, Any]:
    """
    EN: Fetch Hangar project metadata and platform-filtered version releases.
    JA: Hangar プロジェクト詳細およびプラットフォーム適合済みバージョン一覧を取得する。
    """
    clean_slug = validate_hangar_slug(slug)
    platform = get_hangar_platform(server_type)

    async with _make_client(client_factory) as client:
        p_resp = await client.get(f"{HANGAR_API}/projects/{clean_slug}", headers={"User-Agent": _USER_AGENT})
        p_resp.raise_for_status()
        proj = p_resp.json()

        v_params: dict[str, Any] = {"platform": platform, "limit": 25}
        if mc_version and platform != "VELOCITY":
            v_params["platformVersion"] = mc_version
        v_resp = await client.get(
            f"{HANGAR_API}/projects/{clean_slug}/versions",
            params=v_params,
            headers={"User-Agent": _USER_AGENT},
        )
        v_resp.raise_for_status()
        versions_raw = (v_resp.json() or {}).get("result") or []

    ns = proj.get("namespace") if isinstance(proj.get("namespace"), dict) else {}
    owner = str(ns.get("owner") or "")
    proj_slug = str(ns.get("slug") or clean_slug)
    stats = proj.get("stats") if isinstance(proj.get("stats"), dict) else {}
    website_url = f"https://hangar.papermc.io/{owner}/{proj_slug}" if owner else f"https://hangar.papermc.io/{proj_slug}"

    normalized_versions: list[dict[str, Any]] = []
    for v in versions_raw:
        downloads_map = v.get("downloads") if isinstance(v.get("downloads"), dict) else {}
        dl_info = downloads_map.get(platform) or (next(iter(downloads_map.values()), {}) if downloads_map else {})
        file_info = dl_info.get("fileInfo") if isinstance(dl_info.get("fileInfo"), dict) else {}
        dl_url = dl_info.get("downloadUrl") or None
        ext_url = dl_info.get("externalUrl") or None

        channel_name = str(((v.get("channel") or {}).get("name") or "release")).lower()
        ver_type = "release" if "release" in channel_name else ("beta" if "beta" in channel_name else "alpha")
        plat_deps = v.get("platformDependencies") if isinstance(v.get("platformDependencies"), dict) else {}
        game_versions = list(plat_deps.get(platform) or [])
        plugin_deps_map = v.get("pluginDependencies") if isinstance(v.get("pluginDependencies"), dict) else {}
        deps = [
            {
                "project_id": str(d.get("name") or ""),
                "dependency_type": "required" if d.get("required") else "optional",
            }
            for d in (plugin_deps_map.get(platform) or [])
            if isinstance(d, dict) and d.get("name")
        ]

        v_name = str(v.get("name") or "")
        fname = str(file_info.get("name") or _sanitize_jar_filename(proj_slug, v_name, proj_slug))
        v_stats = v.get("stats") if isinstance(v.get("stats"), dict) else {}

        normalized_versions.append(
            {
                "id": str(v.get("id") or v_name),
                "name": v_name,
                "version_number": v_name,
                "version_type": ver_type,
                "game_versions": game_versions,
                "loaders": [platform.lower()],
                "downloads": int(v_stats.get("totalDownloads") or 0),
                "changelog": str(v.get("description") or "")[:2000],
                "date_published": v.get("createdAt"),
                "dependencies": deps,
                "external_only": bool(ext_url and not dl_url),
                "files": [
                    {
                        "url": dl_url,
                        "filename": fname,
                        "size": int(file_info.get("sizeBytes") or 0) or None,
                        "primary": True,
                        "downloadable": bool(dl_url),
                    }
                ],
            }
        )

    return {
        "id": proj_slug,
        "provider": "hangar",
        "project_type": "plugin",
        "title": proj.get("name") or proj_slug,
        "description": proj.get("description") or "",
        "body": str(proj.get("mainPageContent") or proj.get("description") or ""),
        "author": owner,
        "downloads": int(stats.get("downloads") or 0),
        "icon_url": _normalize_hangar_avatar(proj.get("avatarUrl")),
        "website_url": website_url,
        "external_only": False,
        "premium": False,
        "versions": normalized_versions,
    }


async def resolve_hangar_dependencies(
    dependencies: list[dict[str, Any]],
    *,
    server_type: str,
    mc_version: str,
    installed_names: set[str],
    client_factory: Optional[Callable[..., httpx.AsyncClient]] = None,
) -> list[dict[str, Any]]:
    """
    EN: Resolve Hangar plugin dependencies to downloadable release files where hosted on Hangar.
    JA: Hangar プラグインの依存プラグインを解決し、直接配布されているファイルの取得情報を返す。
    """
    resolved: list[dict[str, Any]] = []
    seen: set[str] = set()
    for dep in dependencies[:15]:
        name = str(dep.get("project_id") or dep.get("name") or "").strip()
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        try:
            slug = validate_hangar_slug(name)
            detail = await get_hangar_details(
                slug,
                server_type=server_type,
                mc_version=mc_version,
                client_factory=client_factory,
            )
        except Exception:  # noqa: BLE001
            continue
        versions = detail.get("versions") or []
        if not versions:
            continue
        first_ver = versions[0]
        files = first_ver.get("files") or []
        primary = files[0] if files else {}
        fname = str(primary.get("filename") or "")
        clean_fname = re.sub(r"\.(jar|disabled|old)$", "", fname.lower())
        is_installed = (
            fname.lower() in installed_names
            or clean_fname in installed_names
            or slug.lower() in installed_names
        )
        resolved.append(
            {
                "project_id": slug,
                "version_id": first_ver.get("id"),
                "title": detail.get("title") or slug,
                "filename": fname,
                "file_url": primary.get("url"),
                "type": dep.get("dependency_type", "required"),
                "already_installed": is_installed,
            }
        )
    return resolved


# ────────────────────────────────────────────────────────────
# EN: SpigotMC (Spiget API v2) search and safe detail adapter
# JA: SpigotMC (Spiget API v2) 検索・安全詳細取得アダプタ
# ────────────────────────────────────────────────────────────
async def search_spigotmc(
    query: str,
    *,
    sort: str = "relevance",
    limit: int = 50,
    offset: int = 0,
    client_factory: Optional[Callable[..., httpx.AsyncClient]] = None,
) -> dict[str, Any]:
    """
    EN: Search SpigotMC resources via Spiget API v2 while marking paid and external-only entries safely.
    JA: Spiget API v2 を用いて SpigotMC リソースを検索し、有料・外部配布リソースを明確に識別する。
    """
    size = min(max(limit, 1), 50)
    page = (max(offset, 0) // size) + 1
    sort_map = {
        "relevance": "-downloads",
        "downloads": "-downloads",
        "updated": "-updateDate",
        "newest": "-releaseDate",
    }
    params: dict[str, Any] = {
        "size": size,
        "page": page,
        "sort": sort_map.get(sort, "-downloads"),
        "fields": "id,name,tag,author,downloads,premium,external,file,icon,testedVersions",
    }

    async with _make_client(client_factory) as client:
        if query:
            endpoint = f"{SPIGET_API}/search/resources/{quote(query, safe='')}"
        else:
            endpoint = f"{SPIGET_API}/resources"
        resp = await client.get(endpoint, params=params, headers={"User-Agent": _USER_AGENT})
        if resp.status_code == 404 and query:
            return {"hits": [], "total": 0}
        resp.raise_for_status()
        items = resp.json()
        page_count_hdr = resp.headers.get("X-Page-Count")

    if not isinstance(items, list):
        items = []

    hits: list[dict[str, Any]] = []
    for r in items:
        if not isinstance(r, dict) or not r.get("id"):
            continue
        rid = str(r["id"])
        author_obj = r.get("author") if isinstance(r.get("author"), dict) else {}
        ext_only = _is_spigot_external_or_paid(r)
        hits.append(
            {
                "id": rid,
                "provider": "spigotmc",
                "project_type": "plugin",
                "slug": rid,
                "title": r.get("name") or f"Resource {rid}",
                "description": r.get("tag") or "",
                "author": str(author_obj.get("name") or ""),
                "downloads": int(r.get("downloads") or 0),
                "icon_url": _normalize_spigot_icon(r.get("icon")),
                "supported_versions": list(r.get("testedVersions") or []),
                "loaders": ["spigot"],
                "external_only": ext_only,
                "premium": bool(r.get("premium")),
            }
        )

    if page_count_hdr and str(page_count_hdr).isdigit():
        total = int(page_count_hdr) * size
    else:
        total = max(offset + len(hits), offset + (size if len(hits) == size else len(hits)))
    return {"hits": hits, "total": total}


def _decode_spiget_description(raw_desc: Any) -> str:
    text = str(raw_desc or "").strip()
    if not text:
        return ""
    try:
        decoded = base64.b64decode(text, validate=False).decode("utf-8", errors="replace")
        return decoded
    except Exception:  # noqa: BLE001
        return text


async def get_spigotmc_details(
    resource_id: str,
    *,
    client_factory: Optional[Callable[..., httpx.AsyncClient]] = None,
) -> dict[str, Any]:
    """
    EN: Fetch SpigotMC resource metadata and restrict direct downloads strictly to free Spigot-hosted JARs.
    JA: SpigotMC リソース詳細を取得し、有料または外部サイト配布の場合は公式ページ誘導のみ許可する。
    """
    rid = validate_spigot_id(resource_id)
    website_url = f"https://www.spigotmc.org/resources/{rid}/"

    async with _make_client(client_factory) as client:
        r_resp = await client.get(f"{SPIGET_API}/resources/{rid}", headers={"User-Agent": _USER_AGENT})
        r_resp.raise_for_status()
        proj = r_resp.json()

        v_resp = await client.get(
            f"{SPIGET_API}/resources/{rid}/versions",
            params={"size": 20, "sort": "-id"},
            headers={"User-Agent": _USER_AGENT},
        )
        versions_raw = v_resp.json() if v_resp.status_code == 200 and isinstance(v_resp.json(), list) else []

        author_obj = proj.get("author") if isinstance(proj.get("author"), dict) else {}
        author_name = str(author_obj.get("name") or "")
        if not author_name and author_obj.get("id"):
            try:
                a_resp = await client.get(
                    f"{SPIGET_API}/authors/{int(author_obj['id'])}",
                    headers={"User-Agent": _USER_AGENT},
                )
                if a_resp.status_code == 200:
                    author_name = str((a_resp.json() or {}).get("name") or "")
            except Exception:  # noqa: BLE001
                pass

    is_premium = bool(proj.get("premium"))
    external_only = _is_spigot_external_or_paid(proj)
    title = str(proj.get("name") or f"Resource {rid}")
    file_info = proj.get("file") if isinstance(proj.get("file"), dict) else {}
    body_html = _decode_spiget_description(proj.get("description")) or str(proj.get("tag") or "")

    versions: list[dict[str, Any]] = []
    for idx, v in enumerate(versions_raw):
        if not isinstance(v, dict):
            continue
        vid = str(v.get("id") or idx)
        v_name = str(v.get("name") or vid)
        dl_url = None if external_only else f"{SPIGET_API}/resources/{rid}/versions/{vid}/download"
        fname = _sanitize_jar_filename(title, v_name, f"spigot-{rid}")
        versions.append(
            {
                "id": vid,
                "name": v_name,
                "version_number": v_name,
                "version_type": "release",
                "game_versions": list(proj.get("testedVersions") or []),
                "loaders": ["spigot"],
                "downloads": int(v.get("downloads") or 0),
                "changelog": "",
                "date_published": v.get("releaseDate"),
                "dependencies": [],
                "external_only": external_only,
                "files": [
                    {
                        "url": dl_url,
                        "filename": fname,
                        "size": None,
                        "primary": True,
                        "downloadable": bool(dl_url),
                    }
                ],
            }
        )

    if not versions and file_info:
        dl_url = None if external_only else f"{SPIGET_API}/resources/{rid}/download"
        versions.append(
            {
                "id": str(proj.get("version", {}).get("id") or "latest")
                if isinstance(proj.get("version"), dict)
                else "latest",
                "name": "latest",
                "version_number": "latest",
                "version_type": "release",
                "game_versions": list(proj.get("testedVersions") or []),
                "loaders": ["spigot"],
                "downloads": int(proj.get("downloads") or 0),
                "changelog": "",
                "dependencies": [],
                "external_only": external_only,
                "files": [
                    {
                        "url": dl_url,
                        "filename": _sanitize_jar_filename(title, "latest", f"spigot-{rid}"),
                        "size": None,
                        "primary": True,
                        "downloadable": bool(dl_url),
                    }
                ],
            }
        )

    return {
        "id": rid,
        "provider": "spigotmc",
        "project_type": "plugin",
        "title": title,
        "description": proj.get("tag") or "",
        "body": body_html,
        "author": author_name,
        "downloads": int(proj.get("downloads") or 0),
        "icon_url": _normalize_spigot_icon(proj.get("icon")),
        "website_url": website_url,
        "external_only": external_only,
        "premium": is_premium,
        "versions": versions,
    }


# ────────────────────────────────────────────────────────────
# EN: Per-server catalog provenance storage and update checks
# JA: サーバー別カタログ導入由来メタデータ保存および更新チェック
# ────────────────────────────────────────────────────────────
def _provenance_file(server_id: str) -> Path:
    base_dir = Path(settings.DATA_DIR or "./data") / "mod_provenance"
    safe_name = _SAFE_FILENAME_RE.sub("_", str(server_id or "").strip()).strip("._") or "default"
    return resolve_within(base_dir, f"{safe_name}.json")


def load_artifact_provenance(server_id: str) -> dict[str, dict[str, Any]]:
    """
    EN: Load recorded catalog provenance metadata mapping installed filenames to upstream provider IDs.
    JA: サーバーへ導入済みファイルの外部カタログ由来（プロバイダ・ID・バージョン）マップを読み込む。
    """
    try:
        path = _provenance_file(server_id)
    except UnsafePathError:
        return {}
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def record_artifact_provenance(
    server_id: str,
    filename: str,
    *,
    provider: str,
    project_id: Optional[str],
    version_id: Optional[str] = None,
    version_number: Optional[str] = None,
) -> None:
    """
    EN: Persist Hangar or SpigotMC origin metadata alongside installed artifact filename for update checks.
    JA: Hangar または SpigotMC から導入したファイル名に紐づくプロジェクト・バージョン由来のメタデータを記録する。
    """
    if provider not in {"hangar", "spigotmc"} or not project_id:
        return
    try:
        path = _provenance_file(server_id)
    except UnsafePathError:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    current = load_artifact_provenance(server_id)
    current[filename] = {
        "provider": provider,
        "project_id": str(project_id),
        "version_id": str(version_id or ""),
        "version_number": str(version_number or ""),
    }
    path.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")


async def check_catalog_updates(
    server: Any,
    filenames: list[str],
    *,
    client_factory: Optional[Callable[..., httpx.AsyncClient]] = None,
) -> dict[str, dict[str, Any]]:
    """
    EN: Check updates for installed Hangar and SpigotMC plugins bounded by bounded concurrency and timeouts.
    JA: 導入由来が Hangar / SpigotMC であるプラグインについて並列数制限・タイムアウト付きで更新有無を検査する。
    """
    provenance = load_artifact_provenance(str(getattr(server, "id", "") or ""))
    if not provenance:
        return {}

    st = str(getattr(server, "server_type", "") or "").lower()
    mc_version = str(getattr(server, "mc_version", "") or "")
    sem = asyncio.Semaphore(4)
    results: dict[str, dict[str, Any]] = {}

    async def _check_one(fname: str) -> None:
        meta = provenance.get(fname)
        if not isinstance(meta, dict):
            return
        prov = str(meta.get("provider") or "")
        pid = str(meta.get("project_id") or "")
        cur_vid = str(meta.get("version_id") or "")
        cur_ver = str(meta.get("version_number") or "")
        if prov not in {"hangar", "spigotmc"} or not pid:
            return
        async with sem:
            try:
                if prov == "hangar":
                    detail = await get_hangar_details(
                        pid,
                        server_type=st,
                        mc_version=mc_version,
                        client_factory=client_factory,
                    )
                else:
                    detail = await get_spigotmc_details(pid, client_factory=client_factory)
                versions = detail.get("versions") or []
                if not versions:
                    results[fname] = {"status": "latest"}
                    return
                latest = versions[0]
                latest_id = str(latest.get("id") or "")
                latest_num = str(latest.get("version_number") or latest.get("name") or latest_id)
                is_newer = (bool(cur_vid) and latest_id != cur_vid) or (bool(cur_ver) and latest_num != cur_ver)
                if not is_newer:
                    results[fname] = {"status": "latest"}
                    return
                files = latest.get("files") or []
                primary = files[0] if files else {}
                results[fname] = {
                    "status": "update_available",
                    "version": latest_num,
                    "file_url": primary.get("url"),
                    "new_filename": primary.get("filename"),
                    "provider": prov,
                    "project_id": pid,
                    "version_id": latest_id,
                    "external_only": bool(latest.get("external_only") or not primary.get("url")),
                    "website_url": detail.get("website_url"),
                }
            except Exception:  # noqa: BLE001
                results[fname] = {"status": "check_failed"}

    await asyncio.gather(*(_check_one(f) for f in filenames if f in provenance))
    return results
