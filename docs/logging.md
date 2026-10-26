# Logging & Audit Architecture (ロギング・監査ログ仕様書)

本ドキュメントは、SectorTail における責務別ログディレクトリ構成、過去ログ自動圧縮アーカイブ、環境変数設定、ロガー名前空間の実装パターン、およびトラブルシューティング手順をまとめた開発者・運用者向けリファレンスです。

> [!IMPORTANT]
> コードを追加・改修する際は、リポジトリ直下の [`AGENTS.md`](../AGENTS.md) 内 **Logging Guidelines**（`print()` / `console.log()` 直書き禁止・ロガー名前空間の使い分け・機密情報の出力禁止・Minecraft プロセスログの分離原則）を必ず遵守してください。

---

## 1. 責務別のログディレクトリ構造と役割

単一ファイルへの集中によるノイズ混入を防ぎ、障害発生時の原因切り分けを高速化するため、`<LOG_DIR>/`（既定: `logs/`）配下を関心事・発生頻度別に分割して管理します。各サブディレクトリは起動時または初回書き込み時に自動生成されます。

```text
SectorTail/
├── logs/
│   ├── app/                      # 【主アプリ】FastAPI Web API処理、主要ライフサイクル
│   │   └── api_YYYY-MM-DD.log
│   ├── client/                   # 【フロント】ブラウザ側で発生したReactクラッシュ・JSエラー
│   │   └── frontend_YYYY-MM-DD.log
│   ├── tasks/                    # 【バックグラウンド】スケジューラ、定期メトリクス収集、バックアップ処理
│   │   ├── scheduler_YYYY-MM-DD.log
│   │   └── backup_YYYY-MM-DD.log
│   ├── audit/                    # 【監査ログ】ユーザー操作・設定変更等のプレーンテキスト同期出力
│   │   └── operations_YYYY-MM-DD.log
│   ├── instances/                # 【Minecraft】サーバーごとの標準出力・エラー出力ログ
│   │   ├── <server_id_1>.log
│   │   └── <server_id_2>.log
│   ├── server/                   # 【Node.js】Next.js サーバープロセスの起動・ビルド・SSRログ
│   │   └── nextjs.log
│   └── archive/                  # 【圧縮保管庫】日次ローテーション後の過去zip保管庫
│       └── YYYY-MM/
│           └── app_YYYY-MM-DD.zip
└── data/
    └── sector_tail.db            # SQLite DB (audit_logs テーブル等の構造化データを格納)
```

### 各ディレクトリとロガー名前空間の対応表

| ディレクトリ / ファイル | 対応ロガー名前空間 / 出力元 | 主な記録内容 |
|---|---|---|
| `logs/app/api_YYYY-MM-DD.log` | `app.*` およびデフォルトロガー (`__name__`, `uvicorn.*`, `fastapi`) | FastAPI HTTP リクエスト処理、アプリケーション起動/停止ライフサイクル、認証・権限処理 |
| `logs/client/frontend_YYYY-MM-DD.log` | `client.*` (`client.frontend` / `POST /api/system/client-logs`) | ブラウザ側で捕捉された未処理例外、React クラッシュ、`logger.error` / `logger.fatal` 集約ログ |
| `logs/tasks/scheduler_YYYY-MM-DD.log` | `tasks.scheduler`, `tasks.metrics` (`services.scheduler*`, `services.metrics*`) | Cron スケジューラ実行判定、定期メトリクス収集、保持期間クリーンアップ・ダウンサンプリング |
| `logs/tasks/backup_YYYY-MM-DD.log` | `tasks.backup` (`services.backup*`) | ローカル・クラウド・リモートストレージへのバックアップ実行、復元、世代整理 |
| `logs/audit/operations_YYYY-MM-DD.log` | `audit.*` (`audit.operations` / `audit_service.record`) | SQLite `audit_logs` 保存と同時に同期出力される 1 行形式の操作証跡 (`[AUDIT] action=...`) |
| `logs/instances/<server_id>.log` | `backend/services/minecraft.py` (`MinecraftProcess._read_output`) | 各 Minecraft サーバー（Java / Bedrock / Modded）の `stdout` / `stderr` ストリーミング出力（Python システムロガーとは完全分離） |
| `logs/server/nextjs.log` | `frontend/scripts/run-next.js` / `start-*` 起動スクリプト | Next.js 開発・本番サーバーの起動ログ、ビルド出力、SSR 標準出力/標準エラー出力 |
| `logs/archive/YYYY-MM/*.zip` | `backend/core/logging.py` (`archive_and_cleanup_logs`) | 前日以前の `.log` を自動圧縮した月別アーカイブ（`LOG_RETENTION_DAYS` 超過分を自動削除） |

