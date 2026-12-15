# SectorTail v0.0.3 リリースリスク管理表

**Language / 言語**: [English](RISK_REGISTER.md) | **日本語**

**v0.0.3 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リスクサマリーマトリクス

| リスク ID | カテゴリ | 重大度 | 発生確率 | 軽減策 / コントロール | 状態 |
|---|---|---|---|---|---|
| **R-03-01** | セキュリティ / ベースイメージ | **High** | Low | `Dockerfile` のビルドおよびランタイム基盤を `node:22-bookworm-slim`（Node.js 22 LTS `22.24.0+`）へ更新し `CVE-2026-143941`〜`143948` に対処 | 対策済み (`test_docker_and_container_mode.py`) |
| **R-03-02** | 可用性 / サーバー作成 | **High** | Medium | HTTP/2 優先＋自動 IPv4・HTTP/1.1 フォールバック（`stream_url_to_file_with_resilience`）、接続・ストール・全体タイムアウト、中断・一時削除・起動時孤立修復を実装 | 対策済み (`test_server_download_resilience_and_cancel.py`) |
| **R-03-03** | セキュリティ / 管理者回復 | **Critical** | Low | ホスト信頼型 CLI（`getpass` 対話、平文 `--password` 拒否、管理者限定、全ロック・セッション・WS 遮断）と DB 更新前削除 `RESET_ADMIN_REQUEST`（`O_NOFOLLOW`・`password=` 禁止） | 対策済み (`test_admin_emergency_recovery.py`) |
| **R-03-04** | DB / POSIX WAL 所有権 | **High** | Low | `recover-admin.sh` は再帰防止付きで `root` → DB 所有者へ自動降格し、Python 側は UID 不一致拒否（終了コード `3`）および `0600` 保護を実施 | 対策済み (`test_admin_emergency_recovery.py`) |
| **R-03-05** | 複数インスタンス経路分離 | **High** | Low | CLI のターゲット優先順と曖昧 `CWD` 遮断、起動スクリプトの `.env` `APP_PORT` 伝播、および `next.config.js` のフロントエンド用 `PORT` 非参照を徹底 | 対策済み (`test_ubuntu_systemd_service.py`, `nextConfigRewrites.test.ts`) |
| **R-03-06** | 認証 / 同一秒ログイン判定 | **Medium** | Low | 整数秒 `iat` に加えマイクロ秒精度 `iat_us` クレームを導入し、セッション無効化直後（1 秒以内）の新規ログイン誤拒否を根絶 | 対策済み (`test_admin_emergency_recovery.py`) |
| **R-03-07** | コンテナ / 外部ランタイム | **Medium** | Unknown | 実行環境に稼働中 Docker デーモン・Windows ランナー・特権 `systemd` PID 1 変更権限がない領域が存在 | PR CI およびメンテナ実機確認まで `[Unverified]` |

---

## 2. 詳細リスク分析とロールバック方針

### R-03-01・R-03-02: コンテナ脆弱性およびサーバーダウンロード停滞
- **リスク**: EOL 済み `node:20-bookworm-slim` の既知脆弱性残存、および IPv6/HTTP/2 環境下での CDN 無応答や毎チャンク通知更新による DB 負荷・`running` 通知残留。
- **軽減策**: `Dockerfile` を `node:22-bookworm-slim` へ刷新し、[`server_download.py`](../../../backend/services/server_download.py) へ期限付きタイムアウト（`SERVER_DOWNLOAD_*_TIMEOUT_SECONDS`）・フォールバック再試行・キャンセル API・`_reconcile_orphaned_job_notifications` 起動修復を組み込みました。

### R-03-03・R-03-04・R-03-06: 管理者緊急回復と SQLite WAL 整合性
- **リスク**: 無認証 Web パスワードリセットや常駐環境変数リセットによる乗っ取り、および `root` での SQLite 操作による `-wal`/`-shm` 所有者破壊、同一秒内ログイン時の `401` 誤遮断。
- **軽減策**: ログイン画面の案内は読み取り専用モーダル（`LoginRecoveryHelpModal`）に限定し、`RESET_ADMIN_REQUEST` は DB 変更前に削除、UID 不一致拒否と `0600` 固定に加え `iat_us` 比較で同一秒内ログインの正当性を保証します。

### R-03-05・R-03-07: 複数インスタンス競合とロールバック手順
- **リスク**: `PORT=11443` 既定上書きや Next.js による `process.env.PORT` 誤採用により、別インスタンス誤転送や `ECONNABORTED` 自己ループが発生する懸念。
- **復旧計画**: リリース時は不変の `SectorTail-v0.0.3.zip` / `.sha256` / `SHA256SUMS.txt` を発行するため、ネイティブ環境では `/admin/update` のスナップショット復元または `bash rollback.sh`（Windows は `rollback.bat`）、Docker 環境では前バージョンタグへのチェックアウトと `docker compose up -d --build` で安全に切り戻せます。
