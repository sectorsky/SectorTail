"""
バックアップ履歴 / リストア用の集約サービス。

不具合 ② (今回): 同一バックアップが複数の保存先に存在する場合でも、
  履歴リスト上は重複表示しないこと、ただしそれぞれの保存先がどこなのかを
  バックアップ単位で UI が確認できる必要がある。

実装方針:
  - DB 上は従来どおり Backup 1 行 = 1 ジョブ (= 1 ファイル名 / checksum 単位)
    で持つ。
  - 同一プロファイル + 同一ファイル名 + 同一サイズ (もしくは sha256 が一致)
    で重複しているローカル行は集約し、`sources` フィールドにまとめる。
  - 各 BackupProfile.storage_targets で構成された外部保存先 (S3 / GDrive 等)
    を仮想的な「source」として履歴各行に追加する。
    これは「実際に外部にアップロードされたかどうか」までは DB 上の情報からは
    厳密に保証できないため、UI 上ではあくまで「設定された保存先候補」として
    扱い、リストア時のソース選択に使う。
  - ただし「ローカル元」だけは os.path.exists() で実存確認する。

──────────────────────────────────────────────────────────────────────
追加修正 (今回 — 不具合 ① リストア機能):
  - 履歴一覧に含まれる外部保存先 source の `available` フィールドを
    `None` (= 未確認) のままにせず、`backup_existence.check_sources_existence`
    で実際に並列チェックして埋めるオプションを追加。
  - 既存呼び出しはデフォルト OFF (= 重い API call を避ける) で従来どおり動くが、
    フロントが `?check_existence=true` で明示要求した場合は実存判定までを
    まとめて 1 回の呼び出しで返す。
  - リストアモーダルが個別に再チェックできるよう、`refresh_source_existence()`
    も export し、ルーター側で 1 source 単位の検査エンドポイントから利用する。
  - `unavailable_reason` を返し UI 側で「削除済み / アクセス不可 / 通信失敗」を
    区別できるようにする。
"""
import asyncio
import json
import logging
import os
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select

from services.backup_destinations import parse_targets_raw
from services.backup_existence import (
    ExistenceResult,
    check_source_existence,
    check_sources_existence,
)
from services.backup_restore import (
    check_server_running,
    preview_backup,
    restore_backup,
)
from services.backup_runtime import cleanup_old_backups, execute_profile_backup
from services.storage_service import StorageService

logger = logging.getLogger(__name__)


def _ensure_utc_iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.isoformat()


def _aggregate_key(item: Any) -> str:
    """
    重複判定キー。
      - sha256 が取れていれば sha256 を最優先 (= 同一バイト列)
      - 取れていなければ profile_id + 名前 (= 同じプロファイルで同名なら同一とみなす)
    """
    sha256 = (getattr(item, "checksum_sha256", "") or "").strip().lower()
    if sha256:
        return f"sha256:{sha256}"
    profile = getattr(item, "profile_id", None) or "noprof"
    return f"name:{profile}:{getattr(item, 'name', '') or ''}:{getattr(item, 'format', '') or ''}"


def _local_source(item: Any) -> dict[str, Any] | None:
    """ローカルファイルが実存していれば 1 件の source として返す。

    不具合 ① 修正:
      旧実装では「実存しないとそもそも source 自体を返さない」ため、
      DB に履歴は残っているがファイルだけ削除されたケースで
      「ローカル」が選択肢から消える挙動だった。
      ここでは:
        - 実存する → available=True
        - 実存しない → available=False, unavailable_reason="missing"
      の 2 パターンを両方返し、UI 側で「削除済み」表示できるようにする。
    """
    path = getattr(item, "path", "") or ""
    if not path:
        return None
    exists = os.path.exists(path) and os.path.isfile(path)
    return {
        "kind": "local",
        "label": "Local",
        "storage_type": "local",
        "destination_id": None,
        "destination_name": "Local",
        "remote_path": path,
        "size_bytes": getattr(item, "size_bytes", 0) or 0,
        "available": True if exists else False,
        "unavailable_reason": None if exists else "missing",
    }


