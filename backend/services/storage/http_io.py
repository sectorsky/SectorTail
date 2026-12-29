# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Blocking HTTP helpers for storage transfers: error translation, retries, streamed and ranged downloads.
JA: ストレージ転送用の同期 HTTP ヘルパー。エラーの読み替え、再試行、ストリーム取得と範囲指定の取得を行う。
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import httpx

from services.storage.streams import BLOCK_BYTES, IDLE_TIMEOUT_SECONDS, ByteSink, RangeReader

RETRY_DELAYS_SECONDS = (1.0, 3.0, 8.0)


class RemoteAuthError(PermissionError):
    """
    EN: The destination rejected the stored credentials.
    JA: 保存先が、保存済みの認証情報を受け付けなかった。
    """


class RangeUnsupportedError(OSError):
    """
    EN: The server ignored a range request, so only whole downloads work.
    JA: サーバーが範囲指定に対応しておらず、全体の取得しかできない。
    """


def transfer_client(**kwargs: Any) -> httpx.Client:
    """
    EN: Create a client whose limits apply to inactivity, not to the length of the whole transfer.
    JA: 転送全体の長さではなく、無通信の時間だけを制限するクライアントを作成する。
    """
    kwargs.setdefault("timeout", httpx.Timeout(IDLE_TIMEOUT_SECONDS, connect=30.0))
    return httpx.Client(**kwargs)


def raise_for_remote(response: httpx.Response, what: str) -> None:
    """
    EN: Translate an HTTP error into the exception that names its cause, without repeating headers or tokens.
    JA: HTTP エラーを原因が分かる例外に読み替える。ヘッダーやトークンは含めない。
    """
    status = response.status_code
    if status in (401, 403):
        raise RemoteAuthError(f"{what}: HTTP {status}")
    if status in (404, 410):
        raise FileNotFoundError(f"{what}: HTTP {status}")
    if status >= 400:
        raise OSError(f"{what}: HTTP {status}")


def is_retryable(response: httpx.Response) -> bool:
    return response.status_code == 429 or response.status_code >= 500


def with_retries(send: Callable[[], httpx.Response]) -> httpx.Response:
    """
    EN: Repeat an idempotent request after a dropped connection or a temporary server error.
    JA: 接続の切断や一時的なサーバーエラーの後に、繰り返しても安全なリクエストをやり直す。
    """
    for delay in RETRY_DELAYS_SECONDS:
        try:
            response = send()
        except httpx.TransportError:
            time.sleep(delay)
            continue
        if not is_retryable(response):
            return response
        time.sleep(delay)
    return send()


def stream_to_sink(
    client: httpx.Client, method: str, url: str, sink: ByteSink, *, what: str, headers: dict[str, str] | None = None
) -> None:
    with client.stream(method, url, headers=headers) as response:
        raise_for_remote(response, what)
        for chunk in response.iter_bytes(BLOCK_BYTES):
            if chunk:
                sink(chunk)


class HttpRangeReader(RangeReader):
    """
    EN: Range reader for destinations that serve files over HTTP. It owns and closes the client.
    JA: HTTP でファイルを返す保存先の範囲読み取り。クライアントを所有し、閉じる責任を持つ。
    """

    def __init__(
        self,
        client: httpx.Client,
        url: str,
        size: int,
        *,
        what: str,
        method: str = "GET",
        headers: dict[str, str] | None = None,
    ):
        super().__init__(size)
        self._client = client
        self._url = url
        self._what = what
        self._method = method
        self._headers = dict(headers or {})

    def _fetch(self, offset: int, length: int) -> bytes:
        headers = {**self._headers, "Range": f"bytes={offset}-{offset + length - 1}"}
        response = with_retries(lambda: self._send(headers))
        raise_for_remote(response, self._what)
        if response.status_code != 206:
            raise RangeUnsupportedError(f"{self._what}: ranged requests are not supported")
        return response.content

    def _send(self, headers: dict[str, str]) -> httpx.Response:
        with self._client.stream(self._method, self._url, headers=headers) as response:
            # EN: A server that ignores the range would send the whole file, so its body is left unread.
            # JA: 範囲指定を無視するサーバーはファイル全体を返すため、本文は読まない。
            if response.status_code != 200:
                response.read()
            return response

    def close(self) -> None:
        if not self.closed:
            self._client.close()
        super().close()


__all__ = [
    "HttpRangeReader",
    "RangeUnsupportedError",
    "RemoteAuthError",
    "is_retryable",
    "raise_for_remote",
    "stream_to_sink",
    "transfer_client",
    "with_retries",
]
