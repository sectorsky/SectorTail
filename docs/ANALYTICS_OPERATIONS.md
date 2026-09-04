# SectorTail 分析・メトリクス運用ガイド（最終版）

本書は、分析・メトリクス・アラート・エクスポート・保持・権限の各機能について、
ユーザー向け操作説明・API 仕様・環境変数・DB マイグレーション・運用手順・
障害時の復旧手順を 1 冊にまとめたものである。Windows / Ubuntu / Termux の
3 プラットフォームで同一に動作する（OS 依存 API・追加プロセスは不使用）。

---

## 1. ユーザー向け操作説明

### 1.1 分析ダッシュボード（/analytics）
- サーバー選択、期間プリセット（1h/24h/7d/30d）またはカスタム期間（開始・終了・タイムゾーン）を指定する。
- KPI カード（平均・最大・最小・p95・最新値・サンプル数・欠測率）と、CPU / メモリ / プレイヤー数 / TPS / MSPT のグラフを表示する。
- グラフの各系列は表示・非表示を切替可能。イベントマーカー（起動/停止/設定変更等）が重ねて表示される。
- ヒートマップ（曜日×時間）、複数サーバー比較（最大 8 台）、ベースライン比較（前日/前週/前月/イベント前後）、容量予測、プレイヤー分析を各パネルから利用できる。
- 表示状態は「保存済みビュー」として保存・共有可能（共有には `metrics.view.share` 権限が必要）。

### 1.2 エクスポート
- 形式は CSV（BOM 付き UTF-8、Excel 互換）または JSON Lines。粒度は raw / 5m / 1h / 1d。
- 列名・ファイル名は言語設定（ja/en）に従う。欠測は空セル / null で出力され、0 には置換されない。
- 上限（行数・期間・同時実行数）を超える場合は 422/429 が返る（後述の環境変数で調整可能）。

### 1.3 アラート（/alerts）
- ルール: 指標（CPU/メモリ/TPS/MSPT/プレイヤー数/ディスク空き/稼働率/収集遅延/欠測率）× 演算子 × 閾値に、持続時間・ヒステリシス（復旧閾値）・クールダウン・再通知間隔・最大通知数を設定する。
- 通知チャネル: Web（通知センター）/ Discord / メール（SMTP）/ 汎用 Webhook。
- インシデントは open → acknowledged → in_progress → resolved / suppressed の状態遷移を持ち、コメント・担当者を記録できる。
- 自動対応は「警告送信」「バックアップ提案」「再起動提案」のみ。再起動等の実行は UI からの承認 + 再認証が必要。

### 1.4 レポート
- 分析画面のレポートボタンから日次 / 週次の自己完結 HTML レポートを新規タブで開く。ブラウザの印刷機能で PDF 化できる。

### 1.5 保持・プライバシー
- 全体設定画面の「プライバシーとデータ保持」カードに、現在の保持ポリシーと各層の削除境界（cutoff）・削除予定件数を表示する。
- 保持日数 **0 = 無期限保持（削除しない）**。生データはサーバー個別設定（未設定時は全体既定 30 日）、集計データは粒度別（5分=90日 / 1時間=366日 / 1日=1825日）。
- プレイヤー名は既定では永続化しない（メモリ内スナップショットのみ）。削除・匿名化要求は `DELETE /api/users/{id}`（管理者・再認証必須）で匿名化→削除され、自分のデータは `GET /api/users/me/data-export` で取得できる。

---

## 2. API 仕様（分析系・抜粋）

