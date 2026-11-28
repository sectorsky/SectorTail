# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Storage adapters mapping storage configurations to local, remote, and cloud storage providers.
JA: ストレージ設定をローカル、リモート、およびクラウドストレージプロバイダーへマッピングするアダプター群。
"""

from services.storage import (
    ADAPTERS,
    SUPPORTED_TYPES,
    BaseStorageAdapter,
    BrowseResult,
    ConnectionTestResult,
    RemoteEntry,
    UploadResult,
    ValidationResult,
    resolve_adapter,
)

__all__ = [
    "ADAPTERS",
    "SUPPORTED_TYPES",
    "BaseStorageAdapter",
    "UploadResult",
    "ConnectionTestResult",
    "RemoteEntry",
    "BrowseResult",
    "ValidationResult",
    "resolve_adapter",
]