---

## 2. コンソール/ファイル制御・機密マスク・自動圧縮アーカイブ仕様

### 2.1 コンソールとファイルの 2 系統レベル制御
- **コンソール (`StreamHandler`)**: `.env` の `LOG_LEVEL`（既定: `INFO`）以上のログのみを標準出力へ表示します。
- **カテゴリ別ファイル (`DailyCategoryFileHandler`)**: 障害発生時の遡及調査を確実にするため、コンソールの `LOG_LEVEL` に関わらず **常時 `DEBUG` 以上** を `UTF-8` 固定で記録します。また、1 日の中で `LOG_MAX_BYTES`（既定: 10MB）に達した場合は `.1`, `.2` へ安全に分割ローテーションします。

### 2.2 過去ログの自動 zip 圧縮保管と世代保持ルール
1. **実行タイミング**: バックエンド起動時（`setup_logging()`）および日付変更（日次ローテーション）時に自動実行されます。
2. **圧縮対象**:
   - 各ログディレクトリ内の **前日以前の日付を持つ `.log` ファイル**（例: `api_2026-10-25.log`）。
   - `app/`, `client/`, `tasks/`, `audit/` 内で最終更新から **2 日以上経過した未圧縮 `.log` ファイル**。
   - **除外対象**: 当日書き込み中のアクティブなログファイル、オープン中のストリーム、および稼働プロセスが使用する `logs/server/nextjs.log`・`logs/instances/<server_id>.log`（サイズ超過退避後の日付付きファイルを除く）。
3. **保管形式**: `logs/archive/YYYY-MM/<subdir>_YYYY-MM-DD.zip`（例: `logs/archive/2026-10/app_2026-10-25.zip`, `tasks_2026-10-25.zip`）へ `ZIP_DEFLATED` で圧縮格納し、元の `.log` ファイルを削除します。
4. **保持期間クリーンアップ**: `LOG_RETENTION_DAYS`（既定: `14` 日）を超過した過去の `.zip` アーカイブファイルを自動削除し、空になった `YYYY-MM` ディレクトリも整理します（`0` 指定時は自動削除を行いません）。
5. **Windows ファイルロック耐性**: Windows 環境特有のファイルロック競合（`PermissionError` / `WinError 32`）が発生しても例外を安全に吸収し、アプリケーションを決してクラッシュさせません。

### 2.3 機密情報の自動マスク (`SensitiveDataFilter` / `MaskingFormatter`)
`password`, `passwd`, `secret`, `token`, `authorization`, `cookie`, `api_key`, `client_secret`, `totp` 等のキー値、`Bearer` / `Basic` 認証ヘッダ、URL クエリ内トークン、単体 JWT、Argon2 ハッシュを検知し、自動的に `***MASKED***` へサニタイズします（例外スタックトレースを含む）。

---

## 3. 環境変数設定 (`.env`)

ログ関連の環境変数はすべてプロジェクトルート直下の `.env`（テンプレート: [`.env.example`](../.env.example)）内 **`# ---- Logging ----`** セクションに集約されています。ログレベル表記は大文字（`DEBUG | INFO | WARN | ERROR | FATAL`）に統一されていますが、小文字で記述された場合もバックエンド・フロントエンド双方で自動的に大文字へ正規化されます。

