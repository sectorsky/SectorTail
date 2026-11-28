# SectorTail v0.0.1 README 改善報告書

**Language / 言語**: [English](README_IMPROVEMENT_REPORT.md) | **日本語**

**v0.0.1 リリース計画・監査文書一覧**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [ドキュメント計画書](DOCUMENTATION_PLAN.ja.md) | [README 改善計画書](README_IMPROVEMENT_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡一覧](AUDIT_EVIDENCE.ja.md) | [文書最終監査](DOCUMENTATION_FINAL_AUDIT.ja.md) | [README 改善報告](README_IMPROVEMENT_REPORT.ja.md) | [最終文書索引](FINAL_DOCUMENTATION_INDEX.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md) | [最終クリーンアップ報告](FINAL_CLEANUP_REPORT.ja.md)

---

## 1. 改善目的と実施サマリー

GitHub へ初めて訪れた開発者・サーバー管理者が SectorTail の価値、動作要件、導入方法、注意点、および公式ドキュメントへの導線を迷わず把握できるよう、[`README.md`](../../../README.md)（英語版）と [`README.ja.md`](../../../README.ja.md)（日本語版）を完全対称な総合入口として拡充・正確化しました。

---

## 2. 改善前後比較表（推奨 15 要素との対応）

| 構成要素 | 監査前（Phase 7/8 時点） | 改善後 (`2026-11-28`) |
|---|---|---|
| **ロゴ・タイトル** | `frontend/public/images/logo.svg` ＋ `# SectorTail` | 正規自社ベクターロゴと中央配置見出しを維持 |
| **短い説明・バッジ** | 静的バッジ 7 種（Windows / Termux の視認性不足） | 対応 OS バッジ（`Ubuntu | Windows | Docker | Termux`）を追加し、Version / License / Python / Node.js / Next.js / FastAPI と整理 |
| **言語切替リンク** | HTML `<p>` (L12) と blockquote (L25) で**二重記載** | 先頭 25 行以内の Markdown リンク **1 箇所**へ統合し、GitHub 安全なセクションジャンプバーを追加 |
| **プロジェクト概要** | 導入文のみで独立見出しなし | 独立セクション `## プロジェクト概要` / `## Overview` を新設 |
| **主な機能・既知の制約** | アーカイブ圧縮形式やスケジューラ Dry-run の混同リスク表現あり | 圧縮 (`zip`/`tar.gz`) vs 展開 (`zip`/`tar.gz`/`tgz`/`7z`/`rar`)、スケジューラ vs アラート Dry-run、全 16 種別と既知の制約リンクを正確に整理 |
| **実際のアプリ画面** | `docs/assets/screenshots/` の実写 5 枚 | 実写スクリーンショット 5 枚を維持し、合成デモ環境撮影および更新 ZIP 除外方針を明記 |
| **システム構成図** | Mermaid 図が既定 WS を `11443` 直結と誤図示 | `frontend/src/lib/api.ts` 実コードに基づき **既定の同一オリジンポート `3000` `/api/*` プロキシ** 経路へ修正（任意直結は点線表示） |
| **対応環境・動作要件** | OS 比較表あり（Docker 更新表記 `image pull`、動作要件表なし） | 独立 `### 動作要件` 表（Python, Node.js, Java/OpenJDK, Termux `21/23/24/25`, `p7zip`, SQLite WAL, ポート）を追加し Docker 更新を `--build` へ修正 |
| **インストール・初期構築** | Docker 手順 `cp .env.example .env` で仮 `SECRET_KEY` が自動生成を上書きする罠あり | `python3 scripts/init_env.py` ＋ `docker compose up -d --build` 手順へ改め、仮値上書き注意 (`> [!TIP]`) を明記 |
| **基本的な使い方** | **未記載**（運用フロー案内なし） | 初回 `/security` → サーバー作成／インポート → コンソール／ファイル／Mod → バックアップ・自動化 → 安全更新・ロールバックの 5 ステップ `## 基本的な使い方` を新設 |
| **ドキュメント案内** | 6 対象者別表あり（全文書台帳へのリンクなし） | 6 対象者別導線に加え、[`FINAL_DOCUMENTATION_INDEX.ja.md`](FINAL_DOCUMENTATION_INDEX.ja.md) および [`docs/ja/index.md`](../../ja/index.md) へ直接リンク |
| **開発・貢献方針** | 下部の法務節に混在・テストコマンド未掲載 | 独立セクション `## 開発・コントリビューション` として検証コマンド例と `CONTRIBUTING` / `CODE_OF_CONDUCT` 導線を整備 |
| **セキュリティ報告** | 箇条書き 1 行のみ | 独立セクション `## セキュリティ報告` とし、公開 Issue 禁止および `SECURITY.ja.md` / `security-model.md` 導線を強調 |
| **ライセンス・著作権** | ディレクトリ `data/license/` リンクのみ | 実 JSON ファイル [`node-licenses.json`](../../../data/license/node-licenses.json) と [`python-licenses.json`](../../../data/license/python-licenses.json)、`LICENSE`、`NOTICE`、`© 2026 SectorSky`、Mojang 非公式免責を明記 |
| **FAQ・サポート情報** | FAQ 4 項目（`SECRET_KEY` 変更影響から RCON/SMTP 等が欠落） | `SECRET_KEY` ローテーション影響範囲を完全化し、`https://github.com/sectorsky/SectorTail/issues` 導線を追加 |

---

## 3. ビジュアルアセット・権利・GitHub 互換性検証

- **ロゴ (`frontend/public/images/logo.svg`)**: `GPL-3.0-or-later` 下で配布される SectorTail 一次創作ベクターロゴであることを確認済み（Mojang 著作物は非同梱）。
- **スクリーンショット (`docs/assets/screenshots/*.png`)**: 実画面 5 枚（`dashboard-light.png`, `dashboard-dark.png`, `console-dark.png`, `scheduler-light.png`, `analytics-dark.png`）の実在、Phase 8 隔離デモ環境撮影、および `update_archive.py` の `RELEASE_EXCLUDED_REL_PREFIXES` による更新 ZIP 除外を確認済み。
- **GitHub 表示互換性**: GFM 標準構文・GitHub Alerts（`[!NOTE]`, `[!TIP]`, `[!CAUTION]`, `[!IMPORTANT]`）・Mermaid `flowchart LR`（二重引用符ラベル、HTML タグ未使用）・`shields.io` バッジ・安全な `<p align="center">` / `<a href="#...">` のみを使用し、独自 JS/CSS や架空 URL を一切含めません。
- **日英対称性・機械チェック**: `check_docs_sync.py --strict --require-full-tree`（`36` ペア `0` 不整合）・`check_app_info_sync.py`（Exit 0）・全正式 `.md`（`73` 件）のリンク／アンカー検査（リンク切れ `0` 件・アンカー切れ `0` 件）で合格を確認済みです。

---

## 4. 残課題および未確認事項

- `[Unverified: github.com 実ページ上での改訂後 README.md / README.ja.md の視覚レンダリング（SVG ロゴ・スクリーンショット・Mermaid 図・ページ内ジャンプ・バッジ）確認, reason: 監査ルールにより git commit/push および GitHub 公開操作を実施しないため, how to verify: 変更反映・push 後にシークレットブラウザから GitHub リポジトリ画面を閲覧確認]`
