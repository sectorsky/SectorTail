# backend/routers/__init__.py
from routers import (
    auth, servers, console, files, backup, players, java, discord_bot,
    scheduler, metrics, users, audit, transfer,
    discord_credentials,
    # [今回追加] ロール管理ルーター
    roles,
    # [今回追加] グループ管理 / 委任管理ルーター
    groups, delegation,
)