| 環境変数名 | 対象 | 既定値 | 指定可能な値 / 説明 |
|---|---|---|---|
| `LOG_LEVEL` | Backend | `INFO` | バックエンドのコンソール出力レベル。`DEBUG \| INFO \| WARN \| ERROR \| FATAL`（`WARNING`, `CRITICAL` も同義）。ファイルログには常時 `DEBUG` 以上が記録されます。 |
| `NEXT_PUBLIC_LOG_LEVEL` | Frontend | `INFO` | ブラウザ `console` に出力する最小レベル。`DEBUG \| INFO \| WARN \| ERROR \| FATAL`（読み込み時に `.toUpperCase()` で正規化）。`ERROR` / `FATAL` は `/api/system/client-logs` へ非同期送信されます。 |
| `LOG_DIR` | Backend / Scripts | `logs` | ログディレクトリのルートパス（配下に `app`, `client`, `tasks`, `audit`, `instances`, `server`, `archive` を自動生成）。相対パスはプロジェクトルート基準で解決されます。 |
| `LOG_RETENTION_DAYS` | Backend | `14` | `logs/archive/YYYY-MM/` 内の圧縮済み `.zip` アーカイブ保持日数。超過分は起動時・日次切替時に自動削除されます。 |
| `LOG_MAX_BYTES` | Backend / Scripts | `10485760` | 単一ログファイルの最大サイズ（バイト単位、既定 10MB）。超過時は日内分割ローテーションを行います。 |

### 5段階ログレベルの選定基準

| レベル | Python 定数マッピング | 用途・選定基準 |
|---|---|---|
| `FATAL` (`CRITICAL`) | `logging.CRITICAL` (50) | 本番での既定 `SECRET_KEY` 起動拒否、データ破損など継続不能な致命的障害 |
| `ERROR` | `logging.ERROR` (40) | API 処理失敗、外部通信エラー、DB 例外、フロントエンドの未捕捉クラッシュ |
| `WARN` (`WARNING`) | `logging.WARNING` (30) | ログイン失敗・権限拒否、非推奨設定フォールバック、リトライ発生、リソース逼迫の予兆 |
| `INFO` | `logging.INFO` (20) | サーバー起動・停止、スケジューラ実行、監査イベント (`[AUDIT]`) などの通常運用イベント |
| `DEBUG` | `logging.DEBUG` (10) | 開発・トラブル調査向けの詳細パラメータ、想定内 404 フォールバック検知、内部状態遷移 |

---

## 4. 実装サンプルコード (Code Snippets)

### 4.1 バックエンド: 役割別ロガーと監査ログの呼び出し

```python
from core.logging import get_logger
from services import audit_service

# 1) Web API / 通常サービス -> logs/app/api_YYYY-MM-DD.log
api_logger = get_logger(__name__)

# 2) スケジューラ / メトリクス定期収集 -> logs/tasks/scheduler_YYYY-MM-DD.log
scheduler_logger = get_logger("tasks.scheduler")
metrics_logger = get_logger("tasks.metrics")

# 3) バックアップ処理 -> logs/tasks/backup_YYYY-MM-DD.log
backup_logger = get_logger("tasks.backup")


async def run_scheduled_backup_with_audit(db, server, actor, request) -> None:
    scheduler_logger.info("Dispatching scheduled backup for server_id=%s", server.id)
    try:
        backup_logger.debug("Collecting world snapshot server_id=%s", server.id)
        # 4) 監査ログ連携 -> SQLite audit_logs 保存 + logs/audit/operations_YYYY-MM-DD.log へ1行同期出力
        audit_service.record(
            db,
            audit_service.AuditAction.SERVER_UPDATE,
            actor=actor,
            target=server.name,
            detail={"event": "scheduled_backup_triggered"},
            request=request,
            server_id=server.id,
        )
        await db.commit()
        api_logger.info("Scheduled backup request committed server_id=%s", server.id)
    except Exception:
        backup_logger.error("Backup task failed server_id=%s", server.id, exc_info=True)
        raise
```

> [!CAUTION]
> パスワード・トークン・秘密鍵などの変数をログメッセージへ直接埋め込まないでください。また、Minecraft サーバープロセスの標準出力は `MinecraftProcess._read_output()` が `logs/instances/<server_id>.log` へ直接ストリーミングするため、`core.logging` のロガーへ流し込まないでください。

### 4.2 フロントエンド: `@/lib/logger` と想定内 404 のエラー抑制

```typescript
import axios from 'axios'
import api from '@/lib/api'
import { logger } from '@/lib/logger'

export async function loadOptionalServerIcon(serverId: string): Promise<string | null> {
  try {
    // 想定内の 404 (server-icon.png 未設定) でグローバル logger.error が発火しないよう指定
    const res = await api.get(`/servers/${serverId}/icon`, {
      responseType: 'blob',
      suppressErrorStatuses: [404], // 全ステータス抑制時は skipErrorLog: true も利用可能
    })
    return URL.createObjectURL(res.data)
  } catch (err) {
    if (axios.isAxiosError(err) && err.response?.status === 404) {
      logger.debug(`Custom icon not set, using default fallback: serverId=${serverId}`)
      return null
    }
    logger.error('Unexpected error while loading server icon', err)
    return null
  }
}
```

---

## 5. トラブルシューティングと管理者ログ取得 API

### 5.1 管理者限定ログダウンロード API

管理者権限（`role == "admin"`）を持つユーザーは、API 経由で各サブディレクトリのログおよび圧縮アーカイブを安全に取得できます。

| エンドポイント | メソッド | 認可 | レート制限 | 概要 |
|---|---|---|---|---|
| `/api/admin/logs` | `GET` | Admin 限定 | `30/minute` | `app/`, `client/`, `tasks/`, `audit/`, `instances/`, `server/`, `archive/` 内の取得可能ファイル一覧を返却 |
| `/api/admin/logs/download` | `GET` | Admin 限定 | `10/minute` | 直近ログ一式の ZIP バンドル（既定）または指定単一ファイルを返却（パストラバーサル・Symlink は `400` 拒否） |

```bash
# 1) 取得可能なログ・アーカイブ一覧を確認
curl -sS -H "Authorization: Bearer $ADMIN_TOKEN" \
     "http://127.0.0.1:${APP_PORT:-11443}/api/admin/logs"

# 2) 各カテゴリの直近ログ一式を ZIP で一括ダウンロード
curl -fL -H "Authorization: Bearer $ADMIN_TOKEN" \
     -OJ "http://127.0.0.1:${APP_PORT:-11443}/api/admin/logs/download"

# 3) 当日の Web API ログ (logs/app/api_YYYY-MM-DD.log) の末尾 50 行を即時確認
curl -sS -H "Authorization: Bearer $ADMIN_TOKEN" \
     "http://127.0.0.1:${APP_PORT:-11443}/api/admin/logs/download?format=raw" | tail -n 50

# 4) 特定カテゴリのログ (例: 監査ログやクライアントエラーログ) を指定取得
curl -sS -H "Authorization: Bearer $ADMIN_TOKEN" \
     "http://127.0.0.1:${APP_PORT:-11443}/api/admin/logs/download?filename=audit/operations_$(date +%F).log"
```

### 5.2 サーバー上での直接確認コマンド

```bash
# Ubuntu / Termux: カテゴリ別にリアルタイム監視
tail -f logs/app/api_$(date +%F).log
tail -f logs/client/frontend_$(date +%F).log
tail -f logs/tasks/scheduler_$(date +%F).log logs/tasks/backup_$(date +%F).log
tail -f logs/audit/operations_$(date +%F).log
tail -f logs/server/nextjs.log
```

```powershell
# Windows (PowerShell): UTF-8 指定でリアルタイム監視
$today = Get-Date -Format "yyyy-MM-dd"
Get-Content ".\logs\app\api_$today.log" -Encoding UTF8 -Tail 50 -Wait
Get-Content ".\logs\server\nextjs.log" -Encoding UTF8 -Tail 50 -Wait
```

### 5.3 自動テストの実行

```bash
source backend/.venv/bin/activate
pytest backend/tests/test_logging.py -v
```
