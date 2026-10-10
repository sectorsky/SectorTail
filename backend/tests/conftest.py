"""[今回追加] バックエンドテスト共通設定。

backend/ ディレクトリを import パスへ追加し、
services / routers / models をパッケージとして import できるようにする。
"""

import os
import sys

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)
