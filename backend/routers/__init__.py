"""ルーターパッケージ。

[F-202] ここでの import 列挙は main.py の実登録 (notifications, alerts,
security, metrics_* 等) と不一致だったため廃止し、docstring のみとする。
各ルーターは main.py が `from routers import x` / `from routers.x import router`
で個別に解決・登録する (サブモジュール解決のため __init__ の列挙は不要)。
"""
