# 管理者緊急回復ガイド

> **Language / 言語**: [English](../en/admin-recovery.md) | **日本語**

本ガイドは、SectorTail の管理者アカウントがロックアウトされた場合や、パスワード・TOTP MFA 認証器・WebAuthn パスキーの紛失、アカウント無効化、または有効な管理者が不在となった場合の安全な緊急復旧手順を解説します。

---

## 1. ホスト信頼境界セキュリティモデルと利用場面

SectorTail は管理画面からの無認証メールリセット（SMTP）をあえて設けず、**OS / コンテナホストへの操作権限**のみを信頼境界としています:

- **主手段 (`recover-admin.sh` / `recover-admin.bat`)**: ホスト端末またはコンテナ内 `exec` シェルから対話形式で実行します。新パスワードは TTY（`getpass`）からのみ入力し、コマンドライン引数への平文パスワード指定は禁止（シェル履歴・`ps` 露出防止）されています。
- **情報漏洩ゼロのログイン画面ヘルプモーダル**: ログイン画面の「ログインできない場合 / パスワードを忘れた場合」ボタンは、バックエンド API を一切呼び出さず、ユーザー名や内部ファイルパスも露出しない読み取り専用の復旧手順モーダルのみを表示します。
- **対象アカウント制限**: 復旧対象は `role == "admin"` のアカウントに厳格制限されます（欠損管理者を復旧する `--create-admin` 指定時を除く）。一般ユーザーは管理者に連絡してください。
- **環境変数常駐方式の回避**: 再起動のたびに自動リセットされ続けるような環境変数（消し忘れ事故の原因）は採用していません。

---

## 2. 環境別の復旧コマンド

導入形態（[デプロイガイド](deployment.md)）に応じたコマンドを実行してください:

```bash
# Ubuntu / Linux（/opt/sectortail への systemd 導入環境）
sudo /opt/sectortail/recover-admin.sh

# ネイティブ Linux / Android Termux（SectorTail ルートディレクトリで実行）
./recover-admin.sh

# Docker Compose（コンテナ稼働中に実行）
docker compose exec sectortail ./recover-admin.sh
```

```bat
:: Windows（ネイティブ環境・SectorTail ルートまたは --app-dir 指定で実行）
recover-admin.bat
```

### Docker GUI / NAS 環境向けワンショット起動トリガー方式

Web GUI や NAS 管理画面等で対話シェルを開きにくい場合は、マウント先の `<DATA_DIR>` 直下に `RESET_ADMIN_REQUEST` ファイル（既定: `./data/RESET_ADMIN_REQUEST`）を配置してコンテナ／アプリを再起動してください:

```ini
# data/RESET_ADMIN_REQUEST の記述例（空ファイルの場合は admin の一時パスワードを生成）
username=admin
reset_mfa=false
reset_passkeys=false
reactivate=true
```

`consume_startup_recovery_trigger_if_present()` により以下の安全保護が自動適用されます:
1. **DB 更新前アンリンク（1 回限り）**: シンボリックリンクおよび `4096` バイト超のファイルを拒否し、DB 更新**前**に `RESET_ADMIN_REQUEST` を必ず削除（読み取り専用マウント等で削除不可時は中断）したうえで、権限 `0600` の `<DATA_DIR>/admin_recovery_password.txt` に一時パスワードを出力します。
2. **平文パスワード記述の禁止**: `RESET_ADMIN_REQUEST` 内の `password=`・`new_password=`・`pass=` 指定は拒否されます。
3. **オプトアウト設定**: `.env` で `ADMIN_RECOVERY_TRIGGER_ENABLED=false` を設定すると起動時トリガーを完全に無効化できます。

---

## 3. 複数インスタンス環境での安全な対象指定

同一マシン上に複数の SectorTail（本番 `/opt/sectortail` と検証環境など）が同居する場合でも、以下の解決優先順位と確認機能により誤操作を防ぎます:

1. **パス解決の優先順位**: `--db-path <file>` ＞ `--env-file <file>` ＞ `--app-dir <dir>` ＞ スクリプト配置ルート（コンテナ内は `SECTOR_TAIL_HOME`）。`.env` 内の相対パス（`DATABASE_URL`, `DATA_DIR`, `LOG_DIR`）はコマンド実行時の CWD ではなく対象アプリディレクトリ基準で解決されます。
2. **曖昧な CWD の拒否**: `--app-dir` / `--env-file` / `--db-path` 未指定のまま別の `.env` や `data/sector_tail.db` があるディレクトリから起動すると、終了コード `2` で即座に中断します。
3. **事前フィンガープリント確認とドライラン**: 実行時は対象インスタンス識別情報（解決元・アプリパス・`.env`・DB パス／所有者／サイズ／更新日時・`APP_PORT`・`FRONTEND_PORT`・登録サーバー件数／サンプル名・管理者一覧）を表示し、対象ユーザー名または `yes` の入力を求めます。

