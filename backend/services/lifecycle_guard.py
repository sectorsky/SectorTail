# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Reservations that keep two operations from starting or stopping the same server at once, whoever asked for them:
    a person, an automation, a chat command, or a server group.
JA: 同じサーバーの起動・停止が重ならないようにする予約。人の操作、オートメーション、チャットのコマンド、
    サーバーグループのどれから始まった操作にも共通で使う。

EN: A slot covers one operation on one server. A group hold covers every server of a running group operation, so that
    nobody changes a server the group has yet to reach. Both are known to the context that took them, which is why code
    called from inside an operation passes through without waiting for itself.
JA: 「枠」は 1 台に対する 1 つの操作を表す。「グループの確保」は、実行中のグループ操作の全サーバーを表し、これから処理する
    サーバーに、ほかの操作が割り込むことを防ぐ。どちらも取得したコンテキストに記録するため、操作の内側から呼ばれた処理が
    自分自身を待つことはない。
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator, Iterable, Iterator
from contextlib import asynccontextmanager, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field

# EN: How long unattended operations and group operations wait for a server that is busy.
# JA: 無人の操作とグループの操作が、使用中のサーバーを待つ時間の上限。
WAIT_SECONDS = 600.0
_POLL_SECONDS = 0.5

STARTING = "starting"
STOPPING = "stopping"
RESTARTING = "restarting"
GROUP = "group"

# EN: Result code of an operation that gave way to another one.
# JA: ほかの操作を優先して見送ったときの結果コード。
RESULT_BUSY = "lifecycle_busy"


class LifecycleBusyError(Exception):
    """
    EN: Another operation has the server. `operation` names it.
    JA: 別の操作がサーバーを使用中であることを表す。`operation` に操作の種類を持つ。
    """

    def __init__(self, operation: str) -> None:
        super().__init__(operation)
        self.operation = operation


@dataclass(eq=False)
class LifecycleSlot:
    server_id: str
    operation: str
    # EN: Set by a forced stop. The operation notices it at its next step and gives up.
    # JA: 強制停止によって設定される。操作は次の段階でこれに気づき、中止する。
    cancelled: bool = False


@dataclass(eq=False)
class GroupHold:
    server_ids: frozenset[str]
    # EN: Servers that were forcibly stopped while the group operation was running.
    # JA: グループの操作中に強制停止されたサーバー。
    killed: set[str] = field(default_factory=set)
    # EN: Set when the group operation is to end. Waits inside it notice this and give up.
    # JA: グループの操作を中止するときに設定する。操作の中の待機はこれに気づき、待つのをやめる。
    cancelled: bool = False


_slots: dict[str, LifecycleSlot] = {}
_holds: dict[str, GroupHold] = {}
_own_slots: ContextVar[tuple[LifecycleSlot, ...]] = ContextVar("lifecycle_slots", default=())
_own_hold: ContextVar[GroupHold | None] = ContextVar("lifecycle_group_hold", default=None)
_ignore_others: ContextVar[bool] = ContextVar("lifecycle_ignore_others", default=False)


def group_hold(server_id: str) -> GroupHold | None:
    """
    EN: The group operation that currently covers this server.
    JA: このサーバーを対象としている実行中のグループ操作を返す。
    """
    return _holds.get(server_id)


def claim(server_id: str, operation: str) -> LifecycleSlot:
    """
    EN: Take the server without waiting, or raise LifecycleBusyError. The caller releases the slot.
    JA: 待たずにサーバーを確保する。使用中の場合は LifecycleBusyError を送出する。解放は呼び出し元が行う。
    """
    hold = _holds.get(server_id)
    if hold is not None and hold is not _own_hold.get():
        raise LifecycleBusyError(GROUP)
    active = _slots.get(server_id)
    if active is not None:
        raise LifecycleBusyError(active.operation)
    slot = LifecycleSlot(server_id, operation)
    _slots[server_id] = slot
    return slot


def release(slot: LifecycleSlot) -> None:
    if _slots.get(slot.server_id) is slot:
        del _slots[slot.server_id]


@contextmanager
def holding(slot: LifecycleSlot) -> Iterator[LifecycleSlot]:
    """
    EN: Work inside a slot that is already taken, and release it at the end.
    JA: 確保済みの枠の中で処理し、最後に解放する。
    """
    token = _own_slots.set((*_own_slots.get(), slot))
    try:
        yield slot
    finally:
        _own_slots.reset(token)
        release(slot)


