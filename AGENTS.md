# AGENTS.md — AI コーディングエージェントへのデザイン遵守指示

> このファイルは Claude Code / GitHub Copilot / Cursor / Codex 等の
> AI コーディングエージェントが **リポジトリを開いたとき最初に読む指示書** です。
> (Copilot は `.github/copilot-instructions.md`、Cursor は `.cursor/rules` からも本ファイルを参照させてください)

## 絶対ルール (デザイン)

1. **デザインの正は `DESIGN.md`**。UI に関わる変更を行う前に必ず `DESIGN.md` と
   `frontend/src/app/globals.css` を読み、そこに定義されたトークン・共通クラスだけを使うこと。
2. **HEX・色名の直書き禁止**。`bg-[#ff9ec4]`、`style={{ color: '#xxx' }}` などを新規に書かない。
   必要な色は `@theme` トークン (`bg-pastel-blue`, `dark:bg-dream-surface` 等) か
   共通クラス (`.card-puffy`, `.btn-puffy*`) で指定する。
   例外: Minecraft カラーコード・Discord ブランド色などの外部固定色のみ許可 (理由をコメント明記)。
3. **フラットデザイン禁止**。影・角丸 (rounded-xl 以上)・微グラデーションのない要素を新規追加しない。
4. **`dark:` バリアント必須**。新規要素はライト / ダーク両方のスタイルを同時に書く。
5. **Disabled は `opacity` 減色**。無機質なグレーアウト (`bg-gray-300` 等) を使わない。
6. **UI テキストのハードコード禁止**。`data/lang/ja_JP.json` / `en_US.json` に同一キーを追加し、
   `t('key')` で参照する (両言語ファイルの同時更新を忘れない)。
7. **ローディングは `LoadingSpinner` / `loading-dot` を使う**。自作スピナー、
   `animate-bounce` + inline `animationDelay` の組み合わせは禁止。
8. **モーダルは既存パターンをコピー**: オーバーレイ `bg-black/40 backdrop-blur-sm`、
   パネル `.card-puffy` + framer-motion `scale 0.9→1 / y 20→0 / spring(damping 25-28, stiffness 300-320)`。
9. **新しいボタン色が必要なら `globals.css` に `.btn-puffy-*` バリアントを追加** してから使う。
   コンポーネント内での使い捨てグラデーション定義は禁止。
10. **`globals.css` / トークンを変更した場合は、同じ変更セットで `DESIGN.md`
    (と `docs/design-tokens.json`) も更新する。** 片方だけの更新はデザイン破壊とみなす。

## 作業プロセス (AI への出力指示)

- Step 1: 変更方針と対象ファイルを `[New] / [Modify] / [Delete]` で提示する。
- Step 2: 承認後、**変更後ファイルの全量** を出力する。`// ...既存のコード...` 等の省略は絶対禁止。
- 1 ファイル 300 行を超える場合は UI コンポーネントとカスタムフックへ分割する。

## 技術的制約 (旧憲法の継承)

- Next.js 16 App Router: キャッシュは原則 `no-store`。PWA は `@serwist/next` 準拠
  (`navigator.serviceWorker.register` の手動呼び出し禁止)。
- ポート等は `.env` から読む。ハードコード禁止。
- バックエンド: Pydantic v2 / JWT は `joserfc` / ハッシュは `argon2-cffi`。
  (`python-jose`, `passlib` は使用禁止)
- `useEffect` の依存配列・エラーハンドリングを厳密にレビューし、無限リトライを防止する。

## Logging Guidelines

詳細なディレクトリ構成・環境変数・自動圧縮アーカイブ・API リファレンスは `docs/logging.md` を参照すること。

### 基本ルールとロガー名前空間の使い分け (Do)
- **Web API・主要ライフサイクル (Backend 通常処理)**: `get_logger(__name__)` または `get_logger("app.<module>")` を使用する（`logs/app/api_YYYY-MM-DD.log` へ自動ルーティング）。致命的エラー時は `logger.fatal(...)` / `log_fatal(...)` を使用可能。
- **バックグラウンド処理・定期タスク (`tasks.*`)**:
  - スケジューラ・メトリクス収集: `get_logger("tasks.scheduler")` / `get_logger("tasks.metrics")`（`logs/tasks/scheduler_YYYY-MM-DD.log` へ出力）。
  - バックアップ処理: `get_logger("tasks.backup")`（`logs/tasks/backup_YYYY-MM-DD.log` へ出力）。
- **監査ログ (`audit.*`)**: 破壊的操作・権限変更・重要操作は必ず `backend/services/audit_service.py`（`audit_service.record(...)`）経由で記録する。DB（`audit_logs` テーブル）への保存と同時に、`audit.operations` ロガー経由で `logs/audit/operations_YYYY-MM-DD.log` に 1 行同期出力される。
- **フロントエンド (`@/lib/logger` / `client.*`)**: 必ず `@/lib/logger` の `logger`（`debug` / `info` / `warn` / `error` / `fatal`）を使用する。`error` / `fatal` は `/api/system/client-logs` 経由で `client.frontend` ロガー（`logs/client/frontend_YYYY-MM-DD.log`）へ非同期集約される。想定内の 404（未設定サーバーアイコン等）は `suppressErrorStatuses: [404]` や `skipErrorLog: true` を用いてエラーログ汚染を防ぐこと。