| メソッド | パス | 権限 | 概要 |
|---|---|---|---|
| GET | `/api/metrics/{server_id}` | server.metrics.read | 時系列（cursor/offset ページング、sort、total 付き） |
| GET | `/api/metrics/{server_id}/summary` | server.metrics.read | 期間集計 + 稼働率 + データ品質 |
| GET | `/api/metrics/{server_id}/capabilities` | server.metrics.read | 計測能力（supported/reason） |
| GET | `/api/metrics/summary` | server.metrics.read（サーバー毎） | 全サーバー最新状態（権限外は除外） |
| GET | `/api/metrics/compare` | server.metrics.read（フィルタ） | 複数サーバー比較（excluded_servers で除外件数のみ） |
| GET | `/api/metrics/{server_id}/heatmap` / `player-analysis` | server.metrics.read | ヒートマップ / プレイヤー分析 |
| GET | `/api/metrics/{server_id}/export` | server.metrics.export | CSV/JSON ストリーミング（レート制限 10/分、同時実行上限あり） |
| GET | `/api/metrics/{server_id}/aggregate` | server.metrics.read | 5m/1h/1d バケット集計（min/max/avg/p95） |
| GET | `/api/metrics/{server_id}/baseline` / `forecast` | server.metrics.read | ベースライン比較 / 容量予測 |
| GET/POST | `/api/metrics/{server_id}/events` | read / server.metrics.write | 変更イベントの参照 / 登録（冪等） |
| GET/POST/PATCH/DELETE | `/api/metrics/views` | 認証 + 共有は metrics.view.share | 保存済みビュー CRUD |
| GET | `/api/metrics/{server_id}/report` | server.metrics.read | 日次/週次 HTML レポート |
| GET | `/api/metrics/org/summary` | menu.metrics.read + サーバー毎 read | 組織横断集計（権限スコープ済み）【第6回追加】 |
| GET | `/api/metrics/retention/policy` | menu.metrics.read | 保持ポリシーと削除プレビュー【第6回追加】 |
| POST | `/api/metrics/retention/run` | menu.settings.write | 保持削除の即時実行（冪等・監査記録）【第6回追加】 |
| GET | `/api/metrics/privacy/policy` | 認証 | 個人情報方針（機械可読）【第6回追加】 |
| GET | `/api/users/me/data-export` | 認証（本人） | 自分のデータのエクスポート【第6回追加】 |

### 後方互換（第6回時点）
- `GET /api/metrics/{server_id}` は従来のキー（`metrics`, `server_id`, `granularity`）を維持し、`total` / `next_cursor` / `sort` / `since` / `until` は追加フィールド。既存クライアントは追加を無視できる。
- `offset` パラメータは維持（`cursor` 指定時は cursor 優先）。
- 旧カラム `timestamp` は `sampled_at` と同値で書き続ける（既存クエリ互換）。
- エラーは `i18n:<key>` 形式で返し、フロントが翻訳する契約を維持。
- OpenAPI: `/api/docs`（Swagger UI）/ `/api/redoc` に全エンドポイントが自動反映される。

---

## 3. 環境変数（.env）と実行時設定（app_settings）

### .env（起動時に確定。変更は再起動が必要）
| キー | 既定 | 説明 |
|---|---|---|
| `SECRET_KEY` | （要変更） | 本番（APP_DEBUG=false）で既定値のままだと起動拒否 |
| `APP_HOST` / `APP_PORT` | 0.0.0.0 / 11443 | バックエンド待受 |
| `DATABASE_URL` | sqlite+aiosqlite:///./data/sector_tail.db | DB 接続（sqlite:// は自動正規化） |
| `CORS_ORIGINS` | localhost 系のみ | カンマ区切りの明示ホワイトリスト |
| `METRICS_INTERVAL_SECONDS` / `METRICS_RETENTION_DAYS` | 10 / 30 | 収集間隔・保持のフォールバック既定 |

### app_settings（DB。全体設定画面から変更可・再起動不要）
| キー | 既定 | 説明 |
|---|---|---|
| `metrics_interval_seconds` | 10 | 収集間隔（最低 1 秒） |
| `metrics_max_concurrency` | 4 | 収集の最大同時実行数 |
| `metrics_sample_timeout_seconds` / `metrics_retry_max` / `metrics_retry_backoff_ms` | 5 / 1 / 500 | 計測タイムアウト・再試行 |
| `metrics_world_probe_interval_samples` | 6 | ワールド指標の間引き周期 |
| `metrics_retention_days_default` | 30 | 生データの全体既定保持（0=無期限） |
| `metrics_rollup_retention_days_{5m,1h,1d}` | 90/366/1825 | 集計データ保持（0 以下=無期限） |
| `metrics_export_max_rows` / `metrics_export_max_days` / `metrics_export_timeout_seconds` / `metrics_export_max_concurrent` | 50000 / 366 / 55 / 2 | エクスポート上限・タイムアウト・同時実行数【同時実行数は第6回追加】 |
| `alert_eval_interval_seconds` / `alert_smtp_*` / `alert_webhook_url` | 30 / 空 | アラート評価間隔・通知チャネル設定 |