def _profile_destination_sources(
    profile_targets_raw: str | None, file_name: str, fmt: str,
) -> list[dict[str, Any]]:
    """
    BackupProfile.storage_targets で設定された外部保存先 1 件 1 件を、
    リストア候補ソースとして列挙する。

    不具合 ① 修正:
      `available` の初期値は `None` (未確認) のまま、後段で
      `_attach_existence` が並列実存チェックで上書きする。
      また、存在チェック実行時に必要な credentials / storage_type を
      `_destination` フィールドにセットして、後段の存在チェックが
      profile.storage_targets を再度引かなくて済むようにする。
    """
    targets = StorageService.normalize_targets(profile_targets_raw)
    sources: list[dict[str, Any]] = []
    archive_filename = file_name
    if fmt and not archive_filename.endswith(f".{fmt}"):
        archive_filename = f"{file_name}.{fmt}"
    for t in targets:
        if not isinstance(t, dict):
            continue
        if not t.get("is_enabled", True):
            continue
        storage_type = t.get("storage_type")
        if not storage_type:
            continue
        # クラウド系 destination の `remote_path` (= 保存ルート) と、
        # ファイル名 (`archive_filename`) を組み合わせて取得時のフルパスを作る。
        remote_root = t.get("remote_path", "") or t.get("root_path_or_id", "")
        # FTP / SFTP / SMB / S3 / Local 等は path ベース → root + filename
        # Google Drive / OneDrive / Dropbox は ID ベース。
        # backup_existence は両方のケースを内部で吸収する。
        sources.append({
            "kind": "destination",
            "label": t.get("name") or storage_type,
            "storage_type": storage_type,
            "destination_id": t.get("id"),
            "destination_name": t.get("name") or storage_type,
            "remote_root": remote_root,
            "remote_filename": archive_filename,
            # 旧 UI 互換: remote_path にもフルパスを入れておく
            "remote_path": _join_remote(remote_root, archive_filename) if storage_type not in {"google_drive", "onedrive"} else remote_root,
            # available は実際にチェックするまで `None` (= 未確認)。
            "available": None,
            "unavailable_reason": None,
            # 存在チェック用に credentials を一時的に同梱 (UI に返す前に
            # _strip_internal_fields で削除する)。
            "_destination": {
                "storage_type": storage_type,
                "credentials": dict(t.get("credentials") or {}),
                "remote_path": remote_root,
            },
        })
    return sources


def _join_remote(root: str, name: str) -> str:
    root = (root or "").rstrip("/\\")
    name = (name or "").lstrip("/\\")
    if not root:
        return name
    if not name:
        return root
    return f"{root}/{name}"


def _strip_internal_fields(source: dict[str, Any]) -> dict[str, Any]:
    """UI に返す前に、内部用の credentials 同梱フィールドを落とす。"""
    return {k: v for k, v in source.items() if not k.startswith("_")}


def _apply_existence(source: dict[str, Any], result: ExistenceResult) -> dict[str, Any]:
    source["available"] = result.available
    source["unavailable_reason"] = result.reason
    if result.size_bytes is not None and not source.get("size_bytes"):
        source["size_bytes"] = int(result.size_bytes)
    return source


async def list_backups(
    db, server_id: str, *, check_existence: bool = False,
) -> list[dict[str, Any]]:
    """
    バックアップ履歴を集約して返す。

    Args:
        check_existence:
          True のとき、外部保存先 (Local 以外) に対しても
          backup_existence.check_sources_existence で並列実存チェックを行い、
          `available` / `unavailable_reason` を埋める。
          False のときは従来どおり外部保存先の available は None (未確認) で返す。
          → 「履歴一覧の高速化」と「リストアモーダル表示時の正確性」を両立。

    各エントリ:
      {
        "id": ..., "name": ..., "path": ..., "size_bytes": ...,
        "created_at": ..., "status": ..., "profile_id": ..., "profile_name": ...,
        "format": ...,
        "checksum_md5": ..., "checksum_sha256": ..., "checksum_verified": ...,
        "sources": [
          {"kind":"local","storage_type":"local","destination_name":"Local",
           "available":true|false,"unavailable_reason":null|"missing"},
          {"kind":"destination","storage_type":"google_drive",...,
           "available":true|false|null,
           "unavailable_reason":null|"missing"|"unauthorized"|"network_error"|"unsupported"},
          ...
        ],
        "storage_types": ["local","google_drive",...]   # 履歴フィルタ用
      }
    """
    from models import Backup, BackupProfile

    result = await db.execute(
        select(Backup).where(Backup.server_id == server_id).order_by(Backup.created_at.desc())
    )
    backups = result.scalars().all()

    # プロファイル ID → storage_targets のマップを 1 度だけ引く
    profile_result = await db.execute(
        select(BackupProfile).where(BackupProfile.server_id == server_id)
    )
    profiles = {p.id: p for p in profile_result.scalars().all()}

    aggregated: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for item in backups:
        key = _aggregate_key(item)
        profile = profiles.get(item.profile_id) if item.profile_id else None
        local_src = _local_source(item)
        dest_sources = _profile_destination_sources(
            getattr(profile, "storage_targets", "[]") if profile else "[]",
            item.name or "",
            item.format or "",
        ) if profile else []

        if key in aggregated:
            entry = aggregated[key]
            existing_src_keys = {
                (s.get("kind"), s.get("destination_id"), s.get("remote_path")) for s in entry["sources"]
            }
            for s in [local_src, *dest_sources]:
                if not s:
                    continue
                k = (s.get("kind"), s.get("destination_id"), s.get("remote_path"))
                if k not in existing_src_keys:
                    entry["sources"].append(s)
                    existing_src_keys.add(k)
            # ステータス: success > done > running > その他 を優先
            entry["status"] = entry.get("status") or item.status
        else:
            sources: list[dict[str, Any]] = []
            if local_src:
                sources.append(local_src)
            sources.extend(dest_sources)
            aggregated[key] = {
                "id": item.id,
                "name": item.name,
                "path": item.path,
                "size_bytes": item.size_bytes,
                "created_at": _ensure_utc_iso(item.created_at),
                "status": item.status,
                "profile_id": item.profile_id,
                "profile_name": item.profile_name,
                "format": item.format,
                "checksum_md5": item.checksum_md5,
                "checksum_sha256": item.checksum_sha256,
                "checksum_verified": item.checksum_verified,
                "sources": sources,
            }
            order.append(key)

    # ----------------------------------------------------------------
    # 不具合 ①: 必要であれば外部保存先の存在チェックをまとめて実行する。
    # 全 backups × 全 sources の数だけ並列タスクが走るので、上限を意識する。
    # ----------------------------------------------------------------
    if check_existence:
        all_sources_to_check: list[tuple[str, int, dict[str, Any]]] = []
        for key in order:
            entry = aggregated[key]
            for idx, src in enumerate(entry["sources"]):
                if src.get("kind") == "local":
                    continue  # ローカルは既に判定済
                all_sources_to_check.append((key, idx, src))

        if all_sources_to_check:
            payloads = [s for _, _, s in all_sources_to_check]
            try:
                results = await check_sources_existence(payloads)
            except Exception as exc:  # noqa: BLE001
                logger.warning("bulk existence check failed: %s", exc)
                results = [ExistenceResult(None, "network_error") for _ in payloads]
            for (key, idx, _), res in zip(all_sources_to_check, results):
                _apply_existence(aggregated[key]["sources"][idx], res)

    # storage_types フィルタ用キーを最後に追加 + 内部フィールドを除去
    out: list[dict[str, Any]] = []
    for key in order:
        entry = aggregated[key]
        entry["sources"] = [_strip_internal_fields(s) for s in entry["sources"]]
        entry["storage_types"] = sorted({
            s.get("storage_type") for s in entry["sources"] if s.get("storage_type")
        })
        out.append(entry)
    return out