### 禁止事項 (Don't)
- **バックエンドでの生の `print()` 禁止**: 標準出力への直接 `print()` は使用せず、必ず `backend/core/logging.py` の `get_logger(...)` を通すこと。
- **フロントエンドでの `console.log()` / `console.error()` 等の直接乱用禁止**: コンソール出力制御およびエラー集約を統一するため、必ず `@/lib/logger` の `logger` を使用すること（`logger.ts` 内部実装を除く）。
- **機密情報の平文ログ出力禁止**: パスワード、APIキー、トークン、秘密鍵、TOTP シークレット、Cookie、`Authorization` ヘッダー等の機密情報をログ引数・メッセージに含めないこと（`SensitiveDataFilter` / `MaskingFormatter` による `***MASKED***` 自動マスク機構が存在していても、コードレベルで出力自体を排除する）。
- **Minecraft プロセス出力のシステムログ混入禁止**: Minecraft サーバープロセスの `stdout` / `stderr`（`backend/services/minecraft.py`）をバックエンドのシステムロガー（`backend/core/logging.py`）へ直接流し込まないこと（必ず `logs/instances/<server_id>.log` および WebSocket ストリームへ分離する）。

### 5段階のログレベル選定基準 (`.env` 設定値はすべて大文字表記で統一)
- `FATAL` (`CRITICAL`): システム停止・起動継続不能・データ破損等の致命的例外。
- `ERROR`: 処理失敗、外部通信エラー、捕捉した異常系例外。
- `WARN` (`WARNING`): 非推奨機能の利用、認証失敗、リトライ発生、リソース逼迫などの予兆・準正常系。
- `INFO`: サーバー起動/停止、設定変更、監査イベント、バッチ完了等の重要運用イベント（既定値）。
- `DEBUG`: 開発・障害調査用のパラメータ、フォールバック検知、内部状態遷移。

## リリース・バージョン管理と更新基盤ルール

詳細なリリース手順・配布アーカイブ仕様・オフライン手動更新・緊急ロールバック手順は **`docs/releasing.md`**（英語版: `docs/releasing.en.md`）を必ず参照すること。

1. **バージョンの Single Source of Truth (SSOT)**:
   - アプリケーションバージョン・名称・著作権・ライセンス定義の正本は **`data/app-info.json`** ただ 1 箇所とする。
   - `frontend/package.json` や `frontend/src/generated/app-info.json` のバージョンを直接手編集してはならない。`data/app-info.json` を変更した際は必ず **`node frontend/scripts/sync-app-info.js`** を実行して同期し、続けて **`python3 scripts/check_app_info_sync.py`** がパスすることを確認する。
2. **更新ホワイトリストとユーザーデータの厳格保護**:
   - リリース構成ファイルやスクリプトをルート・`data/` 配下に新設する場合は、`backend/services/update_archive.py`（および `.github/workflows/release.yml` / `docs/releasing.md`）のホワイトリスト定義（`APP_CODE_TARGETS` / `CLEAN_SYNC_DIRS`）との整合性を必ず確認する。
   - Minecraft サーバーデータ（`servers/`）、バックアップ（`backups/`）、Java ランタイム（`data/java/`, `java_runtimes/`）、`.env`、仮想環境（`.venv/`）、`node_modules/` を更新スナップショットの走査対象に絶対に含めてはならない。

## ソースコード・コメント規約 (日英2言語併記・禁止表現基準)

詳細なコメント作成方針・Docstring 形式・自動監査スクリプトの仕様は **`docs/commenting.md`**（英語版: `docs/commenting.en.md`）を参照すること。

1. **日英2言語併記 (English & Japanese)**:
   - ファイル先頭、クラス、主要な関数・カスタムフック・コンポーネントの Docstring / JSDoc、および重要なインラインコメントは、英語（`EN:`）と日本語（`JA:`）の2言語で併記する。
   - 単なる構文のなぞり（What）ではなく、なぜその制御・ガード・OS分岐が必要なのか（Why）を記述する。
2. **禁止表現の完全撤廃 (初期リリース基準)**:
   - 開発時の仮番号・フェーズ番号（`Phase 1`, `フェーズ2`, `Step 1-A`, `Prompt 3`, `R-01`, `B-1`, `F-2`, `T-1`, `Issue #` 等）は残存させない。
   - リリース前の改修履歴・過去との比較（`Added in ...`, `Changed from ...`, `〜から変更`, `以前は〜`, `旧仕様` 等）を排除し、現在の設計意図として現在形で記述する。
   - コメントアウトされた死にコード（Dead Code）は残さず完全に削除する。
3. **コミット前コメント監査**:
   - 変更後は必ず `python3 scripts/check_comments.py` を実行し、コメント品質・禁止表現違反がないことを確認する。


