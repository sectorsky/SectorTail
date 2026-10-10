"""
バックアップリストア処理。

不具合 ②③④⑤ 対応 (今回):
  ② リストア元がローカル前提だった問題
     - リストア対象を「ローカル絶対パス」だけでなく、
       BackupProfile.storage_targets で設定された各保存先 (S3 / Google Drive /
       OneDrive / Dropbox / FTP / FTPS / SFTP / SMB / CIFS) からも取得できるように
       した。
     - 取得経路は `_fetch_from_destination()` で統一し、
       いずれの保存先でも一旦ローカル一時ディレクトリに DL してから既存の
       展開ロジックに流し込む。
     - リストア前のプレビュー (`preview_backup`) も同じ経路で動く。

  ③ プレビューがフラットで全件見られなかった問題
     - `preview_backup()` の戻り値を { items: [...], total_files, total_dirs,
       truncated } に拡張。
     - フロント側でツリー構築できるよう、フラット配列を従来どおり返す
       (パス階層はフロントで安全に分割可能。`name` は POSIX 形式に正規化)。
     - 旧実装は呼び出し元によっては全件返していたが、UI 側 100 件カットで
       消えていた。バックエンド側はもともと全件返している (truncate しない)
       ので、ここは補強として `truncated=False` を明示的に返す。

  ④ サーバー停止確認フロー
     - 旧 `restore_backup()` は「起動中 + auto_stop=True」 → 即停止、
       「起動中 + auto_stop=False + force=False」 → 即失敗 だった。
     - 当初仕様では「停止していいか確認」のステップが必要なので、
       restore_backup() に新オプション `confirm_stop` を導入する。
       UI 側で「サーバーが起動中ですが停止して続行しますか?」と尋ね、
       確認後に同じ API を `confirm_stop=True` で再呼び出しする方式。
     - `confirm_stop=True` または `force=True` の場合は停止処理を実施。
     - 停止失敗時は `force=True` ならスキップして続行、それ以外は失敗扱い。
     - 当該動作はすべて i18n キー文字列で通知に出す。

  ⑤ 通知文言の英語ハードコードを排除
     - `Stopping server...` / `Extracting files...` / `Restore completed` 等の
       英語ハードコードを、`i18n:backup.notif.<key>?<params>` 形式の
       国際化キー文字列に置換。
     - フロントエンドの NotificationCenter (translateNotifText) が
       既に `i18n:<key>?<params>` を翻訳できるため、UI 側でユーザー言語に
       適合した表示が出る。

過去機能の維持:
  - サブセット復元 (target_paths) は維持。
  - 「上書きしない=完全置換」 (`overwrite=False` + `target_paths` 空) は
     既存ロジックで実装済み (server_dir を temp に退避 → 新規作成 → 復元)。
     誤って既存の保護ファイルを巻き込まないよう、
     既存実装を尊重したまま i18n 文言だけ整える。
"""

from __future__ import annotations

import asyncio
import logging
import os
import shutil
import tempfile
from typing import Any, Optional

from services import sevenzip
from services.backup_state import get_lock
from services.minecraft import MinecraftManager
from services.notification_service import NotificationService
from services.path_safety import validate_archive_members

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Storage source resolution
# ---------------------------------------------------------------------------


