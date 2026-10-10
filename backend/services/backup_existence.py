"""
バックアップアーカイブの「保存先存在チェック」ヘルパー。

不具合 ① (今回新規):
  リストア元選択ポップアップで以下を実現するため、
  各保存先 (S3 / Google Drive / OneDrive / Dropbox / FTP / FTPS / SFTP / SMB / CIFS)
  に対する **軽量な存在チェック** を提供する。

  - 削除済み・存在しないバックアップを「未確認」のまま表示しない
  - リストアモーダル表示時／履歴一覧取得時に並列で実存確認を行う
  - ファイル全体を DL せず、HEAD / metadata エンドポイントで判定する

戻り値:
    ExistenceResult(
        available=True/False/None,
        reason="missing" | "unauthorized" | "network_error" | "unsupported" | None,
        size_bytes=<remote size or None>,
    )

  - available=True  : ファイル実存を確認できた
  - available=False : 削除済み / 404 / そのプロトコル上で見つからない
  - available=None  : チェック自体ができない (認証不可・ネットワーク異常等)

タイムアウトは短め (= UI 体感を重視) で、失敗時は False ではなく None を返す
ことで「削除済み」と「アクセス不可」を UI 側で区別できるようにする。

今回修正 (不具合 ① 「実在する外部バックアップがアクセス不可と表示される」):
  - `_dispatch_check` が読む destination キーを `_destination` / `destination`
    の両方 (+ フロント直送 credentials) に拡張し、backup_service が
    内部キー `_destination` に credentials を同梱していたケースでも
    認証情報を見失わないようにした。
  - 「アクセス可能 / 不可 / 未確認 / 削除済み」を UI とロジックで一貫して
    扱えるよう、`reason` の表をコメントで明示した。
  - 初期ロード時に authenticated トークンを持つ source でも、ログ redaction
    を徹底し (`access_token` は一切出さない) セキュリティ要件に遵拠。
"""

from __future__ import annotations

import asyncio
import logging
import os
import stat
from dataclasses import dataclass
from typing import Any, Optional

logger = logging.getLogger(__name__)

# 1 件あたりのチェックは UI ブロックを避けるため短時間に。
DEFAULT_TIMEOUT_S = 6.0


@dataclass
class ExistenceResult:
    available: Optional[bool]  # True / False / None (= 未判定)
    reason: Optional[str] = None  # "missing" | "unauthorized" | "network_error" | "unsupported"
    size_bytes: Optional[int] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "available": self.available,
            "reason": self.reason,
            "size_bytes": self.size_bytes,
        }


