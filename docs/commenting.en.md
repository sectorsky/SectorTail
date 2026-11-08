# SectorTail Source Code Commenting Guidelines

> This document defines the official code commenting standards and bilingual (English and Japanese) guidelines for SectorTail's initial release (v0.0.1) and future maintenance.
> AI coding agents and contributors must strictly adhere to these guidelines for all code modifications.

---

## 1. Core Principle: Bilingual Comments (English & Japanese)

SectorTail is built for both the international open-source community and Japanese domestic users.
Therefore, all primary code documentation and comments must be written in **both English (`EN:`) and Japanese (`JA:`)**.

### 1.1 Scope of Application
1. **File and Module Headers**: Module Docstrings, JSDoc blocks, or file header comments at the beginning of every source file.
2. **Classes, Primary Functions, Custom Hooks, and Components**: Docstrings and JSDoc blocks explaining purpose, inputs, outputs, side effects, and invariants.
3. **Important Inline Comments**: Rationale explaining **"Why a guard, exception handler, or concurrency control is required"**, OS-specific differences, security boundaries, and race-condition mitigations, rather than merely repeating syntax (What).

---

## 2. Formatting Styles by Language and File Type

### 2.1 Python (Docstrings & Inline Comments)

#### Module Docstring
```python
"""
EN: Single Source of Truth (data/app-info.json) synchronization validation linter.
JA: Single Source of Truth (data/app-info.json) 同期検証リンター。
"""
```

#### Function / Class Docstring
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

#### Inline Comments
```python
# EN: Use SQLite online backup API to safely duplicate the database under WAL mode.
# JA: WALモード下でも安全に複製するため、SQLiteのオンラインバックアップAPIを使用する。
```

---

### 2.2 TypeScript / JavaScript (JSDoc & Inline Comments)

#### File Header / JSDoc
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

### 2.3 Shell / PowerShell / Batch Scripts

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

### 2.4 Configuration Files (.env.example, YAML, Systemd Units)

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

## 3. Strictly Prohibited Patterns

In the initial release (v0.0.1) and clean repository state, the following patterns are **strictly prohibited** in comments:

### 3.1 Temporary Development Labels and Phase Numbers
- Do not retain internal development phase tags or tracking markers (e.g., `Phase 1`, `フェーズ2`, `Step 1-A`, `Prompt 3`, `R-01`, `B-1`, `F-2`, `T-1`, `Issue #42`).
- All code exists as a cohesive part of the finished initial release product.

### 3.2 Pre-release Modification History and Legacy References
- Do not include references to past iterations or pre-release refactoring (e.g., `Added in ...`, `Changed from ...`, `Refactored ...`, `Previously ...`, `Legacy ...`, `〜から変更`, `以前は〜だった`, `旧仕様`, `Bug fix #...`).
- All comments must state the **current specification and design intent (Why)** at the v0.0.1 baseline in the present tense.

### 3.3 Commented-out Dead Code
- Never leave obsolete or commented-out code blocks in source files.
- Version history is preserved in Git commit history. Remove obsolete code entirely.

### 3.4 Trivial Repetition of Syntax
- Avoid trivial comments that merely repeat what the code does (e.g., `// assign 1 to variable a`).
- Focus comments on **Why**:
  - Why a specific argument guard is required
  - Why a particular timeout or threshold was selected
  - Why concurrency locking or transactions are employed
  - Which OS-specific idiosyncrasies or edge cases are being handled

---

## 4. Quality Audit Script (`scripts/check_comments.py`)

A dedicated linter is provided to programmatically verify that all comments comply with these standards.

### Usage
```bash
# Verify entire repository
python scripts/check_comments.py

# Verify specific directories / scopes
python scripts/check_comments.py --scope scripts --scope frontend/scripts
```

### Detection Coverage
1. **Phase and temporary labels**: `Phase\s*\d`, `フェーズ\s*\d`, `Prompt\s*\d`, `Step\s*\d+`, etc.
2. **Legacy revision phrasing**: `旧仕様`, `以前は`, `から変更`, `対応で追加`, `Added in`, `Changed from`, `Previously`, etc.
3. **Missing bilingual pairs**: Flags modules or comments lacking either English or Japanese counter-parts.