async def refresh_source_existence(
    profile_targets_raw: str | None,
    backup_local_path: str | None,
    backup_name: str,
    backup_format: str,
    source: dict[str, Any],
) -> dict[str, Any]:
    """
    1 件の source に対する存在チェックを再実行する (リストアモーダル表示時用)。

    `source` は UI が持っている `RestoreSource` 形式を期待する。
    backend は UI 側に credentials を返していないため、ここで profile から
    再度 credentials を引いてチェックに渡す。

    Returns:
        {
            "available": bool | None,
            "unavailable_reason": str | None,
            "size_bytes": int | None,
        }
    """
    kind = (source or {}).get("kind") or "local"
    if kind == "local":
        path = (source or {}).get("remote_path") or backup_local_path or ""
        res = await check_source_existence({"kind": "local", "remote_path": path})
        return {
            "available": res.available,
            "unavailable_reason": res.reason,
            "size_bytes": res.size_bytes,
        }

    # destination: profile.storage_targets から該当 target を引いて credentials を補完
    targets = StorageService.normalize_targets(profile_targets_raw)
    target_id = (source or {}).get("destination_id")
    target = next((t for t in targets if str(t.get("id")) == str(target_id)), None)
    if target is None:
        # 設定が消えた destination — UI 側にも消えたと伝える
        return {
            "available": False,
            "unavailable_reason": "missing",
            "size_bytes": None,
        }

    storage_type = target.get("storage_type")
    archive_filename = backup_name or ""
    if backup_format and archive_filename and not archive_filename.endswith(f".{backup_format}"):
        archive_filename = f"{archive_filename}.{backup_format}"
    remote_root = target.get("remote_path", "") or target.get("root_path_or_id", "")
    remote_path = (
        source.get("remote_path")
        if storage_type in {"google_drive", "onedrive"} and source.get("remote_path")
        else _join_remote(remote_root, archive_filename)
    )

    payload = {
        "kind": "destination",
        "storage_type": storage_type,
        "remote_root": remote_root,
        "remote_filename": archive_filename,
        "remote_path": remote_path,
        "_destination": {
            "storage_type": storage_type,
            "credentials": dict(target.get("credentials") or {}),
            "remote_path": remote_root,
        },
    }
    res = await check_source_existence(payload)
    return {
        "available": res.available,
        "unavailable_reason": res.reason,
        "size_bytes": res.size_bytes,
    }


async def delete_backup(db, backup_path: str) -> bool:
    from models import Backup

    result = await db.execute(select(Backup).where(Backup.path == backup_path))
    backup = result.scalar_one_or_none()
    try:
        if os.path.exists(backup_path):
            os.remove(backup_path)
        if backup:
            await db.delete(backup)
            await db.commit()
        return True
    except Exception as exc:
        logger.error("Delete backup error: %s", exc)
        return False


__all__ = [
    "check_server_running",
    "cleanup_old_backups",
    "delete_backup",
    "execute_profile_backup",
    "list_backups",
    "preview_backup",
    "refresh_source_existence",
    "restore_backup",
]
