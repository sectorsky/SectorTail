# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Applies the settings changed in the app on top of the values from .env.
JA: アプリで変更した設定を、.env から読み込んだ値の上に適用する。

EN: Only changed settings have a row in app_settings. Their values replace the attributes of the shared settings
    object, so code that runs in threads or without a database session sees them too. The replaced value is
    remembered, because removing the change must bring it back without a restart.
JA: app_settings には、変更した設定の行だけを置く。共通の設定オブジェクトの属性を保存値で置き換えるため、スレッドや
    DB セッションのない処理からも同じ値が見える。変更を取り消したときに再起動なしで戻せるよう、置き換える前の値を
    控えておく。
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from core.config import settings
from core.crypto import DecryptionError, decrypt_strict, encrypt_str
from core.logging import apply_runtime_log_settings, get_logger
from core.setting_registry import APP_SETTINGS, SPEC_BY_NAME, AppSettingSpec
from models import AppSetting
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services.app_settings_helper import invalidate_app_settings_cache

logger = get_logger("app.runtime_settings")

_LOG_SETTINGS = frozenset({"LOG_LEVEL", "LOG_RETENTION_DAYS", "LOG_MAX_BYTES"})

_initial: dict[str, Any] = {}
_highest: dict[str, int] = {}


class InvalidSetting(ValueError):
    """
    EN: A submitted value that the setting does not accept.
    JA: 設定が受け付けない値が送信されたことを表す。
    """

    def __init__(self, spec: AppSettingSpec, message: str) -> None:
        super().__init__(message)
        self.spec = spec


@dataclass(frozen=True)
class SettingChange:
    """
    EN: One staged change. A value of None removes the change and returns to the initial value.
    JA: 適用前の変更 1 件。値が None の場合は変更を取り消し、初期値に戻す。
    """

    spec: AppSettingSpec
    before: Any
    value: int | bool | str | None

    @property
    def after(self) -> Any:
        return initial_value(self.spec) if self.value is None else self.value

    def describe(self) -> dict[str, Any]:
        """
        EN: Entry for the audit log. The content of a secret is never included.
        JA: 監査ログ用の記録。秘密の値の内容は含めない。
        """
        entry: dict[str, Any] = {"name": self.spec.name, "reset": self.value is None}
        if self.spec.kind != "secret":
            entry |= {"from": self.before, "to": self.after}
        return entry


def initial_value(spec: AppSettingSpec) -> Any:
    """
    EN: Value from .env or the built-in default, regardless of changes made in the app.
    JA: アプリでの変更に関係なく、.env またはコードの既定値から得られる値を返す。
    """
    return _initial.get(spec.name, getattr(settings, spec.name))


def is_changed(spec: AppSettingSpec) -> bool:
    """
    EN: Whether a value saved in the app is in effect.
    JA: アプリで保存した値が使われているかを返す。
    """
    return spec.name in _initial


def highest_value(name: str) -> int:
    """
    EN: Largest value in effect since the start. Transfers keep the limit they began with, so a lowered limit must
        not reject them halfway.
    JA: 起動後に使われた最大の値を返す。転送は開始時の上限で続くため、途中で下げた上限によって拒否しないようにする。
    """
    return max(_highest.get(name, 0), int(getattr(settings, name)))


def _put(spec: AppSettingSpec, value: Any) -> None:
    current = getattr(settings, spec.name)
    if spec.kind == "int":
        _highest[spec.name] = max(_highest.get(spec.name, 0), int(current))
    setattr(settings, spec.name, value)


def _apply_one(spec: AppSettingSpec, value: int | bool | str | None) -> None:
    if value is not None:
        _initial.setdefault(spec.name, getattr(settings, spec.name))
        _put(spec, value)
    elif spec.name in _initial:
        _put(spec, _initial.pop(spec.name))


def _refresh(names: Iterable[str]) -> None:
    invalidate_app_settings_cache()
    if not _LOG_SETTINGS.isdisjoint(names):
        apply_runtime_log_settings(settings.LOG_LEVEL, settings.LOG_RETENTION_DAYS, settings.LOG_MAX_BYTES)


def _parse_stored(spec: AppSettingSpec, raw: str) -> int | bool | str:
    return spec.parse(decrypt_strict(raw) if spec.kind == "secret" else raw)


async def load(db: AsyncSession) -> None:
    """
    EN: Apply every saved change at startup. An unusable row is skipped, so it can never keep the app from starting.
    JA: 保存済みの変更を起動時にすべて適用する。使えない行は読み飛ばし、起動の妨げにならないようにする。
    """
    keys = [spec.key for spec in APP_SETTINGS]
    rows = (await db.execute(select(AppSetting.key, AppSetting.value).where(AppSetting.key.in_(keys)))).all()
    stored = {key: value for key, value in rows}
    applied: list[str] = []
    for spec in APP_SETTINGS:
        raw = stored.get(spec.key)
        if raw is None:
            continue
        try:
            _apply_one(spec, _parse_stored(spec, raw))
        except (ValueError, DecryptionError):
            logger.warning("Saved value of %s cannot be used. The value from .env applies instead.", spec.name)
            continue
        applied.append(spec.name)
    if applied:
        _refresh(applied)
        logger.info("Applied %d setting(s) changed in the app: %s", len(applied), ", ".join(applied))


async def stage(db: AsyncSession, values: Mapping[str, Any], reset: Iterable[str] = ()) -> list[SettingChange]:
    """
    EN: Check every value first and then write the rows without committing. The caller commits together with its
        audit record and passes the result to apply().
    JA: すべての値を検証してから、コミットせずに行を書き込む。呼び出し側は監査記録と一緒にコミットし、結果を
        apply() に渡す。
    """
    changes: list[SettingChange] = []
    for name, raw in values.items():
        spec = SPEC_BY_NAME[name]
        try:
            value = spec.parse(raw)
        except ValueError as exc:
            raise InvalidSetting(spec, str(exc)) from None
        changes.append(SettingChange(spec, getattr(settings, name), value))
    changes += [
        SettingChange(SPEC_BY_NAME[name], getattr(settings, name), None)
        for name in dict.fromkeys(reset)
        if name not in values
    ]

    keys = [change.spec.key for change in changes]
    found = (await db.execute(select(AppSetting).where(AppSetting.key.in_(keys)))).scalars().all()
    rows = {row.key: row for row in found}
    for change in changes:
        row = rows.get(change.spec.key)
        if change.value is None:
            if row is not None:
                await db.delete(row)
            continue
        text = change.spec.serialize(change.value)
        if change.spec.kind == "secret":
            text = encrypt_str(text)
        if row is None:
            db.add(AppSetting(key=change.spec.key, value=text))
        else:
            row.value = text
    return changes


def apply(changes: Iterable[SettingChange]) -> set[str]:
    """
    EN: Put committed changes into effect and return the names whose effective value differs from before.
    JA: コミット済みの変更を反映し、実際の値が変わった設定の名前を返す。
    """
    changes = list(changes)
    for change in changes:
        _apply_one(change.spec, change.value)
    _refresh(change.spec.name for change in changes)
    return {change.spec.name for change in changes if getattr(settings, change.spec.name) != change.before}


def restore_initial_values() -> None:
    """
    EN: Forget every change in memory. Tests use this so that a saved setting cannot leak into the next test.
    JA: メモリ上の変更をすべて取り消す。保存した設定が次のテストに影響しないよう、テストから使う。
    """
    for name in list(_initial):
        setattr(settings, name, _initial.pop(name))
    _highest.clear()
    invalidate_app_settings_cache()
