"""[TSK-BUG-C] i18n パラメタエスケープユーティリティ。

バックエンドがフロントエンドへ返す ``i18n:<key>?param=<value>`` 形式の
メッセージに、例外メッセージやパス等の任意文字列を埋め込む際、
値中の ``?`` ``&`` ``=`` がフロント側の URLSearchParams ベースの
パラメタパーサ (I18nContext / TaskOverlay.translateI18nText /
NotificationCenter.translateNotifText) と衝突してキーが崩れる問題を防ぐ。

使い方::

    raise HTTPException(400, detail=f"i18n:api.servers.dir_not_found?path={_i18n_param(directory)}")

OS 依存処理なし (Windows / Ubuntu / Termux 共通)。
"""

from __future__ import annotations

from urllib.parse import quote


def _i18n_param(value) -> str:
    """i18n パラメタ値を URL エンコード (safe='') して返す。

    quote(..., safe='') により ``/`` ``?`` ``&`` ``=`` スペース等が
    すべて %XX 化され、フロント側パーサで安全に復元できる。
    None も例外なく文字列化して処理する。
    """
    return quote(str(value), safe="")
