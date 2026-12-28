# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Embedded SFTP server based on asyncssh providing secure file management, MFA, and server isolation.
JA: MFA およびサーバー単位のディレクトリ隔離に対応した、asyncssh ベースの内蔵 SFTP サーバー。
"""

from __future__ import annotations

import inspect
import logging
import os
import posixpath
import stat as stat_mod
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

import asyncssh
from core.config import settings
from core.dependencies import AdminUser
from fastapi import APIRouter, Request

from services.path_safety import is_protected_launch_file, is_staging_name, is_work_folder, iter_protected_launch_files

logger = logging.getLogger(__name__)

# MFA コード入力プロンプトの文言 (ユーザー言語別)。
_SFTP_MFA_TEXT = {
    "ja": {
        "instructions": "二要素認証 (2FA) が有効です。認証アプリの 6 桁コードまたはリカバリーコードを入力してください。",
        "prompt": "認証コード (Verification / Recovery Code): ",
    },
    "en": {
        "instructions": "Two-factor authentication (2FA) is enabled. Enter your 6-digit authenticator code or a recovery code.",
        "prompt": "Verification / Recovery Code: ",
    },
}


def _mfa_text(language: str) -> dict:
    """
    EN: Return localized MFA verification prompt text for user language preference.
    JA: 接続ユーザーの言語設定に応じたローカライズされた MFA プロンプト文言を返す。
    """
    lang = (language or "").lower()
    if lang.startswith("ja"):
        return _SFTP_MFA_TEXT["ja"]
    return _SFTP_MFA_TEXT["en"]


@dataclass(frozen=True)
class ServerFileScope:
    """
    EN: Per-server virtual directory mapping and resolved SFTP file permissions for a session.
    JA: セッション単位で解決されたサーバー仮想ディレクトリ対応関係と SFTP ファイル操作権限。
    """

    server_id: str
    virtual_name: str
    root_real_path: str
    can_read: bool
    can_write: bool
    can_delete: bool


async def build_sftp_server_scopes(db, user, servers_dir: str) -> List[ServerFileScope]:
    """
    EN: Resolve authorized SFTP server directory scopes and file permissions for a user.
    JA: 指定ユーザーに対して許可された SFTP サーバースコープおよびファイル操作権限一覧を解決する。
    """
    from models import MinecraftServer
    from sqlalchemy import select

    from services import permission_service as perms
    from services.server_order_service import server_order_clauses

    rows = (await db.execute(select(MinecraftServer).order_by(*server_order_clauses()))).scalars().all()
    servers_real = os.path.realpath(servers_dir)
    allowed = await perms.allowed_server_ids(db, user)
    scopes: List[ServerFileScope] = []
    used_names: set[str] = set()

    for srv in rows:
        if not perms.server_scope_allows(allowed, srv.id):
            continue
        if not await perms.user_has_server_permission(db, user, "server.file.read", srv.id):
            continue
        raw_dir = (srv.directory or "").strip()
        if not raw_dir:
            continue
        srv_real = os.path.realpath(raw_dir)
        try:
            rel = os.path.relpath(srv_real, servers_real)
            candidate = (
                rel
                if (rel not in (".", "..") and not rel.startswith("..") and os.sep not in rel)
                else os.path.basename(srv_real)
            )
        except ValueError:
            candidate = os.path.basename(srv_real)
        virtual_name = (candidate or srv.name or srv.id).replace("/", "_").replace("\\", "_")
        if not virtual_name or virtual_name in (".", "..") or virtual_name in used_names:
            virtual_name = f"{virtual_name or 'server'}-{srv.id[:8]}"
        used_names.add(virtual_name)

        can_write = await perms.user_has_server_permission(db, user, "server.file.write", srv.id)
        can_delete = await perms.user_has_server_permission(db, user, "server.file.delete", srv.id)
        scopes.append(
            ServerFileScope(
                server_id=srv.id,
                virtual_name=virtual_name,
                root_real_path=srv_real,
                can_read=True,
                can_write=bool(can_write),
                can_delete=bool(can_delete),
            )
        )
    return scopes


def _is_within_real_root(candidate_real: str, root_real: str) -> bool:
    """
    EN: Return True only when a resolved real path is identical to or strictly inside root_real.
    JA: realpath 解決済みパスが許可された基底ディレクトリ自体またはその配下にある場合のみ True を返す。
    """
    root_norm = os.path.normcase(os.path.normpath(root_real))
    cand_norm = os.path.normcase(os.path.normpath(candidate_real))
    return cand_norm == root_norm or cand_norm.startswith(root_norm + os.sep)


def _local_from_sftp(path: bytes) -> str:
    """
    EN: Turn a path from asyncssh into one for the operating system. On Windows asyncssh writes the drive as "/C:/...",
        which Python would read as a folder named "C:" on the current drive.
    JA: asyncssh のパスを、OS で使える形に直す。Windows の asyncssh はドライブを「/C:/...」と書くが、Python はこれを
        現在のドライブにある「C:」という名前のフォルダと解釈してしまう。
    """
    local = os.fsdecode(path)
    if os.name == "nt":
        if local[:1] == "/" and local[2:3] == ":":
            local = local[1:]
        local = local.replace("/", "\\")
    return local


def _sftp_from_local(local: str) -> bytes:
    """
    EN: Reverse of _local_from_sftp.
    JA: _local_from_sftp の逆変換。
    """
    path = os.fsencode(local)
    if os.name == "nt":
        path = path.replace(b"\\", b"/")
        if path[1:2] == b":":
            path = b"/" + path
    return path


def _read_link(path: str) -> str:
    """
    EN: Return the target of a link without the "\\\\?\\" prefix of Windows, which hides that it is inside a folder.
    JA: リンク先を返す。Windows が付ける「\\\\?\\」があると、フォルダの中にあると判定できないため取り除く。
    """
    target = os.readlink(path)
    return target[4:] if os.name == "nt" and target.startswith("\\\\?\\") else target


def _virtual_root_attrs() -> asyncssh.SFTPAttrs:
    """
    EN: Build synthetic read-only directory attributes for the non-admin virtual SFTP root (`/`).
    JA: 非管理者向け仮想 SFTP ルート (`/`) の読み取り専用ディレクトリ属性を構築する。
    """
    now = int(time.time())
    return asyncssh.SFTPAttrs(
        type=asyncssh.FILEXFER_TYPE_DIRECTORY,
        size=0,
        uid=0,
        gid=0,
        permissions=stat_mod.S_IFDIR | 0o555,
        atime=now,
        mtime=now,
        nlink=2,
    )


# ─────────────────────────────────────────────────────────────
# SFTPのファイルシステムハンドラ
# ─────────────────────────────────────────────────────────────


class SectorTailSFTPServer(asyncssh.SFTPServer):
    """
    EN: SectorTail SFTP server enforcing virtual server-root isolation and realpath symlink containment.
    JA: 仮想サーバースコープ隔離および realpath による symlink 脱出防止を強制する SFTP サーバー実装。
    """

    def __init__(
        self,
        conn,
        servers_dir: str,
        username: str,
        is_admin: bool,
        server_scopes: Optional[List[ServerFileScope]] = None,
    ):
        root = os.fsencode(os.path.abspath(servers_dir)) if is_admin else None
        super().__init__(conn, chroot=root)
        self.servers_dir = os.path.abspath(servers_dir)
        self._servers_real = os.path.realpath(self.servers_dir)
        self.username = username
        self.is_admin = bool(is_admin)
        self._scopes: List[ServerFileScope] = list(server_scopes or [])
        self._scopes_by_name: Dict[str, ServerFileScope] = {s.virtual_name: s for s in self._scopes}
        logger.info(
            "SFTP session opened: user=%s, admin=%s, scopes=%d",
            username,
            self.is_admin,
            len(self._scopes),
        )

    @staticmethod
    def _decode_virtual_parts(path: bytes | str) -> List[str]:
        raw = path.encode("utf-8", errors="surrogateescape") if isinstance(path, str) else path
        if os.name == "nt":
            raw = raw.replace(b"\\", b"/")
        norm = posixpath.normpath(posixpath.join(b"/", raw))
        text = norm.decode("utf-8", errors="strict")
        return [p for p in text.split("/") if p]

    def _resolve_admin_local(self, path: bytes, *, follow_leaf: bool = True) -> str:
        """
        EN: Map an admin virtual path under SERVERS_DIR and verify realpath does not escape via symlinks.
        JA: 管理者向け仮想パスを SERVERS_DIR 配下へ解決し、symlink 経由の脱出を realpath で検証する。
        """
        mapped = _local_from_sftp(super().map_path(path))
        parent_real = os.path.realpath(os.path.dirname(mapped))
        if not _is_within_real_root(parent_real, self._servers_real):
            raise asyncssh.SFTPPermissionDenied("Access outside servers root denied")
        if follow_leaf:
            leaf_real = os.path.realpath(mapped)
            if not _is_within_real_root(leaf_real, self._servers_real):
                raise asyncssh.SFTPPermissionDenied("Symlink escapes servers root")
            return leaf_real
        return os.path.join(parent_real, os.path.basename(mapped))

    def _resolve_scoped(
        self,
        path: bytes,
        *,
        action: str,
        follow_leaf: bool = True,
        allow_virtual_root: bool = False,
        allow_server_root: bool = False,
    ) -> Tuple[Optional[ServerFileScope], Optional[str]]:
        """
        EN: Resolve a client path against per-server SFTP scopes, permissions, and realpath boundaries.
        JA: クライアントパスをサーバー単位スコープ、ファイル権限、および realpath 境界に対して検証・解決する。
        """
        try:
            parts = self._decode_virtual_parts(path)
        except UnicodeDecodeError as exc:
            raise asyncssh.SFTPNoSuchFile("Invalid path encoding") from exc

        if not parts:
            if allow_virtual_root and action in ("read", "list", "stat"):
                return None, None
            raise asyncssh.SFTPPermissionDenied("Virtual root is read-only")

        scope = self._scopes_by_name.get(parts[0])
        if scope is None:
            raise asyncssh.SFTPNoSuchFile("No such server directory")

        if len(parts) == 1:
            if not allow_server_root or action not in ("read", "list", "stat"):
                raise asyncssh.SFTPPermissionDenied("Cannot modify server root directory")
            if not scope.can_read:
                raise asyncssh.SFTPPermissionDenied("Read permission required")
            return scope, scope.root_real_path

        if action in ("read", "list", "stat") and not scope.can_read:
            raise asyncssh.SFTPPermissionDenied("Read permission required")
        if action == "write" and not scope.can_write:
            raise asyncssh.SFTPPermissionDenied("Write permission required")
        if action == "delete" and not scope.can_delete:
            raise asyncssh.SFTPPermissionDenied("Delete permission required")
        if action == "read_write" and not (scope.can_read and scope.can_write):
            raise asyncssh.SFTPPermissionDenied("Read and write permissions required")

        rel_posix = "/".join(parts[1:])
        if action in ("write", "delete", "read_write") and is_protected_launch_file(rel_posix):
            raise asyncssh.SFTPPermissionDenied("i18n:api.files.launch_script_admin_only")

        candidate = os.path.join(scope.root_real_path, *parts[1:])
        parent_real = os.path.realpath(os.path.dirname(candidate))
        if not _is_within_real_root(parent_real, scope.root_real_path):
            raise asyncssh.SFTPPermissionDenied("Path escapes server directory")

        if follow_leaf:
            leaf_real = os.path.realpath(candidate)
            if not _is_within_real_root(leaf_real, scope.root_real_path):
                raise asyncssh.SFTPPermissionDenied("Symlink escapes server directory")
            return scope, leaf_real

        return scope, os.path.join(parent_real, parts[-1])

    @staticmethod
    def _to_virtual_bytes(scope: ServerFileScope, local_real: str) -> bytes:
        rel = os.path.relpath(local_real, scope.root_real_path)
        base = b"/" + scope.virtual_name.encode("utf-8")
        if rel == ".":
            return base
        return posixpath.join(base, *[p.encode("utf-8") for p in rel.split(os.sep)])

    def map_path(self, path: bytes) -> bytes:
        if self.is_admin:
            return os.fsencode(self._resolve_admin_local(path, follow_leaf=True))
        _, local_path = self._resolve_scoped(
            path,
            action="read",
            follow_leaf=True,
            allow_virtual_root=False,
            allow_server_root=True,
        )
        assert local_path is not None
        return os.fsencode(local_path)

    def reverse_map_path(self, path: bytes) -> bytes:
        if self.is_admin:
            return super().reverse_map_path(path)
        local_real = os.path.realpath(os.fsdecode(path))
        for scope in self._scopes:
            if _is_within_real_root(local_real, scope.root_real_path):
                return self._to_virtual_bytes(scope, local_real)
        raise asyncssh.SFTPNoSuchFile("File not found")

    def open(self, path: bytes, pflags: int, attrs: asyncssh.SFTPAttrs):
        write_flags = asyncssh.FXF_WRITE | asyncssh.FXF_APPEND | asyncssh.FXF_CREAT | asyncssh.FXF_TRUNC
        wants_write = bool(pflags & write_flags)
        wants_read = bool(pflags & asyncssh.FXF_READ) or not wants_write

        if self.is_admin:
            self._resolve_admin_local(path, follow_leaf=True)
        else:
            if wants_read and wants_write:
                action = "read_write"
            elif wants_write:
                action = "write"
            else:
                action = "read"
            self._resolve_scoped(
                path,
                action=action,
                follow_leaf=True,
                allow_virtual_root=False,
                allow_server_root=False,
            )

        return super().open(path, pflags, attrs)

    def open56(self, path: bytes, desired_access: int, flags: int, attrs: asyncssh.SFTPAttrs):
        disp = flags & asyncssh.FXF_ACCESS_DISPOSITION
        wants_write = bool(
            desired_access & (asyncssh.ACE4_WRITE_DATA | asyncssh.ACE4_APPEND_DATA | asyncssh.ACE4_WRITE_ATTRIBUTES)
        ) or disp in (
            asyncssh.FXF_CREATE_NEW,
            asyncssh.FXF_CREATE_TRUNCATE,
            asyncssh.FXF_OPEN_OR_CREATE,
            asyncssh.FXF_TRUNCATE_EXISTING,
        )
        wants_read = bool(desired_access & asyncssh.ACE4_READ_DATA) or not wants_write
        if not self.is_admin and (flags & asyncssh.FXF_DELETE_ON_CLOSE):
            self._resolve_scoped(path, action="delete", follow_leaf=False)

        if self.is_admin:
            self._resolve_admin_local(path, follow_leaf=True)
        else:
            action = "read_write" if (wants_read and wants_write) else ("write" if wants_write else "read")
            self._resolve_scoped(
                path,
                action=action,
                follow_leaf=True,
                allow_virtual_root=False,
                allow_server_root=False,
            )

        return super().open56(path, desired_access, flags, attrs)

    def lstat(self, path: bytes):
        if self.is_admin:
            local_path = self._resolve_admin_local(path, follow_leaf=False)
            return os.lstat(local_path)
        scope, local_path = self._resolve_scoped(
            path,
            action="stat",
            follow_leaf=False,
            allow_virtual_root=True,
            allow_server_root=True,
        )
        if scope is None:
            return _virtual_root_attrs()
        assert local_path is not None
        return os.lstat(local_path)

    def stat(self, path: bytes):
        if self.is_admin:
            local_path = self._resolve_admin_local(path, follow_leaf=True)
            return os.stat(local_path)
        scope, local_path = self._resolve_scoped(
            path,
            action="stat",
            follow_leaf=True,
            allow_virtual_root=True,
            allow_server_root=True,
        )
        if scope is None:
            return _virtual_root_attrs()
        assert local_path is not None
        return os.stat(local_path)

    def setstat(self, path: bytes, attrs: asyncssh.SFTPAttrs) -> None:
        if self.is_admin:
            self._resolve_admin_local(path, follow_leaf=True)
        else:
            self._resolve_scoped(path, action="write", follow_leaf=True)
        super().setstat(path, attrs)

    def lsetstat(self, path: bytes, attrs: asyncssh.SFTPAttrs) -> None:
        if self.is_admin:
            self._resolve_admin_local(path, follow_leaf=False)
        else:
            self._resolve_scoped(path, action="write", follow_leaf=False)
        super().lsetstat(path, attrs)

    def listdir(self, path: bytes) -> List[bytes]:
        if self.is_admin:
            local_path = self._resolve_admin_local(path, follow_leaf=True)
            names = os.listdir(local_path)
            if local_path == self._servers_real:
                names = [name for name in names if not is_staging_name(name)]
            return [b".", b".."] + [os.fsencode(n) for n in names]
        scope, local_path = self._resolve_scoped(
            path,
            action="list",
            follow_leaf=True,
            allow_virtual_root=True,
            allow_server_root=True,
        )
        if scope is None:
            entries = [b".", b".."]
            for s in self._scopes:
                if os.path.isdir(s.root_real_path):
                    entries.append(s.virtual_name.encode("utf-8"))
            return entries
        assert local_path is not None
        names = os.listdir(local_path)
        if local_path == scope.root_real_path:
            names = [name for name in names if not is_work_folder(name)]
        return [b".", b".."] + [os.fsencode(n) for n in names]

    def mkdir(self, path: bytes, attrs: asyncssh.SFTPAttrs) -> None:
        if self.is_admin:
            local_path = self._resolve_admin_local(path, follow_leaf=True)
        else:
            _, local_path = self._resolve_scoped(path, action="write", follow_leaf=True)
            assert local_path is not None
        mode = 0o777 if attrs.permissions is None else attrs.permissions
        os.mkdir(local_path, mode)

    def rmdir(self, path: bytes) -> None:
        if self.is_admin:
            local_path = self._resolve_admin_local(path, follow_leaf=False)
        else:
            _, local_path = self._resolve_scoped(path, action="delete", follow_leaf=False)
            assert local_path is not None
        os.rmdir(local_path)

    def remove(self, path: bytes) -> None:
        if self.is_admin:
            local_path = self._resolve_admin_local(path, follow_leaf=False)
        else:
            _, local_path = self._resolve_scoped(path, action="delete", follow_leaf=False)
            assert local_path is not None
        os.remove(local_path)

    @staticmethod
    def _reject_launch_file_tree(local_path: str) -> None:
        """
        EN: Refuse to relocate a directory that contains protected launch files.
        JA: 保護対象の起動ファイルを含むディレクトリの移動を拒否する。
        """
        if next(iter_protected_launch_files(local_path), None) is not None:
            raise asyncssh.SFTPPermissionDenied("i18n:api.files.launch_script_admin_only")

    def rename(self, oldpath: bytes, newpath: bytes) -> None:
        if self.is_admin:
            old_local = self._resolve_admin_local(oldpath, follow_leaf=False)
            new_local = self._resolve_admin_local(newpath, follow_leaf=True)
        else:
            old_scope, old_local = self._resolve_scoped(oldpath, action="write", follow_leaf=False)
            new_scope, new_local = self._resolve_scoped(newpath, action="write", follow_leaf=True)
            if old_scope is None or new_scope is None or old_scope.server_id != new_scope.server_id:
                raise asyncssh.SFTPPermissionDenied("Cross-server rename is not permitted")
            assert old_local is not None and new_local is not None
            self._reject_launch_file_tree(old_local)
        if os.path.lexists(new_local):
            raise asyncssh.SFTPFileAlreadyExists("Destination already exists")
        os.rename(old_local, new_local)

    def posix_rename(self, oldpath: bytes, newpath: bytes) -> None:
        if self.is_admin:
            old_local = self._resolve_admin_local(oldpath, follow_leaf=False)
            new_local = self._resolve_admin_local(newpath, follow_leaf=False)
        else:
            old_scope, old_local = self._resolve_scoped(oldpath, action="write", follow_leaf=False)
            new_scope, new_local = self._resolve_scoped(newpath, action="write", follow_leaf=False)
            if old_scope is None or new_scope is None or old_scope.server_id != new_scope.server_id:
                raise asyncssh.SFTPPermissionDenied("Cross-server rename is not permitted")
            assert old_local is not None and new_local is not None
            self._reject_launch_file_tree(old_local)
            if os.path.lexists(new_local) and not new_scope.can_delete:
                raise asyncssh.SFTPPermissionDenied("Delete permission required to overwrite target")
        os.replace(old_local, new_local)

    def realpath(self, path: bytes) -> bytes:
        if self.is_admin:
            local_real = self._resolve_admin_local(path, follow_leaf=True)
            return super().reverse_map_path(_sftp_from_local(local_real))
        scope, local_real = self._resolve_scoped(
            path,
            action="read",
            follow_leaf=True,
            allow_virtual_root=True,
            allow_server_root=True,
        )
        if scope is None:
            return b"/"
        assert local_real is not None
        return self._to_virtual_bytes(scope, local_real)

    def readlink(self, path: bytes) -> bytes:
        if self.is_admin:
            local_link = self._resolve_admin_local(path, follow_leaf=False)
            raw_target = _read_link(local_link)
            joined = os.path.realpath(os.path.join(os.path.dirname(local_link), raw_target))
            if not _is_within_real_root(joined, self._servers_real):
                raise asyncssh.SFTPPermissionDenied("Symlink points outside servers root")
            return super().reverse_map_path(_sftp_from_local(joined))
        scope, local_link = self._resolve_scoped(path, action="read", follow_leaf=False)
        assert scope is not None and local_link is not None
        raw_target = _read_link(local_link)
        joined = os.path.realpath(os.path.join(os.path.dirname(local_link), raw_target))
        if not _is_within_real_root(joined, scope.root_real_path):
            raise asyncssh.SFTPPermissionDenied("Symlink points outside server directory")
        return self._to_virtual_bytes(scope, joined)

    def symlink(self, oldpath: bytes, newpath: bytes) -> None:
        if not self.is_admin:
            raise asyncssh.SFTPPermissionDenied("Symbolic link creation is restricted")
        new_local = self._resolve_admin_local(newpath, follow_leaf=False)
        if posixpath.isabs(oldpath):
            target_local = self._resolve_admin_local(oldpath, follow_leaf=True)
            link_target = os.path.relpath(target_local, start=os.path.dirname(new_local))
        else:
            joined = os.path.realpath(os.path.join(os.path.dirname(new_local), os.fsdecode(oldpath)))
            if not _is_within_real_root(joined, self._servers_real):
                raise asyncssh.SFTPPermissionDenied("Symlink escapes servers root")
            link_target = os.fsdecode(oldpath)
        os.symlink(link_target, new_local)

    def link(self, oldpath: bytes, newpath: bytes) -> None:
        if self.is_admin:
            old_local = self._resolve_admin_local(oldpath, follow_leaf=True)
            new_local = self._resolve_admin_local(newpath, follow_leaf=False)
        else:
            old_scope, old_local = self._resolve_scoped(oldpath, action="write", follow_leaf=True)
            new_scope, new_local = self._resolve_scoped(newpath, action="write", follow_leaf=False)
            if old_scope is None or new_scope is None or old_scope.server_id != new_scope.server_id:
                raise asyncssh.SFTPPermissionDenied("Cross-server link is not permitted")
            assert old_local is not None and new_local is not None
        os.link(old_local, new_local)

    def statvfs(self, path: bytes):
        if self.is_admin:
            local_path = self._resolve_admin_local(path, follow_leaf=True)
        else:
            scope, local_path = self._resolve_scoped(
                path,
                action="stat",
                follow_leaf=True,
                allow_virtual_root=True,
                allow_server_root=True,
            )
            if scope is None:
                local_path = self._servers_real
            assert local_path is not None
        try:
            return os.statvfs(local_path)
        except AttributeError as exc:
            raise asyncssh.SFTPOpUnsupported("statvfs not supported") from exc


class _RevalidatingSFTPServer(SectorTailSFTPServer):
    """
    EN: Live asyncssh wrapper enforcing periodic user active-status and scope revalidation on open SFTP sessions.
    JA: 開設中の SFTP セッションに対してユーザーの有効状態およびサーバースコープの定期再検証を強制するラッパー。
    """

    def __init__(
        self,
        conn,
        servers_dir: str,
        username: str,
        is_admin: bool,
        server_scopes: Optional[List[ServerFileScope]] = None,
        revalidate_callback=None,
        revalidate_interval_sec: float = 30.0,
    ):
        super().__init__(conn, servers_dir, username, is_admin, server_scopes=server_scopes)
        self._revalidate_callback = revalidate_callback
        self._revalidate_interval_sec = revalidate_interval_sec
        self._last_revalidated = time.monotonic()

    async def _ensure_revalidated(self) -> None:
        if self._revalidate_callback is None:
            return
        now = time.monotonic()
        if now - self._last_revalidated < self._revalidate_interval_sec:
            return
        state = await self._revalidate_callback(self.username)
        if not state or not state.get("is_active", False):
            raise asyncssh.SFTPPermissionDenied("SFTP authorization revoked")
        self.is_admin = bool(state.get("is_admin", False))
        new_scopes = list(state.get("server_scopes") or [])
        self._scopes = new_scopes
        self._scopes_by_name = {s.virtual_name: s for s in new_scopes}
        if not self.is_admin and not self._scopes:
            raise asyncssh.SFTPPermissionDenied("SFTP server access revoked")
        self._last_revalidated = now

    async def open(self, path: bytes, pflags: int, attrs: asyncssh.SFTPAttrs):
        await self._ensure_revalidated()
        return super().open(path, pflags, attrs)

    async def open56(self, path: bytes, desired_access: int, flags: int, attrs: asyncssh.SFTPAttrs):
        await self._ensure_revalidated()
        return super().open56(path, desired_access, flags, attrs)

    async def lstat(self, path: bytes):
        await self._ensure_revalidated()
        return super().lstat(path)

    async def stat(self, path: bytes):
        await self._ensure_revalidated()
        return super().stat(path)

    async def setstat(self, path: bytes, attrs: asyncssh.SFTPAttrs) -> None:
        await self._ensure_revalidated()
        super().setstat(path, attrs)

    async def lsetstat(self, path: bytes, attrs: asyncssh.SFTPAttrs) -> None:
        await self._ensure_revalidated()
        super().lsetstat(path, attrs)

    async def listdir(self, path: bytes) -> List[bytes]:
        await self._ensure_revalidated()
        return super().listdir(path)

    async def mkdir(self, path: bytes, attrs: asyncssh.SFTPAttrs) -> None:
        await self._ensure_revalidated()
        super().mkdir(path, attrs)

    async def rmdir(self, path: bytes) -> None:
        await self._ensure_revalidated()
        super().rmdir(path)

    async def remove(self, path: bytes) -> None:
        await self._ensure_revalidated()
        super().remove(path)

    async def rename(self, oldpath: bytes, newpath: bytes) -> None:
        await self._ensure_revalidated()
        super().rename(oldpath, newpath)

    async def posix_rename(self, oldpath: bytes, newpath: bytes) -> None:
        await self._ensure_revalidated()
        super().posix_rename(oldpath, newpath)

    async def realpath(self, path: bytes) -> bytes:
        await self._ensure_revalidated()
        return super().realpath(path)

    async def readlink(self, path: bytes) -> bytes:
        await self._ensure_revalidated()
        return super().readlink(path)

    async def symlink(self, oldpath: bytes, newpath: bytes) -> None:
        await self._ensure_revalidated()
        super().symlink(oldpath, newpath)

    async def link(self, oldpath: bytes, newpath: bytes) -> None:
        await self._ensure_revalidated()
        super().link(oldpath, newpath)

    async def statvfs(self, path: bytes):
        await self._ensure_revalidated()
        return super().statvfs(path)


# ─────────────────────────────────────────────────────────────
# SSH接続ハンドラ
# ─────────────────────────────────────────────────────────────


_MAX_SSH_MFA_FAILURES = 5


async def _call_auth_cb(cb, arg1: str, arg2: str, peer_ip: str):
    """
    EN: Invoke a 2-argument or 3-argument async authentication/MFA callback passing peer_ip when supported.
    JA: 引数個数を検査し、対応しているコールバックには peer_ip を第 3 引数として渡して非同期呼び出しする。
    """
    try:
        sig = inspect.signature(cb)
        params = list(sig.parameters.values())
        accepts_peer = len(params) >= 3 or any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in params)
    except (TypeError, ValueError):
        accepts_peer = False
    if accepts_peer:
        return await cb(arg1, arg2, peer_ip)
    return await cb(arg1, arg2)


class SectorTailSSHServer(asyncssh.SSHServer):
    """
    EN: SSH server handler integrating SectorTail authentication, MFA, and connection session metadata.
    JA: SectorTail の認証、MFA、および接続セッションメタデータを統合した SSH サーバーハンドラ。
    """

    def __init__(self, auth_callback, mfa_callback=None):
        self.auth_callback = auth_callback
        # EN: Optional MFA verification callback `(username, code[, peer_ip]) -> bool`.
        # JA: MFA 検証コールバック `(username, code[, peer_ip]) -> bool`。
        self.mfa_callback = mfa_callback
        self._conn = None
        self._username: Optional[str] = None
        self._is_admin: bool = False
        self._server_scopes: List[ServerFileScope] = []
        self._language: str = ""
        # パスワード検証済みだが MFA コード待ちの状態フラグ
        self._mfa_pending: bool = False
        self._mfa_failures: int = 0

    def _peer_ip(self) -> str:
        if self._conn is None:
            return "sftp"
        peer = self._conn.get_extra_info("peername")
        if isinstance(peer, (tuple, list)) and peer:
            return str(peer[0])
        return "sftp"

    def connection_made(self, conn):
        peer = conn.get_extra_info("peername")
        logger.info("SFTP connection from %s", peer)
        self._conn = conn

    def connection_lost(self, exc):
        if exc:
            logger.warning("SFTP connection error: %s", exc)

    def password_auth_supported(self):
        return True

    def kbdint_auth_supported(self):
        # EN: Enable Keyboard-Interactive auth for MFA challenge-response prompts.
        # JA: MFA コードのチャレンジレスポンス入力に使用するため Keyboard-Interactive 認証を有効化する。
        return True

    def _bind_connection_identity(self) -> None:
        if self._conn is not None:
            self._conn._username = self._username or "unknown"
            self._conn._is_admin = bool(self._is_admin)
            self._conn._server_scopes = list(self._server_scopes)

    async def validate_password(self, username, password):
        """
        EN: Validate SSH user credentials, denying unrotated bootstrap passwords and prompting for MFA when required.
        JA: SSH 資格情報を検証し、初期パスワード未変更アカウントを拒否した上で必要に応じ MFA チャレンジへ誘導する。
        """
        self._mfa_pending = False
        self._mfa_failures = 0
        result = await _call_auth_cb(self.auth_callback, username, password, self._peer_ip())
        if not result or result.get("must_change_password"):
            if result and result.get("must_change_password"):
                logger.warning("SFTP: authentication denied for %s (must_change_password)", username)
            return False
        self._username = username
        self._is_admin = bool(result.get("is_admin", False))
        self._server_scopes = list(result.get("server_scopes") or [])
        self._language = result.get("language", "") or ""
        if result.get("mfa_required"):
            if not self.mfa_callback:
                logger.warning("SFTP: MFA required for %s but no mfa_callback configured", username)
                return False
            # パスワードは正しいが MFA コード未検証のため Keyboard-Interactive 認証へ移行する。
            self._mfa_pending = True
            logger.info("SFTP: password accepted for %s, awaiting MFA code", username)
            return False
        self._bind_connection_identity()
        return True

    def get_kbdint_challenge(self, username, lang, submethods):
        """
        EN: Return Keyboard-Interactive authentication challenge prompting for TOTP or recovery code.
        JA: TOTP またはリカバリーコードの入力を要求する Keyboard-Interactive 認証チャレンジを返す。
        """
        if not self._mfa_pending or self._username != username:
            return None
        text = _mfa_text(self._language)
        return ("", text["instructions"], "", [(text["prompt"], False)])

    async def validate_kbdint_response(self, username, responses):
        """
        EN: Verify submitted MFA verification or recovery code and finalize SSH connection identity.
        JA: 入力された MFA またはリカバリーコードを検証し、SSH 接続の本人属性を確定する。
        """
        if not self._mfa_pending or self._username != username:
            return False
        if not responses:
            return False
        code = (responses[0] or "").strip()
        if not code or not self.mfa_callback:
            return False
        ok = await _call_auth_cb(self.mfa_callback, username, code, self._peer_ip())
        if ok:
            self._mfa_pending = False
            self._mfa_failures = 0
            self._bind_connection_identity()
            logger.info("SFTP: MFA verification succeeded for %s", username)
            return True
        self._mfa_failures += 1
        if self._mfa_failures >= _MAX_SSH_MFA_FAILURES:
            self._mfa_pending = False
        logger.warning("SFTP: MFA verification failed for %s", username)
        return False


# ─────────────────────────────────────────────────────────────
# SFTPサービスクラス
# ─────────────────────────────────────────────────────────────


class SFTPService:
    """SFTPサーバーのライフサイクル管理"""

    def __init__(self):
        self._server: Optional[asyncssh.SSHAcceptor] = None
        self._running = False
        self._auth_callback = None
        self._mfa_callback = None
        self._revalidate_callback = None
        self.last_error: Optional[str] = None
        self.started_at: Optional[str] = None
        self.host_keys_loaded = False

    def configure_callbacks(self, auth_callback, mfa_callback=None, revalidate_callback=None) -> None:
        self._auth_callback = auth_callback
        self._mfa_callback = mfa_callback
        self._revalidate_callback = revalidate_callback

    async def start(
        self,
        auth_callback=None,
        mfa_callback=None,
        revalidate_callback=None,
        *,
        force: bool = False,
    ) -> bool:
        """
        EN: Start embedded SFTP server daemon task when enabled, using Ed25519 0600 host keys and disabling SCP.
        JA: SFTP が有効な場合に Ed25519 ホスト鍵（0600 権限）を生成・使用し SCP を無効化して内蔵 SFTP サーバーを起動する。
        """
        if auth_callback is not None:
            self._auth_callback = auth_callback
        if mfa_callback is not None:
            self._mfa_callback = mfa_callback
        if revalidate_callback is not None:
            self._revalidate_callback = revalidate_callback

        if not getattr(settings, "SFTP_ENABLED", False) and not force:
            self._running = False
            self.last_error = "i18n:sftp.disabled"
            return False
        if self._auth_callback is None:
            self.last_error = "i18n:sftp.auth_callback_not_configured"
            return False
        if self._running:
            return True
        self.last_error = None
        try:
            host_key_path = os.path.join(settings.DATA_DIR, "sftp_host_key")
            if not os.path.exists(host_key_path):
                key = asyncssh.generate_private_key("ssh-ed25519")
                tmp_key_path = f"{host_key_path}.tmp.{os.getpid()}"
                key.write_private_key(tmp_key_path)
                if os.name == "posix":
                    os.chmod(tmp_key_path, 0o600)
                os.replace(tmp_key_path, host_key_path)
                logger.info("SFTP host key generated: %s", host_key_path)
            elif os.name == "posix":
                try:
                    os.chmod(host_key_path, 0o600)
                except OSError:
                    pass

            servers_dir = os.path.abspath(settings.SERVERS_DIR)
            os.makedirs(servers_dir, exist_ok=True)
            revalidate_cb = self._revalidate_callback

            def sftp_factory(chan):
                conn = chan.get_connection() if hasattr(chan, "get_connection") else chan
                username = getattr(conn, "_username", "unknown")
                is_admin = getattr(conn, "_is_admin", False)
                server_scopes = getattr(conn, "_server_scopes", None)
                if revalidate_cb is not None:
                    return _RevalidatingSFTPServer(
                        chan,
                        servers_dir,
                        username,
                        is_admin,
                        server_scopes=server_scopes,
                        revalidate_callback=revalidate_cb,
                    )
                return SectorTailSFTPServer(
                    chan,
                    servers_dir,
                    username,
                    is_admin,
                    server_scopes=server_scopes,
                )

            self._server = await asyncssh.create_server(
                lambda: SectorTailSSHServer(self._auth_callback, self._mfa_callback),
                host=settings.SFTP_HOST,
                port=settings.SFTP_PORT,
                server_host_keys=[host_key_path],
                sftp_factory=sftp_factory,
                allow_scp=False,
            )
            self._running = True
            self.host_keys_loaded = True
            self.started_at = datetime.now(timezone.utc).isoformat()
            logger.info("SFTP server started on %s:%s", settings.SFTP_HOST, settings.SFTP_PORT)
            return True
        except (OSError, asyncssh.Error, ValueError) as exc:
            self._running = False
            self._server = None
            self.host_keys_loaded = False
            self.last_error = str(exc) or exc.__class__.__name__
            logger.error("SFTP server start failed: %s", self.last_error)
            return False

    async def restart(self) -> bool:
        if not getattr(settings, "SFTP_ENABLED", False):
            await self.stop()
            self.last_error = "i18n:sftp.disabled"
            return False
        if self._auth_callback is None:
            self.last_error = "i18n:sftp.auth_callback_not_configured"
            logger.error("SFTP server restart requested before initialisation")
            return False
        await self.stop()
        return await self.start(self._auth_callback, self._mfa_callback, self._revalidate_callback)

    async def stop(self):
        server = self._server
        self._server = None
        self._running = False
        self.host_keys_loaded = False
        if server:
            server.close()
            await server.wait_closed()
        logger.info("SFTP server stopped")

    def status(self) -> dict:
        enabled = bool(getattr(settings, "SFTP_ENABLED", False))
        return {
            "running": self._running,
            "port": settings.SFTP_PORT,
            "host": settings.SFTP_HOST,
            "host_keys_loaded": self.host_keys_loaded,
            "last_error": self.last_error,
            "started_at": self.started_at,
            "enabled": enabled,
            "connect_info": f"sftp://your-server:{settings.SFTP_PORT}" if enabled else "",
        }


def _create_server_handler(auth_callback, servers_dir: str, mfa_callback=None):
    """
    EN: Construct the SSH server handler configured with password and MFA verification callbacks.
    JA: パスワードおよび MFA 検証コールバックを備えた SSH サーバーハンドラを構築する。
    """
    return SectorTailSSHServer(auth_callback, mfa_callback)


# ─────────────────────────────────────────────────────────────
# SFTP router (status endpoint)
# ─────────────────────────────────────────────────────────────


sftp_router = APIRouter()


@sftp_router.get("/status")
async def sftp_status(*, request: Request, current_user: AdminUser):
    service = getattr(request.app.state, "sftp", None)
    if service is None:
        enabled = bool(getattr(settings, "SFTP_ENABLED", False))
        return {
            "running": False,
            "port": settings.SFTP_PORT,
            "host": settings.SFTP_HOST,
            "host_keys_loaded": False,
            "last_error": "i18n:sftp.disabled" if not enabled else "i18n:sftp.not_initialised",
            "started_at": None,
            "enabled": enabled,
        }
    return service.status()


@sftp_router.post("/restart")
async def restart_sftp(*, request: Request, current_user: AdminUser):
    service = getattr(request.app.state, "sftp", None)
    if service is None:
        enabled = bool(getattr(settings, "SFTP_ENABLED", False))
        return {
            "success": False,
            "running": False,
            "enabled": enabled,
            "last_error": "i18n:sftp.disabled" if not enabled else "i18n:sftp.not_initialised",
        }
    success = await service.restart()
    return {"success": success, **service.status()}
