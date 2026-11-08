# SectorTail ソースコード・コメント規約 (Commenting Guidelines)

> 本規約は、SectorTail の初期リリース（v0.0.1）および今後の保守開発における全ソースコードのコメント品質・言語基準を定めた公式ドキュメントです。
> AI コーディングエージェントおよび開発者は、すべてのコード変更において本規約を厳格に遵守してください。

---

## 1. 基本原則：日英2言語併記 (English & Japanese)

SectorTail はグローバルなオープンソースコミュニティと国内ユーザーの双方に向けて開発されています。
そのため、すべての主要なコメントは **英語（`EN:`）と日本語（`JA:`）の2言語** で記述します。

### 1.1 適用範囲
1. **ファイル／モジュール先頭**: すべてのソースファイル先頭のモジュール Docstring / JSDoc / ファイルヘッダーコメント。
2. **クラス・主要な関数・カスタムフック・コンポーネント**: 目的・入出力・前提条件を説明する Docstring / JSDoc。
3. **重要なインラインコメント**: 単なる処理のなぞり（What）ではなく、**「なぜそのガード・例外処理・非同期制御が必要なのか（Why）」**、OS固有の差異、セキュリティ境界、競合状態の防止などの設計意図を説明するコメント。

---

## 2. 各言語・ファイル形式での記述スタイル

### 2.1 Python (Docstring & Inline Comments)

#### モジュール Docstring
```python
"""
EN: Single Source of Truth (data/app-info.json) synchronization validation linter.
JA: Single Source of Truth (data/app-info.json) 同期検証リンター。
"""
```

#### 関数 / クラス Docstring
```python
def verify_access_token(token: str) -> TokenPayload:
    """
    EN: Verify JWT access token signature and decode the payload.
    JA: JWTアクセストークンの署名を検証し、ペイロードを復号・展開する。

    Args:
        token: Raw JWT access token string.

    Returns:
        TokenPayload: Decoded payload containing user ID and permissions.

    Raises:
        AuthenticationError: If the token is invalid or expired.
    """
```

#### インラインコメント
```python
# EN: Use SQLite online backup API to safely duplicate the database under WAL mode.
# JA: WALモード下でも安全に複製するため、SQLiteのオンラインバックアップAPIを使用する。
```

---

### 2.2 TypeScript / JavaScript (JSDoc & Inline Comments)

#### ファイルヘッダー / JSDoc
```typescript
/**
 * EN: Modal dialog component for confirming system update or rollback execution.
 * JA: システム更新またはロールバックの実行を確認するモーダルダイアログコンポーネント。
 */
export function RollbackConfirmModal({ isOpen, onClose }: ModalProps) {
  // EN: Prevent accidental background click triggers while an update is actively in progress.
  // JA: 更新処理が進行中の間は背景クリックによる誤操作を防止する。
```

---

### 2.3 Shell / PowerShell / Batch スクリプト

```bash
#!/usr/bin/env bash
# EN: SectorTail production startup launcher for Ubuntu and POSIX Linux environments.
# JA: UbuntuおよびPOSIX Linux環境向けSectorTail本番起動ランチャー。

# EN: Ensure the environment file exists and generate a cryptographically secure SECRET_KEY on first run.
# JA: 初回起動時に環境設定ファイルが存在することを確認し、安全なSECRET_KEYを自動生成する。
python3 scripts/init_env.py --quiet || true
```

```powershell
# EN: Verify that the required runtime dependency exists in system PATH.
# JA: 必須ランタイム依存関係がシステムPATHに存在することを確認する。
```

```bat
@echo off
REM EN: SectorTail Windows production supervisor loop.
REM JA: SectorTail Windows本番監視ループ。
```

---

### 2.4 設定ファイル (.env.example, YAML, Systemd ユニット)

```bash
# EN: Listen port for the Next.js frontend web application.
# JA: フロントエンド (Next.js) Webアプリケーションのリッスンポート。
FRONTEND_PORT=3000
```

```yaml
# EN: Execute linting, AppInfo synchronization, and configuration integrity checks.
# JA: 静的解析、AppInfo同期、および設定管理整合性チェックを実行する。
```

```ini
# EN: SectorTail backend application systemd service unit.
# JA: SectorTailバックエンドアプリケーションのsystemdサービス定義。
[Unit]
Description=SectorTail Backend
```

---

## 3. 絶対禁止事項（Prohibited Patterns）

初期リリース（v0.0.1）の公開コードベースにおいて、以下の表現をコメント内に含めることは **一切禁止** します。

### 3.1 開発時の仮番号・フェーズ番号の記載禁止
- 開発途中に使用した作業フェーズ番号や管理用ラベル（例: `Phase 1`, `フェーズ2`, `Step 1-A`, `Prompt 3`, `R-01`, `B-1`, `F-2`, `T-1`, `Issue #42` など）はコメントに残さないでください。
- すべてのコードは「完成された初期リリースプロダクト」の一部として存在します。

### 3.2 リリース前の改修履歴・過去との比較表現の禁止
- 過去の試行錯誤や以前のバージョンとの比較コメント（例: `Added in ...`, `Changed from ...`, `Refactored ...`, `Previously ...`, `Legacy ...`, `〜から変更`, `〜対応で追加`, `以前は〜だった`, `旧仕様`, `不具合1修正` 等）は一切記載しないでください。
- すべてのコメントは **「初期リリース（v0.0.1）時点の現在の仕様と設計意図（Why）」** として、現在形で記述してください。

### 3.3 コメントアウトされた死にコード（Dead Code）の禁止
- かつて使用していた古い実装や、不要になったコード行をコメントアウトしたまま放置しないでください。
- 変更履歴は Git コミットログで追跡できるため、不要なコードは完全に削除してください。

### 3.4 自明な構文の機械的反復の禁止
- コードを読めば 1 秒でわかる代入や呼び出し（例: `// 変数 a に 1 を代入する`）はコメントとして無価値です。
- 書くべきは **「なぜその処理が必要なのか（Why）」** です：
  - なぜその引数ガードが必要なのか
  - なぜそのタイムアウト時間なのか
  - なぜ排他制御（Mutex / トランザクション）をかけるのか
  - どのような OS 固有の制約を回避しているのか

---

## 4. 品質監査スクリプト (`scripts/check_comments.py`)

リポジトリ内の全コメントが本規約に準拠しているかを機械的に検証するため、専用のリンターを提供しています。

### 実行方法
```bash
# リポジトリ全域のコメント品質検査
python scripts/check_comments.py

# 特定スコープのみの検査
python scripts/check_comments.py --scope scripts --scope frontend/scripts
```

### 検出対象
1. **仮番号・フェーズ番号の残存**: `Phase\s*\d`, `フェーズ\s*\d`, `Prompt\s*\d`, `Step\s*\d+` 等。
2. **改修履歴表現の残存**: `旧仕様`, `以前は`, `から変更`, `対応で追加`, `Added in`, `Changed from`, `Previously` 等。
3. **日英2言語併記の欠落**: モジュールヘッダーやコメントにおいて、片方の言語のみで記述されている箇所の検知。
