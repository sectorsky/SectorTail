# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Password encryption of backup archives (STENC1) and of the passwords stored in backup profiles.
JA: バックアップアーカイブのパスワード暗号化 (STENC1) と、バックアップ設定に保存するパスワードの暗号化。
"""

from __future__ import annotations

import base64
import hashlib
import os
import struct
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from services.backup_state import BackupCancelled
from services.storage.streams import RangeReader


def encrypt_file(file_path: str, password: str) -> None:
    encrypt_file_with_progress(file_path, password, None)


def encrypt_profile_password(plain: str | None) -> str:
    """
    EN: Encrypt a backup profile archive password for database storage using Fernet.
    JA: バックアッププロファイルのアーカイブ暗号化パスワードをデータベース保存用に暗号化する。
    """
    if not plain:
        return ""
    if plain.startswith("enc:v1:"):
        return plain
    from core.crypto import encrypt_str

    return f"enc:v1:{encrypt_str(plain)}"


def decrypt_profile_password(stored: str | None) -> str:
    """
    EN: Decrypt an encrypted backup profile archive password, preserving legacy plaintext values.
    JA: 暗号化済みバックアッププロファイルパスワードを復号し、従来の平文値もそのまま互換処理する。
    """
    if not stored:
        return ""
    if stored.startswith("enc:v1:"):
        from core.crypto import decrypt_str

        return decrypt_str(stored[len("enc:v1:") :])
    return stored


_STENC_MAGIC = b"STENC1\x00\x01"
_STENC_HEADER_STRUCT = struct.Struct(">8s16sIIHHI")
_STENC_CHUNK_HDR_STRUCT = struct.Struct(">12sI")
_STENC_DEFAULT_TIME_COST = 2
_STENC_DEFAULT_MEMORY_COST = 65536
_STENC_DEFAULT_PARALLELISM = 2
_STENC_DEFAULT_CHUNK_SIZE = 1024 * 1024


def _new_stenc_header(salt: bytes) -> bytes:
    return _STENC_HEADER_STRUCT.pack(
        _STENC_MAGIC,
        salt,
        _STENC_DEFAULT_TIME_COST,
        _STENC_DEFAULT_MEMORY_COST,
        _STENC_DEFAULT_PARALLELISM,
        0,
        _STENC_DEFAULT_CHUNK_SIZE,
    )


def _parse_stenc_header(header: bytes) -> tuple[bytes, int, int, int, int]:
    """
    EN: Return (salt, time cost, memory cost, parallelism, chunk size) after rejecting values that could exhaust memory.
    JA: メモリを使い切るおそれのある値を拒否したうえで、(ソルト, 時間コスト, メモリコスト, 並列度, チャンク長) を返す。
    """
    if len(header) != _STENC_HEADER_STRUCT.size:
        raise ValueError("i18n:backup.notif.decryption_failed")
    magic, salt, time_cost, memory_cost, parallelism, _reserved, chunk_size = _STENC_HEADER_STRUCT.unpack(header)
    if (
        magic != _STENC_MAGIC
        or not (1 <= time_cost <= 16 and 8192 <= memory_cost <= 1048576 and 1 <= parallelism <= 16)
        or not (4096 <= chunk_size <= 16 * 1024 * 1024)
    ):
        raise ValueError("i18n:backup.notif.decryption_failed")
    return salt, time_cost, memory_cost, parallelism, chunk_size


def _derive_stenc_key(
    password: str,
    salt: bytes,
    time_cost: int,
    memory_cost: int,
    parallelism: int,
) -> bytes:
    """
    EN: Derive a 256-bit AES key from an archive password using Argon2id.
    JA: Argon2id を用いてアーカイブパスワードから 256-bit AES 鍵を導出する。
    """
    from argon2.low_level import Type, hash_secret_raw

    return hash_secret_raw(
        secret=password.encode("utf-8"),
        salt=salt,
        time_cost=time_cost,
        memory_cost=memory_cost,
        parallelism=parallelism,
        hash_len=32,
        type=Type.ID,
    )


def _atomic_sibling_temp(target_path: str, tag: str) -> str:
    """
    EN: Build a unique sibling temporary path in the same directory for crash-safe atomic replacement.
    JA: 同一ディレクトリ内にアトミック置換用の一意な一時ファイルパスを生成する。
    """
    return f"{target_path}.{tag}.{os.getpid()}.{uuid.uuid4().hex[:8]}"


def is_encrypted_backup_file(file_path: str) -> bool:
    """
    EN: Detect whether an archive on disk uses SectorTail streaming AEAD (STENC1) or legacy Fernet encryption.
    JA: ディスク上のアーカイブがストリーミング AEAD（STENC1）または従来の Fernet で暗号化されているか判定する。
    """
    if not file_path or not os.path.isfile(file_path):
        return False
    try:
        with open(file_path, "rb") as fh:
            head = fh.read(8)
        return head.startswith(_STENC_MAGIC) or head.startswith(b"gAAAAA")
    except OSError:
        return False


is_fernet_encrypted_file = is_encrypted_backup_file


def _decrypt_stenc1(src_path: str, dst_path: str, password: str) -> None:
    """
    EN: Stream-decrypt a STENC1 chunked AES-256-GCM archive into dst_path using atomic sibling replacement.
    JA: STENC1 チャンク形式の AES-256-GCM 暗号化アーカイブをストリーム復号し出力先へアトミック置換保存する。
    """
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    tmp_path = _atomic_sibling_temp(dst_path, "dec.tmp")
    try:
        with open(src_path, "rb") as fin:
            header_bytes = fin.read(_STENC_HEADER_STRUCT.size)
            salt, time_cost, memory_cost, parallelism, chunk_size = _parse_stenc_header(header_bytes)
            key = _derive_stenc_key(password, salt, time_cost, memory_cost, parallelism)
            aesgcm = AESGCM(key)

            with open(tmp_path, "wb") as fout:
                chunk_index = 0
                saw_final = False
                while True:
                    hdr = fin.read(_STENC_CHUNK_HDR_STRUCT.size)
                    if not hdr:
                        break
                    if saw_final or len(hdr) != _STENC_CHUNK_HDR_STRUCT.size:
                        raise ValueError("i18n:backup.notif.decryption_failed")
                    nonce, ct_len = _STENC_CHUNK_HDR_STRUCT.unpack(hdr)
                    if ct_len < 16 or ct_len > chunk_size + 16:
                        raise ValueError("i18n:backup.notif.decryption_failed")
                    ct = fin.read(ct_len)
                    if len(ct) != ct_len:
                        raise ValueError("i18n:backup.notif.decryption_failed")

                    peek = fin.read(1)
                    is_eof = len(peek) == 0
                    if not is_eof:
                        fin.seek(-1, os.SEEK_CUR)
                    is_final = 1 if is_eof else 0
                    aad = header_bytes + struct.pack(">QB", chunk_index, is_final)
                    try:
                        pt = aesgcm.decrypt(nonce, ct, aad)
                    except InvalidTag as exc:
                        raise ValueError("i18n:backup.notif.decryption_failed") from exc
                    if pt:
                        fout.write(pt)
                    chunk_index += 1
                    if is_final == 1:
                        saw_final = True
                if not saw_final:
                    raise ValueError("i18n:backup.notif.decryption_failed")
                fout.flush()
                os.fsync(fout.fileno())
        os.replace(tmp_path, dst_path)
    except BaseException:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise


def decrypt_file_to(src_path: str, dst_path: str, password: str) -> None:
    """
    EN: Decrypt a STENC1 or legacy Fernet encrypted backup archive to dst_path using the archive password.
    JA: アーカイブパスワードを用いて STENC1 または従来の Fernet 暗号化アーカイブを復号して出力する。
    """
    from cryptography.fernet import Fernet, InvalidToken

    if not password:
        raise ValueError("i18n:backup.notif.decryption_password_required")

    with open(src_path, "rb") as fh:
        head = fh.read(8)

    if head.startswith(_STENC_MAGIC):
        _decrypt_stenc1(src_path, dst_path, password)
        return

    if head.startswith(b"gAAAAA"):
        key = base64.urlsafe_b64encode(hashlib.sha256(password.encode()).digest())
        cipher = Fernet(key)
        raw = Path(src_path).read_bytes()
        try:
            dec = cipher.decrypt(raw)
        except InvalidToken as exc:
            raise ValueError("i18n:backup.notif.decryption_failed") from exc
        tmp_path = _atomic_sibling_temp(dst_path, "fernet.tmp")
        try:
            with open(tmp_path, "wb") as fout:
                fout.write(dec)
                fout.flush()
                os.fsync(fout.fileno())
            os.replace(tmp_path, dst_path)
        except BaseException:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            raise
        return

    raise ValueError("i18n:backup.notif.decryption_failed")


def _emit_encrypt_progress(progress_cb: Any, done: int, total: int) -> None:
    if not progress_cb:
        return
    try:
        progress_cb(done, total)
    except BackupCancelled:
        raise
    except Exception:  # noqa: BLE001
        pass


class EncryptingSink:
    """
    EN: Encrypts data to STENC1 while it is written, for archives that never exist as a local file.
    JA: ローカルのファイルを作らないアーカイブのために、書き込みながら STENC1 で暗号化する。
    """

    def __init__(self, write: Callable[[bytes], Any], password: str):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        salt = os.urandom(16)
        self._header = _new_stenc_header(salt)
        self._aesgcm = AESGCM(
            _derive_stenc_key(
                password, salt, _STENC_DEFAULT_TIME_COST, _STENC_DEFAULT_MEMORY_COST, _STENC_DEFAULT_PARALLELISM
            )
        )
        self._write = write
        self._pending = bytearray()
        self._index = 0
        write(self._header)

    def write(self, data: bytes) -> None:
        # EN: Hold back a full chunk, because only the last one is marked as final.
        # JA: 終端の印は最後のチャンクにだけ付けるため、1 チャンク分は手元に残しておく。
        self._pending += data
        while len(self._pending) > _STENC_DEFAULT_CHUNK_SIZE:
            self._emit(bytes(self._pending[:_STENC_DEFAULT_CHUNK_SIZE]), final=False)
            del self._pending[:_STENC_DEFAULT_CHUNK_SIZE]

    def finish(self) -> None:
        self._emit(bytes(self._pending), final=True)
        self._pending.clear()

    def _emit(self, plain: bytes, *, final: bool) -> None:
        nonce = os.urandom(12)
        aad = self._header + struct.pack(">QB", self._index, int(final))
        ciphertext = self._aesgcm.encrypt(nonce, plain, aad)
        self._write(_STENC_CHUNK_HDR_STRUCT.pack(nonce, len(ciphertext)) + ciphertext)
        self._index += 1


class DecryptingReader(RangeReader):
    """
    EN: Decrypts only the requested part of a STENC1 archive. Every chunk before the last has the same size, so its
        position can be calculated. Closing it closes the source.
    JA: STENC1 アーカイブの必要な部分だけを復号する。最後以外のチャンクは同じ大きさなので、位置を計算できる。閉じると、
        元のファイルも閉じる。
    """

    _TAG_BYTES = 16

    def __init__(self, source: Any, size: int, password: str):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        super().__init__(0)
        self._source = source
        header = source.read(_STENC_HEADER_STRUCT.size)
        salt, time_cost, memory_cost, parallelism, self._chunk = _parse_stenc_header(header)
        self._header = header
        self._aesgcm = AESGCM(_derive_stenc_key(password, salt, time_cost, memory_cost, parallelism))
        self._stride = _STENC_CHUNK_HDR_STRUCT.size + self._chunk + self._TAG_BYTES
        body = size - len(header)
        self._count = -(-body // self._stride)
        per_chunk = self._stride - self._chunk
        overhead = self._count * per_chunk
        if self._count < 1 or body - (self._count - 1) * self._stride < per_chunk:
            raise ValueError("i18n:backup.notif.decryption_failed")
        self._size = body - overhead

    def _fetch(self, offset: int, length: int) -> bytes:
        first, last = offset // self._chunk, (offset + length - 1) // self._chunk
        self._source.seek(len(self._header) + first * self._stride)
        wanted = (last - first + 1) * self._stride
        data = bytearray()
        while len(data) < wanted and (part := self._source.read(wanted - len(data))):
            data += part
        plain = b"".join(
            self._decrypt(first + number, bytes(data[number * self._stride : (number + 1) * self._stride]))
            for number in range(last - first + 1)
        )
        start = offset - first * self._chunk
        return plain[start : start + length]

    def _decrypt(self, index: int, block: bytes) -> bytes:
        from cryptography.exceptions import InvalidTag

        size = _STENC_CHUNK_HDR_STRUCT.size
        if len(block) < size + self._TAG_BYTES:
            raise ValueError("i18n:backup.notif.decryption_failed")
        nonce, length = _STENC_CHUNK_HDR_STRUCT.unpack(block[:size])
        aad = self._header + struct.pack(">QB", index, int(index == self._count - 1))
        try:
            return self._aesgcm.decrypt(nonce, block[size : size + length], aad)
        except InvalidTag as exc:
            raise ValueError("i18n:backup.notif.decryption_failed") from exc

    def close(self) -> None:
        if not self.closed:
            self._source.close()
        super().close()


def is_stenc(head: bytes) -> bool:
    return head.startswith(_STENC_MAGIC)


def encrypt_file_with_progress(
    file_path: str,
    password: str,
    progress_cb,
    *,
    cancel_check=None,
) -> None:
    """
    EN: Stream-encrypt an archive file using STENC1 chunked AES-256-GCM and Argon2id key derivation.
    JA: STENC1 チャンク形式の AES-256-GCM および Argon2id 鍵導出を用いてアーカイブをストリーミング暗号化する。
    """
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    salt = os.urandom(16)
    header_bytes = _new_stenc_header(salt)
    key = _derive_stenc_key(
        password,
        salt,
        _STENC_DEFAULT_TIME_COST,
        _STENC_DEFAULT_MEMORY_COST,
        _STENC_DEFAULT_PARALLELISM,
    )
    aesgcm = AESGCM(key)

    total = max(1, os.path.getsize(file_path))
    _emit_encrypt_progress(progress_cb, 0, total)
    tmp_path = _atomic_sibling_temp(file_path, "stenc.tmp")
    processed = 0

    try:
        with open(file_path, "rb") as fin, open(tmp_path, "wb") as fout:
            fout.write(header_bytes)
            chunk_index = 0
            current = fin.read(_STENC_DEFAULT_CHUNK_SIZE)
            while True:
                if cancel_check and cancel_check():
                    raise BackupCancelled()
                nxt = fin.read(_STENC_DEFAULT_CHUNK_SIZE) if current else b""
                is_final = 1 if not nxt else 0
                nonce = os.urandom(12)
                aad = header_bytes + struct.pack(">QB", chunk_index, is_final)
                ct = aesgcm.encrypt(nonce, current, aad)
                fout.write(_STENC_CHUNK_HDR_STRUCT.pack(nonce, len(ct)))
                fout.write(ct)
                processed += len(current)
                _emit_encrypt_progress(progress_cb, min(total, processed), total)
                if is_final == 1:
                    break
                chunk_index += 1
                current = nxt
            fout.flush()
            os.fsync(fout.fileno())
        os.replace(tmp_path, file_path)
        _emit_encrypt_progress(progress_cb, total, total)
    except BaseException:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise
