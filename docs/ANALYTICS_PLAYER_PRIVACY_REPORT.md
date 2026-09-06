# プライバシー配慮型プレイヤー詳細分析 (F-17, F-42) およびマルチテナント組織集計 (F-41) 改修レポート

本書は、個人情報保護・匿名化ガイドライン（F-42）およびマルチテナント設計に基づく、プライバシー配慮型のプレイヤー詳細分析機能（F-17）および組織横断集計 API（F-41）の実装内容・使用技術・設計意図・運用仕様をまとめた技術レポートである。
Windows / Ubuntu / Termux の 3 プラットフォームで外部追加依存なし（Python 標準ライブラリのみ）で動作することを保証している。

---

## 1. 改修背景と目的

Minecraft サーバーの運用において、プレイヤーの定着率（リピーター比率）やアクティブユーザー数（DAU/WAU/MAU）、平均滞在時間はサーバー運営の意思決定に不可欠な指標である。しかし、従来のログ保存やデータベース記録では、プレイヤー名や UUID 等の個人識別情報が平文で保存され、情報漏洩やプライバシー侵害のリスクが存在していた。

本改修では以下の要求を完全に満たすアーキテクチャを実装した：
1. **平文非保存の徹底 (F-42)**: プレイヤー名などの個人識別情報を DB やログへ平文で保存しない。
2. **同意ベースの詳細収集 (オプトイン)**: 管理者が明示的に同意・有効化した場合のみ、暗号論的ソルト付き SHA-256 ハッシュを一時保存。
3. **即時完全匿名化 (ソルトローテーション)**: 管理者の操作によりソルトを再生成し、過去の全履歴を元のプレイヤー名と永久に照合不能にする。
4. **自動破棄**: サーバー設定の保持期限（`metrics_retention_days`）超過分を日次ジョブで自動消去。
5. **高度集計 (F-17)**: 期間 UU、日次 DAU、週次 WAU、月次 MAU、新規 vs リピーター比率、平均滞在時間、日次推移を集計。
6. **組織横断集計 (F-41)**: ロール×サーバースコープ権限（`filter_metrics_readable`）の二重評価による存在秘匿・除外を施した総合メトリクス API (`GET /api/metrics/organization/summary`)。
7. **デザイン憲法 (`DESIGN.md`) 準拠**: ゆめかわカラーパレット、角丸・影・アニメーション、アクセシビリティ対応の同意モーダルとダッシュボードタブ UI。

---

## 2. アーキテクチャと使用技術

### 2.1 不可逆ハッシュ化とソルト管理 (F-42)

- **ハッシュアルゴリズム**: Python 標準ライブラリ `hashlib.sha256` を使用。
- **ソルト生成**: `secrets.token_hex(32)`（暗号論的疑似乱数生成器 CSPRNG）による 256 ビット（64 文字の 16 進文字列）の安全なソルトをサーバーごとに独立管理。
- **ハッシュ計算式**:
  $$\text{player\_hash} = \text{SHA-256}(\text{player\_name.strip()} + \text{salt})$$
- **即時完全匿名化（ソルト再生成）**:
  管理者が `POST /api/metrics/{server_id}/player-analysis/rotate-salt` を呼び出すと、新しいソルトが即座に生成されて `app_settings` に上書きされる。
  過去に記録されたハッシュ値は新しいソルトでは二度と生成できないため、過去のプレイヤーセッションデータは数学的に永久かつ不可逆な匿名化状態となり、リピーター判定も安全にリセットされる。

### 2.2 データベース設計

新設テーブル `player_session_hashes`:
```sql
CREATE TABLE player_session_hashes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    server_id VARCHAR NOT NULL REFERENCES minecraft_servers(id) ON DELETE CASCADE,
    player_hash VARCHAR(64) NOT NULL,
    sampled_at DATETIME NOT NULL
);
CREATE INDEX ix_player_session_hashes_server_time ON player_session_hashes(server_id, sampled_at);
CREATE INDEX ix_player_session_hashes_lookup ON player_session_hashes(server_id, player_hash, sampled_at);
```
- 外部キー制約 `ON DELETE CASCADE` により、サーバー削除時に孤児レコードが残らない。
- インデックスにより、期間クエリおよび過去出現ハッシュのサブクエリ照合が高速に実行可能。

### 2.3 初回 vs リピーター判定および平均滞在時間の集計ロジック (F-17)

1. **初回 vs リピーター判定**:
   指定期間 $[T_{\text{since}}, T_{\text{until}}]$ 内に現れたユニークな各 `player_hash` について、期間開始前（$t < T_{\text{since}}$）に出現履歴が存在するかをサブクエリで評価：
   - 期間前に出現履歴あり $\rightarrow$ **リピーター (Returning)**
   - 期間前に出現履歴なし $\rightarrow$ **新規 (New)**
   - 比率: $\text{new\_ratio} = \frac{\text{new\_count}}{\text{period\_uu}}$, $\text{returning\_ratio} = \frac{\text{returning\_count}}{\text{period\_uu}}$
2. **平均滞在時間の算出**:
   各プレイヤーのセッションサンプル間隔を時系列順に積算。連続するサンプルが 5 分（または $3 \times \text{サンプリング間隔}$）以内であれば同一セッションとして滞在時間を結合。プレイヤーごとの合計滞在時間から平均値 `avg_playtime_seconds` を算出。

### 2.4 マルチテナント組織集計 API (F-41)

- **エンドポイント**: `GET /api/metrics/organization/summary`（および既存互換エイリアス `/api/metrics/org/summary`）
- **権限強制**: `require_permission("menu.metrics.read")`
- **二重防御ロジック (`filter_metrics_readable`)**:
  1. システム管理者 (`admin`) は全サーバーのメトリクス集計を許可。
  2. 一般ユーザーはユーザーロールのサーバースコープ (`role_server_scopes`) で絞り込み。
  3. さらに各サーバーに対する閲覧権限 (`server.metrics.read`) を評価。
  4. 閲覧権限のないサーバーはリストから完全に除外され、名前・ID・ステータスは一切レスポンスに含まれない（除外件数 `excluded_servers` のみ開示し、存在を秘匿）。
- **返却指標**:
  - `server_count`: 権限のあるサーバー数
  - `running_count`: 稼働中サーバー数
  - `overall_uptime_percent`: 全体稼働率 ($\text{running\_count} / \text{server\_count} \times 100$)
  - `total_online_players` / `total_concurrent_players`: 全稼働サーバーの現在プレイヤー数総計
  - `total_memory_mb`: 全サーバーの最新メモリ使用量総計
  - `avg_cpu_percent` / `total_cpu_percent`: CPU 使用率の平均 / 合計
  - `excluded_servers`: 権限がなく秘匿されたサーバー数
  - `servers`: 各サーバーの個別サマリー（稼働状態、TPS、リソース等）

---

## 3. UI/UX 実装とデザイン憲法 (`DESIGN.md`) 準拠

### 3.1 タブ切り替えナビゲーション (`analytics/page.tsx`)
- 画面上部にピルスタイルのタブ切り替えを配置：
  - **メトリクス概要**: 従来の時系列グラフ、KPIカード、JVM/World指標、ヒートマップ、サーバー比較等。
  - **ユニークユーザー・リピート分析**: プライバシー配慮型の詳細プレイヤー分析ダッシュボード。
- URL クエリパラメータ `tab=player_unique_repeat` と完全同期し、ブラウザの戻る/進むやブックマーク・共有に対応。

### 3.2 プライバシー同意モーダル (`PrivacyConsentModal.tsx`)
- **デザインルール準拠**:
  - オーバーレイ: `bg-black/40 backdrop-blur-sm`
  - パネル: `.card-puffy` + framer-motion スプリングアニメーション (`damping: 26, stiffness: 320`)
  - 3 つの保証ポイント（🔒不可逆ハッシュ化、⏳自動破棄、🔄ソルト再生成即時匿名化）をアイコン付きカードで分かりやすく提示。
  - トグルスイッチ（パステルパープル、アクセシビリティ `role="switch"`, `aria-checked` 対応）。

### 3.3 ユニークユーザー・リピート分析パネル (`PlayerUniqueRepeatPanel.tsx`)
- **未同意時**: プライバシー配慮型分析の趣旨説明カードと「同意して収集を有効化する」ボタンを表示（勝手な収集を行わない）。
- **同意後**:
  - ステータスバー（収集状態バッジ、保持期限表示、ソルト再生成ボタン、設定モーダル起動ボタン）。
  - 6 枚の KPI カード（期間 UU、日次 DAU、週次 WAU、月次 MAU、平均滞在時間、新規/リピーター数）。
  - 新規 vs リピーター比率バー（ツートンカラー: パステルピンク / パステルブルー、パーセント表示）。
  - 日次 UU 推移テーブル（日別の新規・リピーター積層プログレスバー表示）。
  - 従来の基本セッション統計（平均同時接続・ピーク同時接続・ピーク時刻・セッション数）の同時表示。

---

## 4. 変更対象ファイル一覧

| 区分 | ファイルパス | 変更内容 |
|---|---|---|
| **[Modify]** | `backend/models.py` | `PlayerSessionHash` モデル追加（CASCADE, インデックス定義） |
| **[Modify]** | `backend/database.py` | `_run_migrations` にインデックス作成ステートメント追加 |
| **[Modify]** | `backend/services/player_presence.py` | ソルト管理（CSPRNG）、ソルト付きSHA-256ハッシュ化、同意判定、ソルト再生成 |
| **[Modify]** | `backend/services/metrics_service.py` | 収集ループ内で同意時のみ `record_names_persistent` を呼び出し |
| **[Modify]** | `backend/services/metrics_retention.py` | `run_retention_cleanup` で保持期限超過 `PlayerSessionHash` の自動削除 |
| **[Modify]** | `backend/services/metrics_player_analysis.py` | `compute_player_detail_analytics`（UU・初回/リピーター・滞在時間集計） |
| **[Modify]** | `backend/schemas.py` | `PlayerAnalysisOut` 拡張、設定・日次推移・組織サマリースキーマ定義 |
| **[Modify]** | `backend/routers/metrics.py` | プレイヤー詳細分析、設定取得/更新、ソルト再生成、`GET /organization/summary` 追加 |
| **[Modify]** | `backend/routers/metrics_admin.py` | `/organization/summary` エイリアス付与および集計フィールド拡充 |
| **[Modify]** | `frontend/src/types/index.ts` | `PlayerAnalysis` 拡張、`PlayerDetailSettings`, `OrganizationSummary` 型定義追加 |
| **[Modify]** | `frontend/src/lib/api.ts` | `metricsApi` に設定・ソルト再生成・組織集計メソッド追加 |
| **[New]** | `frontend/src/components/metrics/PrivacyConsentModal.tsx` | プライバシー同意モーダルコンポーネント |
| **[New]** | `frontend/src/components/metrics/PlayerUniqueRepeatPanel.tsx` | UU・リピーター分析統合ダッシュボードパネル |
| **[Modify]** | `frontend/src/app/analytics/page.tsx` | タブナビゲーション追加、URL クエリ連動、タブ切り替え表示 |
| **[Modify]** | `data/lang/ja_JP.json` | タブ・UU・プライバシー文言の日本語キー追加 (34 キー) |
| **[Modify]** | `data/lang/en_US.json` | 英語キー追加 (ja と 100% 完全同期、全 3,865 キー一致) |
| **[New]** | `backend/tests/test_player_privacy_and_org_summary.py` | 単体テスト（ハッシュ不可逆性・ソルト再生成・存在秘匿・集計ロジック等 12 件） |
| **[New]** | `docs/ANALYTICS_PLAYER_PRIVACY_REPORT.md` | 本改修詳細レポート |

---

## 5. 多言語対応 (i18n) と品質検証

### 5.1 i18n 完全同期検証
- `data/lang/ja_JP.json` と `data/lang/en_US.json` のキー差分検査を実施。
- 差分: **0 件（完全一致）**、総キー数: **3,865 キー**。
- ソースコード内のハードコード文字列は一切なく、すべて `t('analytics.pu_*')` 経由で取得。

### 5.2 単体テスト結果 (`backend/tests/test_player_privacy_and_org_summary.py`)
```
test_detail_disabled_by_default_does_not_persist ... ok
test_detail_enabled_persists_hashes_only ... ok
test_new_vs_returning_ratio_calculation ... ok
test_unconsented_returns_consent_required ... ok
test_admin_has_full_access ... ok
test_filter_metrics_readable_hides_unauthorized_servers ... ok
test_different_salts_produce_different_hashes ... ok
test_in_memory_presence_reset ... ok
test_salt_rotation_severs_correlation ... ok
test_salted_hash_irreversibility ... ok
test_whitespace_normalization ... ok
test_cutoff_resolution ... ok
----------------------------------------------------------------------
Ran 12 tests in 0.019s
OK (ALL 12 TESTS PASSED)
```

### 5.3 既存テスト回帰検証 (`backend/tests/test_final_hardening.py`)
- 全 16 テストがパス（リグレッションなし）。

---

## 6. プラットフォーム互換性

- **Windows**: `hashlib`, `secrets`, `datetime`, `sqlalchemy` のみを使用し、POSIX 固有のシステムコールやシェルコマンドは不使用。
- **Ubuntu**: pure Python + 標準ライブラリで動作。
- **Termux (Android)**: 追加プロセスやネイティブ拡張のビルドを必要とせず、リソース消費を最小限に抑えたインメモリキャッシュ（TTL 15 秒）および効率的な SQL インデックスにより高速動作。