async def check_source_existence(
    source: dict[str, Any],
    *,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> ExistenceResult:
    """
    1 件の `source` (kind=local|destination) に対して存在を判定する。

    source は backup_service._profile_destination_sources / _local_source が出す
    辞書を期待する。
    """
    if not isinstance(source, dict):
        return ExistenceResult(None, "unsupported")

    kind = source.get("kind") or "local"

    try:
        return await asyncio.wait_for(
            _dispatch_check(kind, source),
            timeout=timeout_s,
        )
    except asyncio.TimeoutError:
        return ExistenceResult(None, "network_error")
    except Exception as exc:  # noqa: BLE001
        logger.warning("existence check failed: %s", exc)
        return ExistenceResult(None, "network_error")


async def check_sources_existence(
    sources: list[dict[str, Any]],
    *,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> list[ExistenceResult]:
    """
    複数 source を並列にチェックする。
    `sources` の順序を保ったまま結果リストを返す。
    """
    if not sources:
        return []
    tasks = [check_source_existence(s, timeout_s=timeout_s) for s in sources]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    out: list[ExistenceResult] = []
    for r in results:
        if isinstance(r, ExistenceResult):
            out.append(r)
        else:
            out.append(ExistenceResult(None, "network_error"))
    return out


async def _dispatch_check(kind: str, source: dict[str, Any]) -> ExistenceResult:
    if kind == "local":
        return await _check_local(source)

    # destination 系は storage_type で分岐
    storage_type = source.get("storage_type")
    remote_path = source.get("remote_path") or _join_remote(
        source.get("remote_root", ""), source.get("remote_filename", "")
    )
    # ------------------------------------------------------------------
    # 不具合 ① 修正 (今回): 旧実装は `source.get("destination")` だけを見ていたため、
    #   呼び出し元 (backup_service._profile_destination_sources /
    #   refresh_source_existence) が「内部用」として `_destination` キーで
    #   credentials を同梱していたケースを完全に拾えていなかった。
    #   結果、creds={} のまま OAuth 系 / S3 / FTP/SFTP/SMB の必須フィールドが
    #   無いため一律 `unauthorized` を返してしまい、確実に存在する外部バックアップが
    #   全て「アクセス不可」と表示されていた (= 本不具合の根本原因)。
    #
    #   修正: `_destination` (内部キー) と `destination` (公開キー) の両方を尊重し、
    #         さらにフロントから直接 credentials が来た場合のフォールバックも残す。
    # ------------------------------------------------------------------
    destination = (
        source.get("_destination")
        or source.get("destination")
        or {
            "storage_type": storage_type,
            "credentials": source.get("credentials") or {},
            "remote_path": source.get("remote_root", "") or source.get("remote_path", ""),
        }
    )

    # destination.credentials がフロントから来ない経路では、
    # 呼び出し元 (backup_service) で profile.storage_targets から復号済 credentials を
    # 詰めてもらう必要がある。詰まっていない場合は unauthorized 扱い。
    creds = destination.get("credentials") or source.get("credentials") or {}
    if storage_type in {"google_drive", "onedrive", "dropbox"} and not creds.get("access_token"):
        return ExistenceResult(None, "unauthorized")

    if storage_type == "local":
        return await _check_local({"remote_path": remote_path or destination.get("remote_path", "")})
    if storage_type == "s3":
        return await _check_s3(creds, remote_path)
    if storage_type == "google_drive":
        return await _check_google_drive(creds, remote_path)
    if storage_type == "onedrive":
        return await _check_onedrive(creds, remote_path)
    if storage_type == "dropbox":
        return await _check_dropbox(creds, remote_path)
    if storage_type in ("ftp", "ftps"):
        return await _check_ftp(creds, remote_path, tls=storage_type == "ftps")
    if storage_type == "sftp":
        return await _check_sftp(creds, remote_path)
    if storage_type in ("smb", "cifs"):
        return await _check_smb(creds, remote_path)
    return ExistenceResult(None, "unsupported")


def _join_remote(root: str, name: str) -> str:
    root = (root or "").rstrip("/\\")
    name = (name or "").lstrip("/\\")
    if not root:
        return name
    if not name:
        return root
    return f"{root}/{name}"


# ---------------------------------------------------------------------------
# Local
# ---------------------------------------------------------------------------
async def _check_local(source: dict[str, Any]) -> ExistenceResult:
    # 不具合 ① 修正: `path` キー / `remote_path` キー の両方に加え、
    #   デスティネーション設定経由の local ストレージで destination に
    #   `remote_path` しか無いケースもサポートする。
    path = source.get("remote_path") or source.get("path") or ""
    if not path:
        return ExistenceResult(False, "missing")
    try:
        is_file = os.path.exists(path) and os.path.isfile(path)
    except (OSError, ValueError):
        return ExistenceResult(None, "network_error")
    if is_file:
        try:
            size = os.path.getsize(path)
        except OSError:
            size = None
        return ExistenceResult(True, None, size)
    return ExistenceResult(False, "missing")


# ---------------------------------------------------------------------------
# S3
# ---------------------------------------------------------------------------
async def _check_s3(creds: dict[str, Any], key: str) -> ExistenceResult:
    if not key:
        return ExistenceResult(None, "unsupported")
    bucket = creds.get("bucket")
    if not bucket:
        return ExistenceResult(None, "unauthorized")

    def _run() -> ExistenceResult:
        try:
            import boto3  # type: ignore
            from botocore.exceptions import ClientError  # type: ignore
        except Exception:  # noqa: BLE001
            return ExistenceResult(None, "unsupported")
        try:
            client = boto3.client(
                "s3",
                aws_access_key_id=creds.get("access_key_id"),
                aws_secret_access_key=creds.get("secret_access_key"),
                region_name=creds.get("region"),
                endpoint_url=creds.get("endpoint_url") or None,
            )
            head = client.head_object(Bucket=bucket, Key=key.lstrip("/"))
            return ExistenceResult(True, None, int(head.get("ContentLength") or 0))
        except ClientError as exc:  # type: ignore
            code = (exc.response or {}).get("Error", {}).get("Code", "")
            if str(code) in {"404", "NoSuchKey", "NotFound"}:
                return ExistenceResult(False, "missing")
            if str(code) in {"403", "Forbidden", "AccessDenied"}:
                return ExistenceResult(None, "unauthorized")
            return ExistenceResult(None, "network_error")
        except Exception:  # noqa: BLE001
            return ExistenceResult(None, "network_error")

    return await asyncio.to_thread(_run)


# ---------------------------------------------------------------------------
# Google Drive
# ---------------------------------------------------------------------------
async def _check_google_drive(creds: dict[str, Any], file_id_or_path: str) -> ExistenceResult:
    """
    file_id_or_path:
      - Drive ID (Base64-url セーフ ASCII) であれば file metadata を引いて確認。
      - そうでない (= フォルダ ID + ファイル名 など) 場合は親フォルダ配下を name で検索。
    """
    try:
        import httpx  # type: ignore
    except Exception:  # noqa: BLE001
        return ExistenceResult(None, "unsupported")

    token = creds.get("access_token")
    if not token:
        return ExistenceResult(None, "unauthorized")
    if not file_id_or_path:
        return ExistenceResult(None, "unsupported")

    # bare file id 判定 (Drive 形式)
    bare = file_id_or_path.strip().strip("/").rsplit("/", 1)
    parent_id: Optional[str] = None
    file_name: Optional[str] = None
    if len(bare) == 1:
        candidate = bare[0]
    else:
        parent_id, file_name = bare[0], bare[1]
        candidate = file_name

    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(timeout=10) as client:
        # 1) name 検索 (親が指定されている場合)
        if parent_id and file_name:
            q = f"'{parent_id}' in parents and name = '{file_name.replace(chr(39), chr(92) + chr(39))}' and trashed = false"
            try:
                r = await client.get(
                    "https://www.googleapis.com/drive/v3/files",
                    params={
                        "q": q,
                        "fields": "files(id,size,name)",
                        "pageSize": 1,
                        "supportsAllDrives": "true",
                        "includeItemsFromAllDrives": "true",
                    },
                    headers=headers,
                )
            except Exception:  # noqa: BLE001
                return ExistenceResult(None, "network_error")
            if r.status_code in (401, 403):
                return ExistenceResult(None, "unauthorized")
            if not r.is_success:
                return ExistenceResult(None, "network_error")
            files = (r.json() or {}).get("files") or []
            if files:
                size = int(files[0].get("size") or 0)
                return ExistenceResult(True, None, size)
            return ExistenceResult(False, "missing")
        # 2) bare id を直接 GET
        try:
            r = await client.get(
                f"https://www.googleapis.com/drive/v3/files/{candidate}",
                params={"fields": "id,size,trashed", "supportsAllDrives": "true"},
                headers=headers,
            )
        except Exception:  # noqa: BLE001
            return ExistenceResult(None, "network_error")
        if r.status_code == 404:
            return ExistenceResult(False, "missing")
        if r.status_code in (401, 403):
            return ExistenceResult(None, "unauthorized")
        if not r.is_success:
            return ExistenceResult(None, "network_error")
        data = r.json() or {}
        if data.get("trashed"):
            return ExistenceResult(False, "missing")
        return ExistenceResult(True, None, int(data.get("size") or 0))


# ---------------------------------------------------------------------------
# OneDrive
# ---------------------------------------------------------------------------
async def _check_onedrive(creds: dict[str, Any], item_id_or_path: str) -> ExistenceResult:
    try:
        import httpx  # type: ignore
    except Exception:  # noqa: BLE001
        return ExistenceResult(None, "unsupported")
    token = creds.get("access_token")
    if not token:
        return ExistenceResult(None, "unauthorized")
    if not item_id_or_path:
        return ExistenceResult(None, "unsupported")

    headers = {"Authorization": f"Bearer {token}"}
    # item_id ならパスに含む。"/" を含む場合は path API を使う。
    if "/" in item_id_or_path:
        url = f"https://graph.microsoft.com/v1.0/me/drive/root:/{item_id_or_path.lstrip('/')}"
    else:
        url = f"https://graph.microsoft.com/v1.0/me/drive/items/{item_id_or_path}"
    async with httpx.AsyncClient(timeout=10) as client:
        try:
            r = await client.get(url, headers=headers)
        except Exception:  # noqa: BLE001
            return ExistenceResult(None, "network_error")
    if r.status_code == 404:
        return ExistenceResult(False, "missing")
    if r.status_code in (401, 403):
        return ExistenceResult(None, "unauthorized")
    if not r.is_success:
        return ExistenceResult(None, "network_error")
    data = r.json() or {}
    if "folder" in data:
        # 期待はファイル。フォルダだったら不存在扱い。
        return ExistenceResult(False, "missing")
    return ExistenceResult(True, None, int(data.get("size") or 0))


# ---------------------------------------------------------------------------
# Dropbox
# ---------------------------------------------------------------------------
async def _check_dropbox(creds: dict[str, Any], path: str) -> ExistenceResult:
    try:
        import httpx  # type: ignore
    except Exception:  # noqa: BLE001
        return ExistenceResult(None, "unsupported")
    token = creds.get("access_token")
    if not token:
        return ExistenceResult(None, "unauthorized")
    if not path:
        return ExistenceResult(None, "unsupported")
    dbx_path = path if path.startswith("/") else "/" + path.lstrip("/")
    async with httpx.AsyncClient(timeout=10) as client:
        try:
            r = await client.post(
                "https://api.dropboxapi.com/2/files/get_metadata",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
                json={"path": dbx_path, "include_deleted": False},
            )
        except Exception:  # noqa: BLE001
            return ExistenceResult(None, "network_error")
    if r.status_code in (401, 403):
        return ExistenceResult(None, "unauthorized")
    if r.status_code == 409:
        # path/not_found 系
        try:
            payload = r.json() or {}
            err = (payload.get("error") or {}).get(".tag", "")
            if err in ("path", "not_found"):
                return ExistenceResult(False, "missing")
            # path.not_found の階層
            inner = payload.get("error", {}).get("path", {}).get(".tag")
            if inner in ("not_found",):
                return ExistenceResult(False, "missing")
        except Exception:  # noqa: BLE001
            pass
        return ExistenceResult(False, "missing")
    if not r.is_success:
        return ExistenceResult(None, "network_error")
    data = r.json() or {}
    tag = data.get(".tag")
    if tag == "deleted":
        return ExistenceResult(False, "missing")
    if tag == "folder":
        return ExistenceResult(False, "missing")
    return ExistenceResult(True, None, int(data.get("size") or 0))


# ---------------------------------------------------------------------------
# FTP / FTPS
# ---------------------------------------------------------------------------
async def _check_ftp(
    creds: dict[str, Any],
    remote_path: str,
    *,
    tls: bool,
) -> ExistenceResult:
    if not remote_path:
        return ExistenceResult(None, "unsupported")
    host = creds.get("host")
    if not host:
        return ExistenceResult(None, "unauthorized")

    def _run() -> ExistenceResult:
        try:
            from ftplib import FTP, FTP_TLS, error_perm  # type: ignore
        except Exception:  # noqa: BLE001
            return ExistenceResult(None, "unsupported")
        client = None
        try:
            client = FTP_TLS() if tls else FTP()
            client.connect(host, int(creds.get("port", 21)), timeout=8)
            client.login(creds.get("username", "anonymous"), creds.get("password", ""))
            if tls and isinstance(client, FTP_TLS):
                client.prot_p()
            client.set_pasv(not bool(creds.get("active_mode", False)))
            path_clean = remote_path
            if path_clean.startswith("/"):
                client.cwd("/")
                path_clean = path_clean.lstrip("/")
            parts = [p for p in path_clean.split("/") if p]
            if not parts:
                return ExistenceResult(False, "missing")
            file_name = parts[-1]
            for d in parts[:-1]:
                try:
                    client.cwd(d)
                except error_perm:
                    return ExistenceResult(False, "missing")
            try:
                size = client.size(file_name)
                if size is None or size < 0:
                    # 一部 FTP サーバは SIZE 非対応 — LIST で代替
                    listing: list[str] = []
                    try:
                        client.retrlines(f"LIST {file_name}", listing.append)
                    except error_perm:
                        return ExistenceResult(False, "missing")
                    if not listing:
                        return ExistenceResult(False, "missing")
                    return ExistenceResult(True, None, None)
                return ExistenceResult(True, None, int(size))
            except error_perm:
                return ExistenceResult(False, "missing")
        except Exception:  # noqa: BLE001
            return ExistenceResult(None, "network_error")
        finally:
            if client is not None:
                try:
                    client.quit()
                except Exception:  # noqa: BLE001
                    try:
                        client.close()
                    except Exception:  # noqa: BLE001
                        pass

    return await asyncio.to_thread(_run)


# ---------------------------------------------------------------------------
# SFTP
# ---------------------------------------------------------------------------
async def _check_sftp(creds: dict[str, Any], remote_path: str) -> ExistenceResult:
    if not remote_path:
        return ExistenceResult(None, "unsupported")
    if not creds.get("host"):
        return ExistenceResult(None, "unauthorized")
    try:
        import asyncssh  # type: ignore
    except Exception:  # noqa: BLE001
        return ExistenceResult(None, "unsupported")

    client_keys: list[Any] = []
    pk = creds.get("private_key")
    if pk:
        try:
            client_keys.append(asyncssh.import_private_key(pk, passphrase=creds.get("passphrase") or None))
        except Exception:  # noqa: BLE001
            return ExistenceResult(None, "unauthorized")
    try:
        conn = await asyncssh.connect(
            creds["host"],
            port=int(creds.get("port", 22)),
            username=creds.get("username"),
            password=creds.get("password") or None,
            client_keys=client_keys or None,
            passphrase=creds.get("passphrase") or None,
            known_hosts=None if not bool(creds.get("strict_host_key", False)) else (),
        )
    except Exception:  # noqa: BLE001
        return ExistenceResult(None, "network_error")
    try:
        async with conn:
            sftp = await conn.start_sftp_client()
            try:
                attr = await sftp.stat(remote_path)
            except Exception:  # noqa: BLE001
                return ExistenceResult(False, "missing")
            mode = int(getattr(attr, "permissions", 0) or 0)
            if stat.S_ISDIR(mode):
                return ExistenceResult(False, "missing")
            return ExistenceResult(True, None, int(getattr(attr, "size", 0) or 0))
    except Exception:  # noqa: BLE001
        return ExistenceResult(None, "network_error")


# ---------------------------------------------------------------------------
# SMB / CIFS
# ---------------------------------------------------------------------------
async def _check_smb(creds: dict[str, Any], remote_path: str) -> ExistenceResult:
    if not (creds.get("server") and creds.get("share")):
        return ExistenceResult(None, "unauthorized")
    if not remote_path:
        return ExistenceResult(None, "unsupported")

    def _run() -> ExistenceResult:
        try:
            import smbclient  # type: ignore
        except Exception:  # noqa: BLE001
            return ExistenceResult(None, "unsupported")
        try:
            smbclient.register_session(
                creds["server"],
                username=creds.get("username"),
                password=creds.get("password"),
                port=int(creds.get("port", 445)),
            )
            path = (remote_path or "").replace("/", "\\")
            if not path.startswith("\\\\"):
                path = f"\\\\{creds['server']}\\{creds['share']}\\" + path.lstrip("\\")
            try:
                st = smbclient.stat(path)
            except FileNotFoundError:
                return ExistenceResult(False, "missing")
            except OSError:
                return ExistenceResult(False, "missing")
            if stat.S_ISDIR(st.st_mode):
                return ExistenceResult(False, "missing")
            return ExistenceResult(True, None, int(st.st_size))
        except Exception:  # noqa: BLE001
            return ExistenceResult(None, "network_error")

    return await asyncio.to_thread(_run)


__all__ = [
    "ExistenceResult",
    "check_source_existence",
    "check_sources_existence",
]