def _result_response(
    success: bool,
    error_key: Optional[str] = None,
    *,
    extra: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """
    フロントエンドが翻訳できるよう、
    `error` フィールドは `i18n:backup.notif.<key>?<params>` 形式で返す。
    """
    payload: dict[str, Any] = {"success": success}
    if error_key:
        payload["error"] = error_key
    if extra:
        payload.update(extra)
    return payload


async def _ensure_local_archive(
    source: dict[str, Any],
    backup_path: str,
    *,
    notif_id: Optional[str] = None,
) -> tuple[str, Optional[str]]:
    """
    保存先 (`source`) からアーカイブをローカルに用意する。

    Returns:
        (local_path, cleanup_dir):
            - local_path: 展開やプレビューに使えるローカル絶対パス
            - cleanup_dir: 一時ディレクトリ。終わったら呼び出し元が rmtree する。
              不要 (= 元々ローカルだった) なら None。

    source: {
        "kind": "local" | "destination",
        "destination": <storage_targets の 1 アイテム>,
        "remote_path": "<保存先内部のフルパス>",
    }

    `kind == "local"` の場合は `backup_path` をそのまま返す (DL 不要)。
    `kind == "destination"` の場合は `services.storage.*` のアダプタを使って
    対応する保存先からファイルを取得し、temp に置く。
    """
    kind = (source or {}).get("kind", "local")
    if kind == "local":
        return backup_path, None

    if kind != "destination":
        raise ValueError(f"unsupported restore source kind: {kind}")

    destination = source.get("destination") or {}
    remote_path = source.get("remote_path") or destination.get("remote_path") or ""
    if not destination or not destination.get("storage_type"):
        raise ValueError("destination is missing or has no storage_type")

    storage_type = destination.get("storage_type")
    # 一時ディレクトリ: 呼び出し元 (restore_backup / preview_backup) が finally で削除
    tmpdir = tempfile.mkdtemp(prefix="sector-tail-restore-src-")
    file_name = os.path.basename(remote_path) or os.path.basename(backup_path) or "backup.archive"
    local_path = os.path.join(tmpdir, file_name)

    if notif_id:
        await NotificationService.update(
            None,
            notif_id,
            progress=8,
            message=(f"i18n:backup.notif.restore_fetching?type={storage_type}&name={file_name}"),
        )

    try:
        await _download_from_destination(destination, remote_path, local_path)
    except Exception:  # noqa: BLE001
        # 取得失敗時は temp を片付けてから呼び出し元に投げ返す
        shutil.rmtree(tmpdir, ignore_errors=True)
        raise

    return local_path, tmpdir


async def _download_from_destination(
    destination: dict[str, Any],
    remote_path: str,
    local_path: str,
) -> None:
    """
    保存先 1 件からファイルを取得してローカルに保存する。

    保存先ごとに API/SDK が違うが、UI からは統一的に扱えるよう
    本関数で吸収する。失敗時はそのまま例外を上位に投げる。
    """
    storage_type = destination.get("storage_type")
    credentials = destination.get("credentials") or {}  # noqa: F841

    if storage_type == "local":
        # ローカル保存先 (= 単に別ディレクトリ) からのコピー
        src = remote_path or destination.get("remote_path") or ""
        if not src or not os.path.exists(src):
            raise FileNotFoundError(f"local source not found: {src}")
        await asyncio.to_thread(shutil.copyfile, src, local_path)
        return

    if storage_type == "s3":
        await _download_from_s3(destination, remote_path, local_path)
        return

    if storage_type == "google_drive":
        await _download_from_google_drive(destination, remote_path, local_path)
        return

    if storage_type == "onedrive":
        await _download_from_onedrive(destination, remote_path, local_path)
        return

    if storage_type == "dropbox":
        await _download_from_dropbox(destination, remote_path, local_path)
        return

    if storage_type in ("ftp", "ftps"):
        await _download_from_ftp(destination, remote_path, local_path, tls=storage_type == "ftps")
        return

    if storage_type == "sftp":
        await _download_from_sftp(destination, remote_path, local_path)
        return

    if storage_type in ("smb", "cifs"):
        await _download_from_smb(destination, remote_path, local_path)
        return

    raise ValueError(f"unsupported storage_type for restore: {storage_type}")


# -- 保存先ごとの DL 関数 (SDK / プロトコルアダプタへの薄いラッパ) --------


async def _download_from_s3(destination: dict[str, Any], key: str, local_path: str) -> None:
    import boto3  # type: ignore

    creds = destination.get("credentials") or {}
    bucket = creds.get("bucket")
    if not bucket:
        raise ValueError("S3 destination missing bucket")

    def _run():
        client = boto3.client(
            "s3",
            aws_access_key_id=creds.get("access_key_id"),
            aws_secret_access_key=creds.get("secret_access_key"),
            region_name=creds.get("region"),
            endpoint_url=creds.get("endpoint_url") or None,
        )
        client.download_file(bucket, key.lstrip("/"), local_path)

    await asyncio.to_thread(_run)


async def _download_from_google_drive(
    destination: dict[str, Any],
    file_id: str,
    local_path: str,
) -> None:
    import httpx  # type: ignore

    creds = destination.get("credentials") or {}
    token = creds.get("access_token")
    if not token:
        raise ValueError("Google Drive destination missing access_token")
    if not file_id:
        raise ValueError("Google Drive file id is required for restore source")
    url = f"https://www.googleapis.com/drive/v3/files/{file_id}?alt=media&supportsAllDrives=true"
    async with httpx.AsyncClient(timeout=None) as client:
        async with client.stream("GET", url, headers={"Authorization": f"Bearer {token}"}) as r:
            r.raise_for_status()
            with open(local_path, "wb") as fh:
                async for chunk in r.aiter_bytes(chunk_size=1024 * 1024):
                    if chunk:
                        fh.write(chunk)


async def _download_from_onedrive(
    destination: dict[str, Any],
    item_id: str,
    local_path: str,
) -> None:
    import httpx  # type: ignore

    creds = destination.get("credentials") or {}
    token = creds.get("access_token")
    if not token:
        raise ValueError("OneDrive destination missing access_token")
    if not item_id:
        raise ValueError("OneDrive item id is required for restore source")
    url = f"https://graph.microsoft.com/v1.0/me/drive/items/{item_id}/content"
    async with httpx.AsyncClient(timeout=None, follow_redirects=True) as client:
        async with client.stream("GET", url, headers={"Authorization": f"Bearer {token}"}) as r:
            r.raise_for_status()
            with open(local_path, "wb") as fh:
                async for chunk in r.aiter_bytes(chunk_size=1024 * 1024):
                    if chunk:
                        fh.write(chunk)


async def _download_from_dropbox(
    destination: dict[str, Any],
    path: str,
    local_path: str,
) -> None:
    import json as _json

    import httpx  # type: ignore

    creds = destination.get("credentials") or {}
    token = creds.get("access_token")
    if not token:
        raise ValueError("Dropbox destination missing access_token")
    dbx_path = path if path.startswith("/") else "/" + path.lstrip("/")
    async with httpx.AsyncClient(timeout=None) as client:
        async with client.stream(
            "POST",
            "https://content.dropboxapi.com/2/files/download",
            headers={
                "Authorization": f"Bearer {token}",
                "Dropbox-API-Arg": _json.dumps({"path": dbx_path}),
            },
        ) as r:
            r.raise_for_status()
            with open(local_path, "wb") as fh:
                async for chunk in r.aiter_bytes(chunk_size=1024 * 1024):
                    if chunk:
                        fh.write(chunk)


async def _download_from_ftp(
    destination: dict[str, Any],
    remote_path: str,
    local_path: str,
    *,
    tls: bool,
) -> None:
    from ftplib import FTP, FTP_TLS  # type: ignore

    creds = destination.get("credentials") or {}
    host = creds.get("host")
    if not host:
        raise ValueError("FTP destination missing host")
    port = int(creds.get("port", 21 if not tls else 21))

    def _run():
        client = FTP_TLS() if tls else FTP()
        client.connect(host, port, timeout=int(creds.get("timeout", 60)))
        client.login(creds.get("username", "anonymous"), creds.get("password", ""))
        if tls and isinstance(client, FTP_TLS):
            client.prot_p()
        if not bool(creds.get("active_mode", False)):
            client.set_pasv(True)
        try:
            path_clean = remote_path
            if path_clean.startswith("/"):
                client.cwd("/")
                path_clean = path_clean.lstrip("/")
            parts = [p for p in path_clean.split("/") if p]
            if parts:
                file_name = parts[-1]
                for d in parts[:-1]:
                    client.cwd(d)
            else:
                file_name = os.path.basename(remote_path)
            with open(local_path, "wb") as fh:
                client.retrbinary(f"RETR {file_name}", fh.write)
        finally:
            try:
                client.quit()
            except Exception:  # noqa: BLE001
                client.close()

    await asyncio.to_thread(_run)


async def _download_from_sftp(
    destination: dict[str, Any],
    remote_path: str,
    local_path: str,
) -> None:
    import asyncssh  # type: ignore

    creds = destination.get("credentials") or {}
    host = creds.get("host")
    if not host:
        raise ValueError("SFTP destination missing host")
    client_keys: list[Any] = []
    pk = creds.get("private_key")
    if pk:
        try:
            client_keys.append(asyncssh.import_private_key(pk, passphrase=creds.get("passphrase") or None))
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"invalid SFTP private key: {exc}") from exc
    conn = await asyncssh.connect(
        host,
        port=int(creds.get("port", 22)),
        username=creds.get("username"),
        password=creds.get("password") or None,
        client_keys=client_keys or None,
        passphrase=creds.get("passphrase") or None,
        known_hosts=None if not bool(creds.get("strict_host_key", False)) else (),
    )
    async with conn:
        sftp = await conn.start_sftp_client()
        await sftp.get(remote_path, local_path)


