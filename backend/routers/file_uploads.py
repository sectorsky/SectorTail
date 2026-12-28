# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Uploads of the file manager in resumable batches, from a single small file to hundreds of thousands.
JA: ファイルマネージャーのアップロード。小さな 1 ファイルから数十万ファイルまでを、再開できる形で受け取る。
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Annotated, Any

from core.dependencies import CurrentUser, DbSession
from fastapi import APIRouter, Query, Request
from models import ImportSession
from schemas import FileUploadAnswer, FileUploadCreate, FileUploadPlace, ImportFilesRegister, ImportFilesSkip
from services import file_upload_service as uploads
from services import import_batch_service as batch_svc

from routers.files import _check_file_perm, _get_server_dir

router = APIRouter()

# EN: Small uploads are placed within this time, so their answer already contains the result.
# JA: 小さなアップロードはこの時間内に配置が終わるため、応答に結果まで含められる。
_PLACE_WITHIN_SECONDS = 2.0


async def _open(db: DbSession, server_id: str, upload_id: str, user: CurrentUser) -> ImportSession:
    await _check_file_perm(db, user, server_id, "server.file.write")
    return await uploads.get_upload(db, upload_id, server_id, user)


async def _with_state(
    db: DbSession, session: ImportSession, user: CurrentUser, answer: dict[str, Any]
) -> dict[str, Any]:
    """
    EN: Place the files as soon as nothing is missing, and add the present state to the answer.
    JA: 受信するものがなくなったらすぐに配置し、現在の状態を応答に加える。
    """
    if session.status == "commit_pending" and not answer.get("review"):
        await asyncio.wait({uploads.start_placement(session.id)}, timeout=_PLACE_WITHIN_SECONDS)
    await db.refresh(session)
    return {**answer, "upload": await uploads.to_out(db, session, user)}


@router.post("/{server_id}/uploads", status_code=201)
async def create_file_upload(*, server_id: str, payload: FileUploadCreate, db: DbSession, current_user: CurrentUser):
    """
    EN: Start an upload into an existing or new folder of a server.
    JA: サーバーの既存または新しいフォルダへのアップロードを始める。
    """
    await _check_file_perm(db, current_user, server_id, "server.file.write")
    base = Path(await _get_server_dir(server_id, db))
    session = await uploads.create_upload(
        db,
        user=current_user,
        server_id=server_id,
        base=base,
        path=payload.path,
        total_files=payload.total_files,
        total_bytes=payload.total_bytes,
    )
    return await uploads.to_out(db, session, current_user)


@router.get("/{server_id}/uploads")
async def list_file_uploads(*, server_id: str, db: DbSession, current_user: CurrentUser):
    """
    EN: List the user's unfinished uploads into this server.
    JA: このサーバーに対する、利用者自身の終わっていないアップロードを返す。
    """
    await _check_file_perm(db, current_user, server_id, "server.file.write")
    sessions = await uploads.list_open(db, current_user, server_id)
    return {"items": [await uploads.to_out(db, session, current_user) for session in sessions]}


@router.get("/{server_id}/uploads/{upload_id}")
async def get_file_upload(*, server_id: str, upload_id: str, db: DbSession, current_user: CurrentUser):
    session = await _open(db, server_id, upload_id, current_user)
    return await uploads.to_out(db, session, current_user)


@router.post("/{server_id}/uploads/{upload_id}/files")
async def register_upload_files(
    *, server_id: str, upload_id: str, payload: ImportFilesRegister, db: DbSession, current_user: CurrentUser
):
    """
    EN: Register one page of the file list. The last page tells about files that already exist at the destination.
    JA: ファイル一覧の 1 ページを登録する。最後のページでは、送り先にすでにあるファイルについて返す。
    """
    session = await _open(db, server_id, upload_id, current_user)
    answer = await uploads.register(
        db,
        session,
        current_user,
        scan=payload.scan,
        files=payload.files,
        dirs=payload.empty_dirs,
        final=payload.final,
    )
    return await _with_state(db, session, current_user, answer) if payload.final else answer


@router.post("/{server_id}/uploads/{upload_id}/conflicts")
async def answer_upload_conflicts(
    *, server_id: str, upload_id: str, payload: FileUploadAnswer, db: DbSession, current_user: CurrentUser
):
    """
    EN: Decide once for all files whose name is taken, and return the files that need not be sent.
    JA: 名前が使われているファイルの扱いを一度にまとめて決め、送る必要のないファイルを返す。
    """
    session = await _open(db, server_id, upload_id, current_user)
    answer = await uploads.answer_conflicts(db, session, current_user, payload.policy)
    return await _with_state(db, session, current_user, answer)


@router.put("/{server_id}/uploads/{upload_id}/batch")
async def receive_upload_batch(
    *, server_id: str, upload_id: str, request: Request, db: DbSession, current_user: CurrentUser
):
    session = await _open(db, server_id, upload_id, current_user)
    answer = await batch_svc.receive_batch(db, session, request.stream())
    return await _with_state(db, session, current_user, answer) if answer["upload_complete"] else answer


@router.put("/{server_id}/uploads/{upload_id}/compare")
async def compare_upload_samples(
    *,
    server_id: str,
    upload_id: str,
    request: Request,
    discard: Annotated[bool, Query()] = False,
    db: DbSession,
    current_user: CurrentUser,
):
    session = await _open(db, server_id, upload_id, current_user)
    return await batch_svc.find_differing(db, session, request.stream(), discard=discard)


@router.post("/{server_id}/uploads/{upload_id}/skip")
async def skip_upload_files(
    *, server_id: str, upload_id: str, payload: ImportFilesSkip, db: DbSession, current_user: CurrentUser
):
    session = await _open(db, server_id, upload_id, current_user)
    answer = await batch_svc.skip_files(db, session, current_user, payload.file_ids)
    return await _with_state(db, session, current_user, answer)


@router.post("/{server_id}/uploads/{upload_id}/place")
async def place_upload(
    *, server_id: str, upload_id: str, payload: FileUploadPlace, db: DbSession, current_user: CurrentUser
):
    """
    EN: Try again to place files that are waiting, stopping the server first if asked to.
    JA: 配置を待っているファイルを、もう一度配置する。求められた場合は、先にサーバーを停止する。
    """
    session = await _open(db, server_id, upload_id, current_user)
    if payload.mode == "stop":
        await uploads.require_stop_permission(db, current_user, server_id)
    await uploads.request_placement(db, session, payload.mode)
    return await _with_state(db, session, current_user, {})


@router.delete("/{server_id}/uploads/{upload_id}")
async def cancel_file_upload(*, server_id: str, upload_id: str, db: DbSession, current_user: CurrentUser):
    """
    EN: Cancel an upload. The destination stays as it was before.
    JA: アップロードを取り消す。送り先は元のまま変わらない。
    """
    session = await _open(db, server_id, upload_id, current_user)
    await uploads.cancel(db, session, current_user)
    return {"status": session.status}