```bash
# 変更を行わず対象インスタンスの指紋と管理者状態のみ確認
sudo /opt/sectortail/recover-admin.sh --app-dir /opt/sectortail-staging --list-admins

# 明示的な .env を指定して実行予定内容をドライラン確認
./recover-admin.sh --env-file /srv/sectortail-prod/.env --dry-run

# 非対話での 0600 一時パスワード発行（コンテナ外での --yes には明示ターゲット指定が必須）
sudo /opt/sectortail/recover-admin.sh --app-dir /opt/sectortail --generate-password --yes
```

---

## 4. MFA・パスキー・ロックアウト・無効化アカウント・欠損管理者の復旧

復旧実行時は**常に**対象管理者の全 IP における `LoginLockout` を解除し、既存の JWT / Cookie セッションおよび WebSocket 接続をすべて失効させます。オプションを組み合わせて利用できます:

```bash
# パスワードを変更せずロックアウト解除とセッション失効のみ実行
sudo /opt/sectortail/recover-admin.sh --no-password-reset

# 紛失した TOTP MFA シークレット／リカバリコード（mfa_policy='required' 等は維持）とパスキーを解除
sudo /opt/sectortail/recover-admin.sh --no-password-reset --reset-mfa --reset-passkeys

# 無効化された管理者を再有効化し、有効期限 15 分の一時パスワードを発行
sudo /opt/sectortail/recover-admin.sh --reactivate --generate-password --ttl-minutes 15

# admin アカウント自体が削除・欠損していた場合の緊急再作成
sudo /opt/sectortail/recover-admin.sh --username admin --create-admin --generate-password
```

- `mfa_policy="required"` のアカウントに `--reset-mfa` を実行した場合でも必須ポリシーは維持され、次回ログイン時に強制 MFA 再登録フロー（`mfa_setup_required`）へ遷移します。
- 対話パスワード設定時に `--force-change` を併用すると `must_change_password=True` が設定され、ログイン後に `/security` での変更が必須となります。
- `--password` や `--new-password` を CLI 引数で渡す行為は明示的に拒否（終了コード `2`）されます。

---

## 5. 一時パスワード期限・WebSocket 即時失効・終了コード一覧

- **一時パスワードの有効期限**: `--generate-password` および `RESET_ADMIN_REQUEST` で発行された一時パスワードは、`ADMIN_RECOVERY_TEMP_PASSWORD_TTL_MINUTES`（既定 `30` 分）後に `users.recovery_password_expires_at` 判定で失効します。期限切れ後は Web ログイン・SFTP 認証ともに `401`（`i18n:auth.recovery_password_expired`）で拒否され、監査ログ `auth.recovery_password.expired` を記録して `data/admin_recovery_password.txt` を削除します。パスワード変更完了時には有効期限と残存一時ファイルが自動クリアされます。
- **POSIX 所有権と SQLite WAL 保護**: `sectortail` ユーザー所有の DB に対し `root` のまま直接 SQLite を操作すると `-wal`/`-shm` 所有者が壊れます。`recover-admin.sh` は対象 DB 所有者（`runuser` / `gosu` / `sudo`）へ自動降格し、`scripts/recover_admin.py` は UID 不一致を拒否（終了コード `3`）したうえで `sector_tail.db*` を `0600` に維持します。
- **ライブセッションおよび WebSocket 遮断**: 復旧により `User.token_invalid_before` 更新と `UserSession` 削除が行われ、接続中の Console（`/api/console/{server_id}/ws`）および Events（`/api/events/ws`）WebSocket も `4001` で切断されます。全実行結果は秘密値ゼロのまま `admin.emergency_recovery`（`HIGH_RISK_ACTIONS`）として `audit_logs` と `logs/audit/operations_YYYY-MM-DD.log` に記録されます（[セキュリティ設計モデル](security-model.md) / [環境変数と設定リファレンス](configuration.md)）。

| 終了コード | 意味 |
|---|---|
| `0` | 正常完了（`--list-admins` および `--dry-run` を含む） |
| `1` | 想定外のファイル I/O または SQLite エラー |
| `2` | 引数不正、禁止された `--password` 指定、TTY 不在、または複数インスタンス対象曖昧エラー |
| `3` | POSIX UID 不一致（`root` または別ユーザーと DB 所有者の不一致） |
| `4` | 対象 DB/ユーザー未検出、非管理者アカウント指定、`--reactivate` なしの無効アカウント、または強度不足 |
