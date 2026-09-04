"""
[第3回追加: 改修1] プレイヤー名スナップショットの保持と集計補助。

設計方針 (第6回方針と矛盾しない最小限設計):
  - プレイヤー名は「在席状況の算出」のみに使い、永続化しない (メモリ内のみ)。
  - ユニークユーザー数・初回/再訪は「識別子を保存しない」方針のため本フェーズでは
    永続化しない。保存する場合の同意・保持・匿名化方針は改修レポート §2 改修1 を参照。
  - ここでは「直近 N サンプルで在席したプレイヤー名の集合」のみを
    サーバー単位でオンメモリ保持し、ユニーク数の概算に利用する。
"""
from __future__ import annotations

import threading
from collections import OrderedDict
from typing import Dict, List, Set

_LOCK = threading.Lock()
# server_id -> OrderedDict[name -> None] (LRU)。プレイヤー名を永続化しないため
# 直近スナップショットのみ保持し、上限を設けてメモリを抑制する。
_SEEN: Dict[str, "OrderedDict[str, None]"] = {}
_MAX_PER_SERVER = 500


def record_names(server_id: str, names: List[str]) -> None:
    """在席プレイヤー名を記録する (メモリ内のみ・永続化しない)。"""
    if not names:
        return
    with _LOCK:
        od = _SEEN.setdefault(server_id, OrderedDict())
        for n in names:
            if not n:
                continue
            od.pop(n, None)
            od[n] = None
        while len(od) > _MAX_PER_SERVER:
            od.popitem(last=False)


def unique_count(server_id: str) -> int:
    """直近スナップショットで在席が確認できたユニークプレイヤー数の概算。"""
    with _LOCK:
        return len(_SEEN.get(server_id, {}))


def reset(server_id: str) -> None:
    with _LOCK:
        _SEEN.pop(server_id, None)