@asynccontextmanager
async def reserve(server_id: str, operation: str, *, wait_seconds: float = 0.0) -> AsyncIterator[LifecycleSlot]:
    """
    EN: Take the server for the block, waiting up to `wait_seconds`. Inside an operation that already has the server, this
        passes straight through.
    JA: ブロックの間サーバーを確保する。使用中の場合は `wait_seconds` まで待つ。すでに確保している操作の内側では、
        そのまま通過する。
    """
    for slot in _own_slots.get():
        if slot.server_id == server_id and _slots.get(server_id) is slot:
            yield slot
            return
    if _ignore_others.get():
        yield LifecycleSlot(server_id, operation)
        return
    deadline = time.monotonic() + wait_seconds
    while True:
        try:
            slot = claim(server_id, operation)
            break
        except LifecycleBusyError:
            if time.monotonic() >= deadline:
                raise
        await asyncio.sleep(_POLL_SECONDS)
    with holding(slot):
        yield slot


def is_taken_by_others(server_id: str) -> bool:
    """
    EN: Return whether an operation other than the caller's own has the server.
    JA: 呼び出し元自身の操作を除き、ほかの操作がサーバーを使用中かどうかを返す。
    """
    hold, slot = _holds.get(server_id), _slots.get(server_id)
    return (hold is not None and hold is not _own_hold.get()) or (slot is not None and slot not in _own_slots.get())


def was_killed(server_id: str) -> bool:
    """
    EN: Whether the server was stopped by force during the caller's own operation on it.
    JA: 呼び出し元自身の操作中に、サーバーが強制停止されたかを返す。
    """
    return any(slot.server_id == server_id and slot.cancelled for slot in _own_slots.get())


def gave_up(server_id: str) -> bool:
    """
    EN: Whether the caller's own operation is to end instead of waiting any longer.
    JA: 呼び出し元自身の操作が、これ以上待たずに終わるべきかを返す。
    """
    hold = _own_hold.get()
    return was_killed(server_id) or (hold is not None and hold.cancelled)


async def wait_until_free(server_id: str, *, wait_seconds: float = WAIT_SECONDS) -> bool:
    """
    EN: Wait for running operations on the server without taking it. False when that takes longer than `wait_seconds`.
    JA: サーバーを確保せずに、実行中の操作が終わるのを待つ。`wait_seconds` を超えた場合は False を返す。
    """
    deadline = time.monotonic() + wait_seconds
    while is_taken_by_others(server_id):
        if time.monotonic() >= deadline:
            return False
        await asyncio.sleep(_POLL_SECONDS)
    return True


@contextmanager
def hold_group(server_ids: Iterable[str]) -> Iterator[GroupHold]:
    """
    EN: Cover all servers of a group operation. A slot someone else already has stays valid until it is released.
    JA: グループ操作の対象サーバーをすべて確保する。ほかの操作がすでに持つ枠は、解放されるまで有効のまま残る。
    """
    hold = GroupHold(frozenset(server_ids))
    if any(server_id in _holds for server_id in hold.server_ids):
        raise LifecycleBusyError(GROUP)
    _holds.update(dict.fromkeys(hold.server_ids, hold))
    token = _own_hold.set(hold)
    try:
        yield hold
    finally:
        _own_hold.reset(token)
        for server_id in hold.server_ids:
            if _holds.get(server_id) is hold:
                del _holds[server_id]


def cancel(server_id: str) -> None:
    """
    EN: Tell the operations that have this server to give up, because it is being stopped by force.
    JA: 強制停止のため、このサーバーを使用中の操作へ中止を伝える。
    """
    slot = _slots.get(server_id)
    if slot is not None:
        slot.cancelled = True
    hold = _holds.get(server_id)
    if hold is not None:
        hold.killed.add(server_id)


@contextmanager
def ignoring_others() -> Iterator[None]:
    """
    EN: Stop servers even while other operations have them. Only for replacing SectorTail itself.
    JA: ほかの操作が使用中でもサーバーを停止できるようにする。SectorTail 本体を入れ替えるときだけ使う。
    """
    token = _ignore_others.set(True)
    try:
        yield
    finally:
        _ignore_others.reset(token)