---

## 4. DB マイグレーション

- 起動時に `init_db()` が `Base.metadata.create_all`（新規テーブル）+ `_run_migrations()`（冪等な `ALTER TABLE ADD COLUMN` / `CREATE INDEX IF NOT EXISTS` / 既存データの `UPDATE`）を実行する。
- SQLite の `ADD COLUMN` は非破壊のため既存データを壊さない。重複適用は例外捕捉でスキップされる（冪等）。
- 第6回ではスキーマ変更なし（第5回までの `metric_rollups` / `saved_views` / 拡張カラムをそのまま利用）。
- サーバー削除時は `metric_rollups` / `server_metric_events` / `server_metrics` を明示削除（第6回追加。PRAGMA foreign_keys 非依存で孤児行を防ぐ）。

---

## 5. 運用手順

- 起動: 各 OS の `start-*-prod` スクリプト（Windows: `start-windows-prod.bat`、Ubuntu: `start-ubuntu-prod.sh`、Termux: `start-termux-prod.sh`）。
- バックグラウンドジョブ: 収集ループ / 保持削除（日次）/ ロールアップ（日次）/ アラート評価 / 権限失効ウォッチャーはすべて同一プロセス内の asyncio タスク。追加プロセスは生成しない。
- 保持設定変更後の影響確認: `GET /api/metrics/retention/policy` で cutoff と削除予定件数を確認してから、必要なら `POST /api/metrics/retention/run` で即時実行する（結果は監査ログ `metrics.retention.run` に記録）。
- 負荷チューニング: サーバー台数が多い環境では `metrics_max_concurrency` を下げ、Termux では `metrics_export_max_concurrent=1` を推奨。

## 6. 障害時の復旧手順

| 症状 | 原因と復旧 |
|---|---|
| メトリクスが記録されない | サーバーが `running` でない、または計測タイムアウト。`collection_status` / `error_code` を `/summary` で確認。コレクターは例外を捕捉して継続する設計 |
| 古いデータが消えない | 保持日数が 0（無期限）になっていないか確認。`POST /api/metrics/retention/run` で手動実行し、監査ログで削除件数を確認 |
| エクスポートが 429 | 同時実行上限（`metrics_export_max_concurrent`）到達。時間を置くか上限を調整 |
| Webhook 通知が届かない | SSRF ガードでブロックされている可能性（プライベート IP / 非 HTTP / DNS 失敗）。設定値とログを確認 |
| 起動時に SECRET_KEY で停止 | 本番モードで既定値のまま。`.env` にランダムな `SECRET_KEY` を設定 |
| DB 破損・移行失敗 | SQLite ファイルをバックアップしてから旧バージョンのコードへ戻す（ロールバック手順は最終改修レポート §11 参照）。マイグレーションは冪等のため再起動で再適用される |

## 7. プラットフォーム別の注意点

| 項目 | Windows | Ubuntu | Termux |
|---|---|---|---|
| iowait | 非対応（`not_supported` で表示、値は捏造しない） | 対応 | 非対応 |
| タイムゾーン DB | tzdata（同梱 pure Python）で解決、OS の zoneinfo 不要 | 同左 | 同左（OS の /usr/share/zoneinfo が無くても動作） |
| スケジューラ/ジョブ | 同一プロセスの asyncio タスク | 同左 | 同左（プロセス制約に配慮） |
| リソース | `metrics_max_concurrency` / エクスポート上限で調整可 | 同左 | 低リソース向けに各上限を小さく推奨 |
