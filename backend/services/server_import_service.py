"""[インポート刷新 Part 06] 後方互換の再エクスポートモジュール。

旧インポート基盤 (run_zip_import / run_folder_import / インメモリ
FolderUploadSession 群) は Part 06 で削除された (REQ-028: 旧 API は
410 IMPORT_LEGACY_REMOVED 廃止応答へ置換、新基盤は /api/v1/import/*)。

本ファイルが残る理由:
  - ZIP メンバー名正規化 ``_normalize_member_name`` は Part 04 で
    ``services.import_engine.archives`` へ移設済み。過去の参照互換のため
    再エクスポートのみを残す (新規コードは import_engine 側を直接参照すること)。
  - 旧ワーカー・旧セッション管理は削除済み。旧 API 経路自体が 410 化
    されているため、これらの実装を残すと到達不能なデッドコードになる。
"""

from __future__ import annotations

from services.import_engine.archives import _normalize_member_name

__all__ = ["_normalize_member_name"]
