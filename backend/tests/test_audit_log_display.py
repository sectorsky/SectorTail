# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Audit rows carry a time zone and a name, and every recorded operation has a label in both languages.
JA: 監査ログの行にタイムゾーンと名前が付き、記録されるすべての操作に両言語の名前があることを検証する。
"""

import json
from datetime import datetime
from pathlib import Path

import pytest
from models import AuditLog
from routers.audit import _serialize_audit_row
from services.audit_service import AuditAction

ROOT = Path(__file__).resolve().parents[2]


def _row(**values) -> AuditLog:
    base = {"id": 1, "action": "user.create", "target": "x", "detail": "", "ip_address": "", "timestamp": datetime(2026, 12, 24, 9, 0)}
    return AuditLog(**{**base, **values})


def test_timestamp_read_from_sqlite_is_marked_as_utc():
    row = _serialize_audit_row(_row(), "admin")
    assert row["timestamp"].isoformat() == "2026-12-24T09:00:00+00:00"
    assert row["actor_name"] == "admin"


@pytest.mark.parametrize(
    ("detail", "expected"),
    [('{"actor": "hinata"}', "hinata"), ('{"actor": 3}', ""), ("[1]", ""), ("plain text", ""), ("", "")],
)
def test_actor_falls_back_to_the_recorded_details(detail, expected):
    assert _serialize_audit_row(_row(detail=detail), None)["actor_name"] == expected


@pytest.mark.parametrize("lang", ["ja_JP", "en_US"])
def test_every_audit_action_has_a_label(lang):
    labels = json.loads((ROOT / "data" / "lang" / f"{lang}.json").read_text(encoding="utf-8"))["audit"]["actions"]
    actions = {value for name, value in vars(AuditAction).items() if name.isupper() and isinstance(value, str)}
    assert actions
    assert sorted(action for action in actions if action.replace(".", "_") not in labels) == []
