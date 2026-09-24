"""[今回追加: インポート刷新 Part 04] Phase 4 展開エンジンパッケージ。

要件 REQ-009 / REQ-010 / REQ-011 / REQ-012 / REQ-024 の処理部品を集約する。
- archives:         形式判定 (シグネチャ優先) と安全性付き展開 (全 6 形式)
- safety:           エントリ単位の危険判定 (スキップ方式) と Windows 名サニタイズ
- flatten:          単一ルートフォルダの平坦化
- minecraft_detect: Minecraft サーバー種別 / バージョンの推定
- os_fixups:        Windows サニタイズ適用 / Unix 権限補正

既存の services/path_safety.validate_archive_members (全体中断式) は他機能が
利用中のため変更しない (全体編 §C 変更禁止事項 6)。本パッケージはエントリ
単位で「スキップ + 警告記録」する新しい判定を safety.classify_member に持つ。

すべて標準ライブラリ + py7zr (Termux では services/sevenzip 経由の外部 7z
コマンド) で実装し、Windows / Ubuntu / Termux で同一コードパスとする。
"""
