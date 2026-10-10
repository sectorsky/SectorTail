"""[F-021] slowapi Limiter の共有インスタンス。

main.py と各ルーター (auth / files 等) で同一インスタンスを共有するための
共通モジュール。app.state.limiter にもこのインスタンスが設定される。
OS 依存処理なし (Windows / Ubuntu / Termux 共通)。
"""

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