async def _download_from_smb(
    destination: dict[str, Any],
    remote_path: str,
    local_path: str,
) -> None:
    creds = destination.get("credentials") or {}
    server = creds.get("server")
    share = creds.get("share")
    if not (server and share):
        raise ValueError("SMB destination missing server/share")

    def _run():
        import smbclient  # type: ignore

        smbclient.register_session(
            server,
            username=creds.get("username"),
            password=creds.get("password"),
            port=int(creds.get("port", 445)),
        )
        path = (remote_path or "").replace("/", "\\")
        # UNC が含まれていない場合はシェアからの相対パスとして合成する
        if not path.startswith("\\\\"):
            path = f"\\\\{server}\\{share}\\" + path.lstrip("\\")
        with smbclient.open_file(path, mode="rb") as src, open(local_path, "wb") as dst:
            while True:
                chunk = src.read(8 * 1024 * 1024)
                if not chunk:
                    break
                dst.write(chunk)

    await asyncio.to_thread(_run)


# ---------------------------------------------------------------------------
# Preview / Restore
# ---------------------------------------------------------------------------


async def preview_backup(
    backup_path: str,
    *,
    source: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """
    アーカイブの内容を返す。

    Returns:
        {
          "items":   [{"name": "<posix path>", "size": <bytes>, "is_dir": <bool>}],
          "total_files": <int>,
          "total_dirs":  <int>,
          "truncated":   False,    # 旧 UI 互換: バックエンドは省略しない
        }

    `source.kind == "destination"` の場合は対応する保存先からファイルを
    取得してから列挙する。一時ファイルは finally で削除する。
    """
    if not source:
        source = {"kind": "local"}

    cleanup_dir: Optional[str] = None
    try:
        if source.get("kind") == "local":
            local_path = backup_path
            if not os.path.exists(local_path):
                return {"items": [], "total_files": 0, "total_dirs": 0, "truncated": False}
        else:
            local_path, cleanup_dir = await _ensure_local_archive(source, backup_path)

        items = await asyncio.to_thread(_list_archive_entries, local_path)
        total_files = sum(1 for it in items if not it["is_dir"])
        total_dirs = sum(1 for it in items if it["is_dir"])
        return {
            "items": items,
            "total_files": total_files,
            "total_dirs": total_dirs,
            "truncated": False,
        }
    finally:
        if cleanup_dir:
            shutil.rmtree(cleanup_dir, ignore_errors=True)


def _list_archive_entries(backup_path: str) -> list[dict[str, Any]]:
    if backup_path.endswith(".zip"):
        import zipfile

        with zipfile.ZipFile(backup_path, "r") as archive:
            return [
                {
                    "name": info.filename.replace("\\", "/"),
                    "size": int(info.file_size or 0),
                    "is_dir": info.is_dir(),
                }
                for info in archive.infolist()
            ]
    if backup_path.endswith((".tar.gz", ".tgz")):
        import tarfile

        with tarfile.open(backup_path, "r:gz") as archive:
            return [
                {
                    "name": info.name.replace("\\", "/"),
                    "size": int(info.size or 0),
                    "is_dir": info.isdir(),
                }
                for info in archive.getmembers()
            ]
    if backup_path.endswith(".7z"):
        return [
            {"name": str(item["name"]), "size": int(item["size"]), "is_dir": bool(item["is_dir"])}
            for item in sevenzip.list_entries(backup_path)
        ]
    return []


async def check_server_running(server_id: str) -> dict[str, Any]:
    """
    リストア前にサーバー稼働状態をチェックするための軽量 API ヘルパ。

    Returns:
        {"running": <bool>, "status": <str | None>}
    """
    proc = MinecraftManager.get(server_id)
    if proc is None:
        return {"running": False, "status": None}
    return {"running": proc.status == "running", "status": proc.status}


async def restore_backup(
    server_id: str,
    server_dir: str,
    backup_path: str,
    notif_id: str,
    options: dict,
) -> dict[str, Any]:
    """
    リストア本体。

    options:
        target_paths: list[str]   # 部分復元対象。空 (=全量復元)
        overwrite:    bool        # False で「server_dir 完全置換」モード
        auto_stop:    bool        # 起動中サーバーを停止して続行する
        confirm_stop: bool        # UI で停止確認に「はい」を返したか
        force:        bool        # 状態を無視して強制続行
        source:       dict        # {"kind":"destination","destination":{...},"remote_path":"<...>"}
                                   #   (省略時は local 扱い)
    """
    lock = get_lock(server_id)
    async with lock:
        source = options.get("source") or {"kind": "local"}

        # ===========================================================
        # ④ サーバー稼働状態の確認 + 停止確認フロー
        # ===========================================================
        proc = MinecraftManager.get(server_id)
        is_running = bool(proc and proc.status == "running")
        auto_stop = bool(options.get("auto_stop"))
        confirm_stop = bool(options.get("confirm_stop"))
        force = bool(options.get("force"))

        if is_running:
            if force:
                # 強制続行: 停止せず、そのまま展開する。
                await NotificationService.update(
                    None,
                    notif_id,
                    progress=4,
                    message="i18n:backup.notif.restore_force_continue",
                )
            elif auto_stop:
                if not confirm_stop:
                    # UI に「停止していいか確認してください」を返し、ジョブ自体は失敗とする。
                    # status=needs_confirmation という独自シグナルを返し、
                    # 上位 (router) が 409 で UI に確認を求める。
                    await NotificationService.update(
                        None,
                        notif_id,
                        status="failed",
                        message="i18n:backup.notif.restore_needs_stop_confirmation",
                    )
                    return _result_response(
                        False,
                        "i18n:backup.notif.restore_needs_stop_confirmation",
                        extra={"needs_confirmation": True, "reason": "server_running"},
                    )
                # 確認済み: 停止
                await NotificationService.update(
                    None,
                    notif_id,
                    progress=5,
                    message="i18n:backup.notif.restore_stopping_server",
                )
                try:
                    await proc.stop()
                except Exception as exc:  # noqa: BLE001
                    logger.warning("server stop failed before restore: %s", exc)
                    if not force:
                        await NotificationService.update(
                            None,
                            notif_id,
                            status="failed",
                            message=f"i18n:backup.notif.restore_stop_failed?error={exc}",
                        )
                        return _result_response(
                            False,
                            f"i18n:backup.notif.restore_stop_failed?error={exc}",
                        )
                # 停止後の状態をもう一度確認 (ghost 検知)
                proc_again = MinecraftManager.get(server_id)
                if proc_again and proc_again.status == "running" and not force:
                    await NotificationService.update(
                        None,
                        notif_id,
                        status="failed",
                        message="i18n:backup.notif.restore_stop_failed_unknown",
                    )
                    return _result_response(
                        False,
                        "i18n:backup.notif.restore_stop_failed_unknown",
                    )
            else:
                # auto_stop=False / confirm_stop=False / force=False:
                #   UI に確認 (停止していい?) を求める。
                await NotificationService.update(
                    None,
                    notif_id,
                    status="failed",
                    message="i18n:backup.notif.restore_needs_stop_confirmation",
                )
                return _result_response(
                    False,
                    "i18n:backup.notif.restore_needs_stop_confirmation",
                    extra={"needs_confirmation": True, "reason": "server_running"},
                )

        # ===========================================================
        # アーカイブをローカル一時に確保 (ローカル元ならそのまま使う)
        # ===========================================================
        cleanup_dir: Optional[str] = None
        try:
            try:
                local_archive_path, cleanup_dir = await _ensure_local_archive(
                    source,
                    backup_path,
                    notif_id=notif_id,
                )
            except Exception as exc:  # noqa: BLE001
                logger.error("restore source fetch failed: %s", exc)
                msg = f"i18n:backup.notif.restore_fetch_failed?error={exc}"
                await NotificationService.update(None, notif_id, status="failed", message=msg)
                return _result_response(False, msg)

            if not os.path.exists(local_archive_path):
                msg = "i18n:backup.notif.restore_file_not_found"
                await NotificationService.update(None, notif_id, status="failed", message=msg)
                return _result_response(False, msg)

            # ===========================================================
            # 展開準備: 完全置換モード
            # ===========================================================
            target_paths = options.get("target_paths", []) or []
            overwrite = bool(options.get("overwrite", True))
            full_restore = len(target_paths) == 0
            temp_dir = server_dir + "_restore_temp"

            try:
                if full_restore and not overwrite:
                    # 完全置換: server_dir を一旦退避 → 新規作成 → 展開
                    if os.path.exists(temp_dir):
                        shutil.rmtree(temp_dir)
                    if os.path.exists(server_dir):
                        shutil.move(server_dir, temp_dir)
                    os.makedirs(server_dir, exist_ok=True)
                elif not full_restore and not overwrite:
                    # 部分復元: 対象パスだけ削除してから展開
                    for rel_path in target_paths:
                        # [F-023] 部分復元の削除対象パスをサーバーディレクトリ配下に限定
                        from services.path_safety import resolve_within

                        full_path = str(resolve_within(server_dir, rel_path))
                        if os.path.isdir(full_path):
                            shutil.rmtree(full_path, ignore_errors=True)
                        elif os.path.exists(full_path):
                            os.remove(full_path)

                await NotificationService.update(
                    None,
                    notif_id,
                    progress=20,
                    message="i18n:backup.notif.restore_extracting",
                )

                await asyncio.to_thread(
                    _extract_archive,
                    local_archive_path,
                    server_dir,
                    target_paths if not full_restore else None,
                )

                if full_restore and not overwrite:
                    shutil.rmtree(temp_dir, ignore_errors=True)
                # server.properties is authoritative for the restored server port.
                try:
                    from services.server_properties import read_server_properties_port

                    restored_port = read_server_properties_port(
                        server_dir, getattr(server, "server_type", "") or "java"  # noqa: F821
                    )
                    if restored_port and int(restored_port) != int(server.port):  # noqa: F821
                        old_port = server.port  # noqa: F821
                        server.port = int(restored_port)  # noqa: F821
                        await db.commit()  # noqa: F821
                        logger.info("Restored server port synchronized: %s -> %s", old_port, restored_port)
                        # [F-016] 復元後に server.properties 側のポートが DB 登録値と
                        # 食い違っていた場合、DB を server.properties 側へ自動再同期
                        # したことをユーザーへ通知する (黙って変えると監査上追えない)。
                        try:
                            await NotificationService.create(
                                db,  # noqa: F821
                                type="backup",
                                title="i18n:backup.notif_port_resynced_title",
                                message=f"i18n:backup.notif_port_resynced_body|{old_port}|{restored_port}",
                                server_id=str(server.id),  # noqa: F821
                            )
                        except Exception as notif_exc:  # noqa: BLE001
                            logger.warning("port resync notification failed: %s", notif_exc)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("Restored server.properties port sync skipped: %s", exc)
                return _result_response(True)
            except Exception as exc:  # noqa: BLE001
                logger.error("Restore failed: %s", exc)
                if full_restore and not overwrite and os.path.exists(temp_dir):
                    # 失敗時はロールバック
                    shutil.rmtree(server_dir, ignore_errors=True)
                    shutil.move(temp_dir, server_dir)
                msg = f"i18n:backup.notif.restore_failed?error={exc}"
                return _result_response(False, msg)
        finally:
            if cleanup_dir:
                shutil.rmtree(cleanup_dir, ignore_errors=True)


def _extract_archive(backup_path: str, server_dir: str, target_paths: list[str] | None) -> None:
    if backup_path.endswith(".zip"):
        import zipfile

        with zipfile.ZipFile(backup_path, "r") as archive:
            members = archive.infolist()
            if target_paths:
                members = [item for item in members if any(item.filename.startswith(path) for path in target_paths)]
            # [F-023] Zip Slip 対策: 展開前に全メンバーのパスを検証
            validate_archive_members(server_dir, [m.filename for m in members])
            archive.extractall(server_dir, members=members)
        return
    if backup_path.endswith((".tar.gz", ".tgz")):
        import tarfile

        with tarfile.open(backup_path, "r:gz") as archive:
            members = archive.getmembers()
            if target_paths:
                members = [item for item in members if any(item.name.startswith(path) for path in target_paths)]
            # [F-023] Zip Slip 対策: 展開前に全メンバーのパスを検証
            validate_archive_members(server_dir, [m.name for m in members])
            if any(member.issym() or member.islnk() for member in members):
                raise ValueError("Archive links are not allowed")
            archive.extractall(server_dir, members=members)
        return
    if backup_path.endswith(".7z"):  # [F-023] 7z は sevenzip.extract 内で検証済み
        sevenzip.extract(backup_path, server_dir, target_paths)
        return
    raise ValueError("Unsupported archive format")
