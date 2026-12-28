# SectorTail への貢献ガイドライン (`CONTRIBUTING.ja.md`)

> **Language / 言語**: [English (CONTRIBUTING.md)](CONTRIBUTING.md) | **日本語**

SectorTail プロジェクトにご関心をお寄せいただきありがとうございます。本ソフトウェアは [GNU General Public License v3.0 以降](LICENSE)（`GPL-3.0-or-later`）の下で公開されているオープンソースソフトウェアです。

---

## 1. Issue を通じた貢献を歓迎します

GitHub Issues を通じたコミュニティからの参加を随時歓迎しています:
- **バグ報告**: 再現手順、実行環境（`Ubuntu`, `Windows`, `Docker`, `Termux`）、SectorTail バージョン、Minecraft サーバー種別、機密情報をマスク済みのログを添えてご報告ください。
- **機能提案・UX 改善案**: 運用ワークフロー、対応サーバー拡張、UI/UX の改善アイデアをご提案ください。
- **脆弱性の報告**: **セキュリティ上の問題は公開 Issue に投稿しないでください。** 必ず [SECURITY.ja.md](SECURITY.ja.md) の非公開報告手順に従ってください。

### メンテナ・対応言語について
作者（**SectorSky**）は日本人であり、普段は日本語で対応しています。また、GitHub の運用についてはまだ初心者です。**不具合報告や機能提案は言語を問わず大歓迎です！** 日本語以外の Issue も翻訳ツールを使って内容を確認し、できる限り投稿いただいた言語または英語で精一杯返信します。翻訳の都合上、日本語以外の返信表現が少し不自然になる場合があるほか、GitHub 上のラベル管理や進行に不慣れな点があるかもしれませんが、あらかじめご了承ください。

### 貢献者・支援者のお名前掲載について
コミュニティからの貢献やご支援への感謝を込めて、投稿いただいた Issue（不具合報告・機能提案・UX 改善案）が採用された方、および [GitHub Sponsors](https://github.com/sponsors/sectorsky) 等を通じてご寄付・ご支援をいただいた方のお名前を、アプリ内の **貢献者・支援者ページ**（`/contributors`、外出しファイル: [`data/contributors.json`](data/contributors.json)）や関連ドキュメントに明記します。掲載は GitHub ユーザー名またはご希望の表示名で行い、匿名希望・非掲載希望（事後の削除依頼を含む）にはいつでも対応いたします。

---

## 2. Pull Request およびクリーンルーム実装方針

SectorTail では、**外部からのコード Pull Request (PR) は原則として直接マージせずクローズする運用** を採っています。

### 直接マージを行わない理由
煩雑な CLA 手続きなしにライセンスの透明性と知財管理を一貫させ、Ubuntu・Windows・Docker・Termux 全体での統一設計を維持するため、**リポジトリ内ソースコードの著作権はメンテナ (SectorSky) に一元化しています。**

### PR が送信された場合の取り扱い
1. **直接マージは行いません**: 送信されたコード PR は内容を確認・謝意をお伝えした上でマージせずクローズいたします。
2. **コードの流用・複製は行いません**: 外部 PR 内のコードをそのままコピーまたは cherry-pick することはありません。
3. **独立した独自実装（Clean Room）**: Issue や議論を通じて寄せられたバグ解析や設計提案を参考に、メンテナがゼロから独立して実装を行います。
4. **謝辞の記載**: 採用された Issue の投稿者やご寄付・ご支援をいただいた方には、関連コミットメッセージ・[CHANGELOG.ja.md](CHANGELOG.ja.md)・アプリ内の **貢献者・支援者ページ**（`/contributors`）等で謝意を表しお名前を明記します（匿名・非掲載をご希望の場合を除きます）。

---

## 3. コード・デザイン・i18n・文書化基準

リポジトリ内のすべての変更は以下の自動検査に準拠する必要があります:
- **日英コメント・SPDX ヘッダー**: 設計意図を説明する英語（`EN:`）・日本語（`JA:`）コメントと GPL-3.0-or-later ヘッダーの付与 — 詳細は [開発ガイド](docs/ja/development.md)（`scripts/check_comments.py --strict`, `scripts/check_spdx.py`）。
- **UI デザインガイドライン**: すべての UI 変更は [DESIGN.ja.md](DESIGN.ja.md) および [docs/design-tokens.json](docs/design-tokens.json) に準拠します（`scripts/check_design.py`）。
- **i18n 対称性**: 表示文言は `data/lang/en_US.json` と `data/lang/ja_JP.json` の双方に同一キーで追加します（`scripts/check_i18n.py`）。
- **`.env` の設定**: すべての設定を「アプリ上で変更可能」か「`.env` のみ」に分類します — 手順は [`.env` の設定を追加・変更する手順](docs/ja/development.md#adding-an-env-setting)（`scripts/check_config.py`）。
- **バイリンガル文書同期**: 対訳ドキュメント変更時は日英両ファイルを構造対称のまま同時更新します（`scripts/check_docs_sync.py --strict --require-full-tree`）。
- **ライセンス・リリース・規範**: 提案・検証の前に [テストとライセンス](docs/ja/testing-and-licensing.md)、[リリース作業ガイド](docs/ja/release-guide.md)、および [行動規範](CODE_OF_CONDUCT.ja.md) をご確認ください。

```bash
ruff check backend scripts
.venv/bin/python -m pytest -W default backend/tests
python3 scripts/check_app_info_sync.py && python3 scripts/check_config.py && python3 scripts/check_comments.py --strict && python3 scripts/check_spdx.py && python3 scripts/check_i18n.py && python3 scripts/check_design.py && python3 scripts/check_docs_sync.py --strict --require-full-tree
(cd frontend && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js)
```

---

## 4. ライセンス表記

SectorTail は [GNU General Public License v3.0 以降](LICENSE)（`GPL-3.0-or-later`）の条件の下で頒布されるフリーソフトウェアです。Copyright (C) 2026 SectorSky.
