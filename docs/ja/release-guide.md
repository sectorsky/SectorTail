# リリース作業ガイド (`docs/ja/release-guide.md`)

> **Language / 言語**: [English](../en/release-guide.md) | **日本語**

本ドキュメントは、SectorTail をリリースする際に従う唯一の手順書（Runbook）です。バージョン番号の確定から更新・新規作成すべきドキュメントの整理、品質ゲートの突破、GitHub Releases への公開手順、配布アセットの仕様と追加要否の判断、リリースノートの書き方、公開後の疎通確認まで、このページを参照するだけで一連のリリース作業を完結できます。

---

## 1. リリース全体フローと内蔵アップデータ連携仕様

SectorTail のネイティブ環境（Ubuntu・Windows・Android Termux）向けアップデート機能は、**GitHub Releases** を配信基盤として利用します。利用者の本番環境には `.git` ディレクトリや `git` コマンドが存在しない前提のため、管理画面のオンライン更新（`/admin/update`）およびオフライン手動 ZIP 更新はいずれも GitHub Releases のメタデータと ZIP アーカイブ構造を直接検証して動作します。

```mermaid
flowchart LR
    V["1. バージョン確定 & SSOT 同期"] --> D["2. 文書 & ライセンス更新"]
    D --> Q["3. 検証ゲート & ZIP ドライラン"]
    Q --> T["4. main マージ & vX.Y.Z タグ push"]
    T --> W["5. release.yml 自動生成 (5 アセット)"]
    W --> N["6. リリースノート整備"]
    N --> P["7. 公開後疎通 & ハッシュ確認"]
```

### 内蔵アップデータ連携仕様（公開時に必ず満たすべき契約）

各環境の SectorTail が新バージョンを正しく検知・検証・適用できるよう、すべての公開リリースは [`update_service.py`](../../backend/services/update_service.py) および [`update_archive.py`](../../backend/services/update_archive.py) の以下仕様を満たす必要があります:

- **照会先エンドポイント**: オンライン更新確認は `GET {GITHUB_API_BASE_URL}/repos/{GITHUB_REPO}/releases/latest`（既定 `sectorsky/SectorTail`、メモリキャッシュ `UPDATE_CHECK_CACHE_TTL=7200` 秒、任意の `GITHUB_TOKEN` でレート制限緩和）へアクセスします。
- **通常リリース（Latest）必須**: `/releases/latest` が取得対象とするのは **公開済み・Draft ではない・Pre-release ではない（Latest 指定された）** リリースのみです。下書き（Draft）やプレリリース（Pre-release）は自動更新対象になりません。
- **SemVer とタグ名一致**: Git タグ名は `v<MAJOR>.<MINOR>.<PATCH>`（例: `v0.0.1`）とし、先頭 `v` を除いた文字列が [`data/app-info.json`](../../data/app-info.json) の `"version"` と完全一致している必要があります。
- **アーカイブ／チェックサム解決順序（`_select_release_assets`）**:
  - アーカイブ優先順: `SectorTail-v<version>.zip` → `SectorTail-<tag>.zip` → `SectorTail-<version>.zip` → 任意の先頭 `.zip` アセット → `zipball_url`。GitHub が自動生成する `Source code (zip)`（`zipball_url`）は開発・テスト用ファイルを含み `.sha256` サイドカーを持たないため、更新配布元として使用しません。
  - チェックサム優先順: `<archive>.sha256`（`SectorTail-v<version>.zip.sha256`）→ `SHA256SUMS.txt` / `SHA256SUM.txt`。有効なチェックサムアセットが存在しない場合、オンライン更新は安全のためフェイルクローズ（`HTTP 400` / `i18n:update.checksum_missing`）で停止します。
- **サイズ上限と必須同梱ファイル**: ダウンロード・アップロード共通上限 `UPDATE_MAX_ZIP_SIZE_MB=250` MB、展開上限 `2 GiB`、Symlink / ZipSlip 全面拒否が適用されます。また `REQUIRED_ARCHIVE_FILES` 全 13 点（コア 8 点: `backend/main.py`, `frontend/package.json`, `data/app-info.json`, `LICENSE`, `NOTICE`, `README.md`, `data/license/node-licenses.json`, `data/license/python-licenses.json` および `REQUIRED_FRONTEND_ROUTE_FILES` 5 点: `frontend/src/app/page.tsx`, `frontend/src/app/dashboard/page.tsx`, `frontend/src/app/servers/page.tsx`, `frontend/src/app/admin/logs/page.tsx`, `frontend/src/app/admin/update/page.tsx`）と存在時の `README.ja.md` を必須収録し、開発専用パス（`backend/tests/`, `frontend/src/__tests__/`, `frontend/e2e/`, `docs/release/`, `docs/assets/screenshots/`, `AGENTS*.md`, `DESIGN*.md`, 生成済み `sw*.js*`）は除外されている必要があります。加えて `.github/workflows/release.yml` では、リポジトリ内の全 `frontend/src/app/**/page.tsx`・`frontend/src/components/logs/*.tsx` 収録確認および展開物単体の本番 `next build` 全ルート出力検証を実施します。

---

## 2. バージョン確定と作成・更新すべきドキュメント・ファイル一覧

### セマンティックバージョニング運用

[`data/app-info.json`](../../data/app-info.json) の `"version"` は `MAJOR.MINOR.PATCH`（SemVer）、Git タグは `vMAJOR.MINOR.PATCH` とします:
- **初回一般公開 (`0.0.1`)**: 全機能の安定化、`CHANGELOG` 初版、およびリリース監査・チェックリスト一式を整えて公開します。
- **パッチ (`0.0.x`) / マイナー (`0.x.0`) / メジャー (`x.0.0`)**: [`data/app-info.json`](../../data/app-info.json) を更新し、`sync-app-info.js` で派生ファイルを同期した上で関連ドキュメントを更新し、タグを打刻します。

### バージョン確定時に更新・作成するファイル一覧

| 対象ファイル / ディレクトリ | 実施タイミング | 作業内容・注意点 |
|---|---|---|
| [`data/app-info.json`](../../data/app-info.json) と同期対象群 | 毎回必須 | `"version"`（および必要に応じて著作権年）を更新後、`node frontend/scripts/sync-app-info.js` を実行して `frontend/src/lib/appInfo.generated.json`, `frontend/package.json`, `frontend/package-lock.json`, `frontend/public/manifest.json`, `pyproject.toml` を自動同期し、`python3 scripts/check_app_info_sync.py` で検証します。派生ファイルを手編集してはなりません。 |
| [`CHANGELOG.md`](../../CHANGELOG.md) ・ [`CHANGELOG.ja.md`](../../CHANGELOG.ja.md) | 毎回必須 | `## [Unreleased]` 内の変更内容を `## [X.Y.Z] - YYYY-MM-DD` へ昇格させ、日英双方で追加・変更・修正・セキュリティ項目を記述します。 |
| [`README.md`](../../README.md) ・ [`README.ja.md`](../../README.ja.md) | 毎回必須 | バージョンバッジ表記（`Version-<ver>`）・本文中の現行バージョン（`v<ver>`）・最新リリースへのリンク・主要機能・既知の制約・サポート環境一覧を日英双方で最新化します。 |
| [`docs/en/index.md`](../en/index.md) ・ [`docs/ja/index.md`](index.md) | 毎回必須 | 冒頭のバージョン表記（`SectorTail vX.Y.Z`）、ガイド一覧、日英対訳対応表の最終確認日等を同期します。 |
| [`AGENTS.md`](../../AGENTS.md) ・ [`AGENTS.ja.md`](../../AGENTS.ja.md)、`docs/{en,ja}/{configuration,user-guide,updating-and-rollback}.md`、[`bug_report.yml`](../../.github/ISSUE_TEMPLATE/bug_report.yml) | 毎回必須 | 現行バージョン表記と最新リリースへのリンクを更新します。`updating-and-rollback.md` では更新元バージョン別の案内も書き換え、`user-guide.md` の制約一覧も見直します。古い表記やリンクが残っていると `python3 scripts/check_app_info_sync.py` が失敗します。 |
| [`ci.yml`](../../.github/workflows/ci.yml) と文書内コマンドの `pip-audit` 除外指定 | 毎回確認 | `--ignore-vuln` を外して `pip-audit` を実行します。修正版が公開されていれば依存を更新し、`ci.yml` と全文書から除外指定を削除します。対応 Node.js／Python が上流でサポート中かどうかも確認します。 |
| 変更に関係する `docs/{en,ja}/*.md`、`.env.example`、`DESIGN.{md,ja.md}` | 機能・API・設定・UI トークン変更時 | 該当する常設ガイド（`configuration.md`, `api-and-websocket.md`, `database.md`, `updating-and-rollback.md`, `glossary.md` 等）を必ず日英対称で更新し、`check_docs_sync.py --strict --require-full-tree` で確認します。 |
| `data/license/*.json`、[`NOTICE`](../../NOTICE)、[`testing-and-licensing.md`](testing-and-licensing.md) | Python / npm 依存追加・更新時 | `.venv` に `backend/requirements-dev.txt` を導入した上で `(cd frontend && npm run licenses)` を実行して `node-licenses.json` / `python-licenses.json` / `validation-report.json`（エラー・警告 0 件）を更新し、件数変化や新規帰属があれば `NOTICE` と `testing-and-licensing.md` も更新します。 |
| `docs/release/vX.Y.Z/*` | 全リリース標準（コア 6 ペア構成） | リリースごとに標準の 6 ペア構成（`IMPLEMENTATION_PLAN`, `TEST_PLAN`, `RELEASE_CHECKLIST`, `RISK_REGISTER`, `AUDIT_EVIDENCE`, `FINAL_RELEASE_AUDIT` の各 `.md` + `.ja.md`）を作成し、[`docs/{en,ja}/index.md`](index.md)・`README.{md,ja.md}`・`AGENTS.{md,ja.md}` から最新リンクを張ります（過去バージョンフォルダは保持し、リンク切れと明らかな誤記の訂正だけを認めます。当時の実測値は書き換えません）。なお `docs/release/` 配下は配布 ZIP から自動除外されます。 |

```bash
# data/app-info.json 更新後の SSOT 同期・検証
node frontend/scripts/sync-app-info.js
python3 scripts/check_app_info_sync.py

# Python または Node.js の依存関係を変更した場合のみ実行:
.venv/bin/python -m pip install -r backend/requirements-dev.txt
(cd frontend && npm run licenses)
```

---

## 3. リリース前検証ゲートと配布アーカイブ事前検証

バージョンのコミットおよびリリースタグのプッシュ前に、クリーン状態から全自動テスト・静的監査・ビルド検証を実行します:

```bash
# 1. SSOT 同期に未コミット差分が残らないことを確認
node frontend/scripts/sync-app-info.js
git diff --exit-code \
  frontend/package.json \
  frontend/package-lock.json \
  frontend/src/lib/appInfo.generated.json \
  frontend/public/manifest.json \
  pyproject.toml

# 2. バックエンド静的解析・全件テスト・Python 脆弱性スキャン
ruff check backend scripts
.venv/bin/python -m pytest -W default backend/tests
.venv/bin/pip-audit --cache-dir /tmp/pip-audit-cache --ignore-vuln CVE-2026-137940 -r backend/requirements.txt --progress-spinner=off
.venv/bin/pip-audit --cache-dir /tmp/pip-audit-cache --ignore-vuln CVE-2026-137940 -r backend/requirements-termux.txt --progress-spinner=off

# 3. リポジトリ全体の静的監査 7 種 ＋ Docker Compose / コンテナビルド検証
python3 scripts/check_app_info_sync.py
python3 scripts/check_config.py
python3 scripts/check_comments.py --strict
python3 scripts/check_spdx.py
python3 scripts/check_i18n.py
python3 scripts/check_design.py
python3 scripts/check_docs_sync.py --strict --require-full-tree
git fetch origin "main" --depth=50 || true
python3 scripts/check_docs_sync.py --check-git-diff origin/main
docker compose config --quiet
docker build -t sectortail:ci-test .

# 4. フロントエンドのクリーン導入・脆弱性検査・型・Lint・単体テスト・ビルド・ライセンス・SBOM・E2E
(cd frontend && npm ci && npm audit --audit-level=high && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null && npm run test:e2e)
```

> [!TIP]
> `next build` や `validate-licenses.js` の実行後に `frontend/next-env.d.ts` や `data/license/validation-report.json`（タイムスタンプのみ）へ副次的な変更が入る場合があります。完了後は `git status -s` を確認し、不要な自動書換（`git checkout -- frontend/next-env.d.ts` 等）を戻した上で `npx tsc --noEmit` を再確認してください。

### クリーン環境・`release.yml` 同等検証 (Clean-Room Parity Check)

ローカル作業環境には初期化済みの `data/sector_tail.db` 等が存在するため、新規ランナー上で動作する [`.github/workflows/release.yml`](../../.github/workflows/release.yml)（Python `3.12`）特有の DB 未初期化・GC タイミング依存の不具合を見逃すことがあります。`main` へのマージ前に、空の一時 DB と Python `3.12` を用いて同等条件でテストを通過させてください:

```bash
CLEAN_DB_TMP="$(mktemp -d)"
DATABASE_URL="sqlite+aiosqlite:///${CLEAN_DB_TMP}/clean_room.db" \
  uv run --no-project --python 3.12 --with-requirements backend/requirements.txt --with pytest --with pytest-asyncio \
  -- python -m pytest -W default backend/tests
rm -rf "${CLEAN_DB_TMP}"
```

### 配布アーカイブのローカルドライラン確認

公開前に `build_release_archive` が必須ファイルを欠落なく収録し、テスト・開発用ファイル（`backend/tests/`, `docs/release/` 等）を確実に除外することを検証できます（確認後は一時フォルダ `dist/` を削除してください）:

```bash
mkdir -p dist
PYTHONPATH=backend .venv/bin/python - <<'PY'
import json, pathlib, zipfile
from services.update_archive import build_release_archive, inspect_archive_file

root = pathlib.Path(".").resolve()
version = json.loads((root / "data" / "app-info.json").read_text(encoding="utf-8-sig"))["version"]
out_zip = root / "dist" / f"SectorTail-v{version}.zip"
count, digest = build_release_archive(root, out_zip, version)
info = inspect_archive_file(out_zip)
with zipfile.ZipFile(out_zip, "r") as zf:
    names = set(zf.namelist())
assert f"SectorTail-v{version}/LICENSE" in names
assert not any(n.startswith(f"SectorTail-v{version}/backend/tests/") for n in names)
print(f"OK: {out_zip.name} files={count} root={info['root_prefix']} sha256={digest}")
PY
rm -rf dist
```

---

## 4. GitHub Releases への公開手順

### ブランチ構成（`main` / `dev`）と GitHub Desktop での手順

SectorTail は [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) のトリガー設計に合わせたシンプルな 2 ブランチ構成を採用しています:
- **`main`（GitHub の Default Branch）**: 安定・公開専用ブランチです。直接編集せず、`dev` からの Pull Request で CI 全通過を確認してからマージし、`vX.Y.Z` リリースタグは必ず `main` 上で作成します。
- **`dev`**: 普段の開発・修正を行うブランチです。ローカルで作業してプッシュすると CI が自動実行されます。`main` へマージしたあとも **`dev` ブランチは削除せず残してください**。

```mermaid
flowchart LR
    DEV["dev (日常の開発・CI 確認)"] --> PR["Pull Request (base: main <- compare: dev)"]
    PR --> MAIN["main (Default 安定ブランチ)"]
    MAIN --> TAG["タグ vX.Y.Z を作成して Push"]
    TAG --> REL["release.yml -> GitHub Release (5 アセット)"]
```

普段 **GitHub Desktop** と GitHub Web 画面で操作する場合は、以下の順番で安全にリリースできます:
1. **`dev` でコミット＆プッシュ（GitHub Desktop）**: 上部の **Current branch** が `dev` であることを確認し、Summary を入力して **Commit to dev** → **Push origin** をクリックします。GitHub の **Actions** タブで全チェックが緑になるのを待ちます。
2. **`dev` から `main` へ Pull Request を作成・マージ（GitHub Web 画面）**: **Pull requests -> New pull request** を開き、**`base: main` ← `compare: dev`** を選択して **Create pull request** を押します。`CI gate` の合格後に **Merge pull request -> Confirm merge** を押します（完了画面の `Delete branch` は押さないでください）。
3. **`main` を最新化（GitHub Desktop）**: **Current branch** を `main` へ切り替え、**Fetch origin** → **Pull origin** をクリックしてマージ済みコミットをローカルへ取り込みます。
4. **`vX.Y.Z` タグを作成してプッシュ（GitHub Desktop）**: `main` のまま左ペインの **History** タブを開き、一番上のマージコミットを右クリック → **Create Tag...** を選択し、`v<version>`（例: `v0.0.1`、`data/app-info.json` と一致）を入力して **Create Tag** → 上部の **Push origin** をクリックします。
5. **`dev` ブランチへ戻す（GitHub Desktop）**: 誤って `main` を直接編集しないよう、すぐ **Current branch** を `dev` に戻しておきます。
6. **Actions 完了確認とリリースノート整備（GitHub Web 画面）**: **Actions -> release** が緑で完了したら、下の自動公開フロー手順 3〜4 に従ってリリースノートを整え、**Latest** 設定を確認して公開完了です。

### 標準の自動公開フロー（`.github/workflows/release.yml` 利用）

`v*.*.*` 形式の注釈付きタグをプッシュすると [`.github/workflows/release.yml`](../../.github/workflows/release.yml) が自動実行され、全件 CI の合格確認（同じファイル一式の直近 1 時間以内の全件実行は再利用）・バージョン一致検証・配布 ZIP / `.sha256` / `SHA256SUMS.txt` / CycloneDX SBOM 2 点の生成・GitHub Release 作成（`softprops/action-gh-release@v2`）まで一括完了します。

1. **公開ブランチ (`main`) の準備**: バージョン番号・`CHANGELOG.{md,ja.md}`・`docs/release/v<version>/`・各種ドキュメントの確定コミットを `main` へマージ・プッシュし、GitHub Actions（`ci` の `CI gate`、および PR 時の `--check-git-diff origin/main`）がすべて緑（Success）であることを確認します。（GitHub セキュリティ設定項目は [`v0.0.1 RELEASE_CHECKLIST.ja.md`](../release/v0.0.1/RELEASE_CHECKLIST.ja.md)、対象版のリリースゲート判定は対象版チェックリストを確認してください。）
2. **一致する注釈付きタグを作成してプッシュ**:
   ```bash
   git checkout main
   git pull --ff-only
   VERSION="$(python3 -c 'import json; print(json.load(open("data/app-info.json", encoding="utf-8-sig"))["version"])')"
   git tag -a "v${VERSION}" -m "Release v${VERSION}"
   git push origin "v${VERSION}"
   ```
3. **Actions の完走確認**: GitHub 上の **Actions -> release** ワークフローを開き、`verify / CI gate` の合格と、`build-and-release` ジョブの全ステップ（タグ整合性検査、生成メタデータの反映漏れ検査、クリーン配布 ZIP 生成、SBOM＆チェックサム生成、GitHub Release 公開）が成功したことを確認します。
4. **リリースノート編集と Latest 設定確認**: GitHub の **Releases -> `v<version>` -> Edit release** を開き、第 6 節のテンプレートに従ってリリースノートを整えた上で、**「Set as a pre-release」と「Save draft」が OFF**、**「Set as the latest release」が ON** になっていることを確認して **Update release** を保存します。

### 手動ビルド・手動アップロード手順（フォールバック）

GitHub Actions 以外の環境から同等成果物を手作業で生成して GitHub Releases 画面（または `gh release create`）へアップロードする場合は、以下のコマンドで全 5 ファイルを生成・照合します:

```bash
VERSION="$(python3 -c 'import json; print(json.load(open("data/app-info.json", encoding="utf-8-sig"))["version"])')"
ARCHIVE="SectorTail-v${VERSION}.zip"
PY_SBOM="SectorTail-v${VERSION}.python.sbom.cdx.json"
NODE_SBOM="SectorTail-v${VERSION}.node.sbom.cdx.json"

mkdir -p dist
PYTHONPATH=backend .venv/bin/python - <<PY
import pathlib
from services.update_archive import build_release_archive
root = pathlib.Path(".").resolve()
_, digest = build_release_archive(root, root / "dist" / "${ARCHIVE}", "${VERSION}")
(root / "dist" / "${ARCHIVE}.sha256").write_text(f"{digest}  ${ARCHIVE}\n", encoding="utf-8")
PY

python3 -m venv /tmp/prod-sbom-venv
/tmp/prod-sbom-venv/bin/pip install --upgrade pip
/tmp/prod-sbom-venv/bin/pip install -r backend/requirements.txt cyclonedx-bom
/tmp/prod-sbom-venv/bin/cyclonedx-py environment /tmp/prod-sbom-venv --pyproject pyproject.toml --of JSON --sv 1.6 --validate -o "dist/${PY_SBOM}"
rm -rf /tmp/prod-sbom-venv

(cd frontend && npm run sbom > "../dist/${NODE_SBOM}")
(cd dist && sha256sum "${ARCHIVE}" "${PY_SBOM}" "${NODE_SBOM}" > SHA256SUMS.txt && sha256sum -c SHA256SUMS.txt && sha256sum -c "${ARCHIVE}.sha256")
```

### タグおよび公開済みアセットの不変性ルール

- **公開前に `release.yml` が失敗した場合**: `main` を直接修正せず、以下の手順（GitHub Desktop ＋ Git CLI）で安全に修正・再タグ発行してください:
  1. `dev` ブランチで修正とクリーン環境チェックを完了し、GitHub Desktop で **Commit to dev** → **Push origin** を実行する。
  2. `base: main` ← `compare: dev` の Pull Request を作成し、`Backend (ubuntu-latest, Python 3.12)` を含む全 CI チェック通過を確認してから **Merge pull request** する（`dev` は削除しない）。
  3. リモートおよびローカルの失敗済みタグを削除する（`git push origin --delete vX.Y.Z && git tag -d vX.Y.Z`）。
  4. GitHub Desktop で **Current branch** を `main` に切り替え、**Fetch origin** → **Pull origin** 後に **History** の最新マージコミットを右クリック → **Create Tag...**（`vX.Y.Z`）を実行して **Push origin** し、完了後すぐ `dev` に戻す。
- **一度一般公開したリリースについて**: すでに公開されたアセットや `SHA256SUMS.txt` を無言で差し替えないでください（運用者の検証ハッシュ不整合を防ぐため）。修正が必要な場合は必ず新しいパッチバージョン（`vX.Y.(Z+1)`）として発行します。

---

## 5. リリースアセット (Assets) 仕様と追加要否の判断基準

通常リリースにおいて **手動で別のファイルを Asset へ追加する必要はありません**。[`.github/workflows/release.yml`](../../.github/workflows/release.yml) が以下の 5 ファイルを自動ビルド・検証・添付します:

| アセットファイル名 | 用途・内容 | アプリ内アップデータでの扱い | 自動生成 |
|---|---|---|---|
| `SectorTail-v<version>.zip` | `build_release_archive` が生成する本番配布アーカイブ（実行コード・設定・ライセンス・運用文書を含み、テスト・`AGENTS*.md`・`DESIGN*.md`・`docs/release/`・`docs/assets/screenshots/`・生成 `sw*.js*` を除外） | オンライン更新時の最優先ダウンロード対象、および手動 ZIP 更新の投入ファイル | はい (`release.yml`) |
| `SectorTail-v<version>.zip.sha256` | 配布アーカイブ単体の GNU `sha256sum` 形式チェックサム（`<64桁Hex>  SectorTail-v<version>.zip`） | オンライン更新時に最優先で取得・定数時間検証される整合性証明 | はい (`release.yml`) |
| `SHA256SUMS.txt` | `.zip` および 2 種の SBOM JSON をまとめた SHA-256 マニフェスト | `.zip.sha256` 不在時のフォールバック検証、および利用者の一括検証用 | はい (`release.yml`) |
| `SectorTail-v<version>.python.sbom.cdx.json` | クリーンな `backend/requirements.txt` 本番環境から出力した CycloneDX 1.6 JSON 形式 SBOM | サプライチェーン監査・セキュリティ確認用 | はい (`release.yml`) |
| `SectorTail-v<version>.node.sbom.cdx.json` | `frontend/package-lock.json` から出力した CycloneDX 1.6 JSON 形式 SBOM | サプライチェーン監査・セキュリティ確認用 | はい (`release.yml`) |

> [!NOTE]
> **GitHub 自動生成ソースコードアーカイブについて**: GitHub Releases 画面には `Source code (zip)` と `Source code (tar.gz)` が自動表示されますが、これらはリポジトリ全体の生スナップショットであり、`SectorTail-v<version>.zip` と `.sha256` が揃っている場合はアップデータから参照されません。

### 追加アセットを添付する場合の禁止事項と基準

将来的に署名ファイルや補助ファイルを Asset へ追加する場合は、以下の境界を厳守してください:
- **2 つ目の `.zip` ファイルを絶対に追加しない**: `_select_release_assets` は優先ファイル名に一致しない場合に任意の `.zip` をフォールバック探索するため、別の `.zip` を同梱すると誤選択の恐れがあります。
- **GPG / Cosign 署名を追加する場合（任意）**: `.asc` / `.sig` / `.bundle` 等の分離署名ファイルとして追加し、既存の `SectorTail-v<version>.zip` や `.sha256` のファイル名・内容を変更しないでください。
- **Docker イメージについて**: コンテナ運用では `Dockerfile` からのローカルビルド（`docker compose up -d --build`）または OCI レジストリ（GHCR / Docker Hub）からの `pull` を前提としており、Docker イメージの `.tar` エクスポートを GitHub Release アセットに添付しません。

---

## 6. リリースノートの書き方

`.github/workflows/release.yml` は `generate_release_notes: true` で PR・コミット差分の下書きを生成します。公開仕上げとして、[`CHANGELOG.ja.md`](../../CHANGELOG.ja.md) および [`CHANGELOG.md`](../../CHANGELOG.md) の内容を基に以下の要領で編集します。

### アプリ内アップデータ (`/admin/update`) での描画ルール

SectorTail は GitHub Release の本文（`body`）を管理画面内の [`ReleaseNotesBox.tsx`](../../frontend/src/components/admin/update/ReleaseNotesBox.tsx) で直接レンダリングします（XSS 防止のため `dangerouslySetInnerHTML` や生 HTML タグ展開を行いません）:
- **きれいに表示される記法**: 見出し（`#`〜`####`）、フラットな箇条書き（`- ` / `* ` / `+ `）、区切り線（`---`）、コードブロック（` ``` `）、太字（`**強調**`）、インラインコード（`` `code` ``）、HTTPS リンク（`[文言](https://...)`）。
- **リリースノート本文で避けるべき記法**: Markdown テーブル（`| 列 |`）、生 HTML タグ（`<details>`, `<br>`, `<p>`）、画像埋め込み（`![alt](url)`）、入れ子リスト、番号付きリスト（`1.`）はアプリ内表示では装飾されない生テキストとして表示されます。見出しとフラットな箇条書き中心の簡潔な構成にしてください。

### コピー＆ペースト用リリースノートテンプレート

````markdown
## SectorTail v0.0.1

### 主な変更点 (Highlights)
- **機能・修正サマリー**: 利用者視点での新機能や主な改善点を簡潔に記載します。
- **セキュリティ・運用上の変更**: 権限・認証・暗号化・設定変更に伴う重要事項を記載します。
- **不具合修正**: 解消された主な事象を簡潔に記載します。

### アップデート・ロールバックに関する注意点
- **ネイティブ環境 (`/admin/update`)**: オンライン更新時は `SectorTail-v0.0.1.zip.sha256` の検証後にコード・DB を退避し、スーパーバイザー下で自動再起動します。
- **オフライン手動 ZIP 更新**: `SectorTail-v0.0.1.zip` と `SectorTail-v0.0.1.zip.sha256` を取得・検証した上で `/admin/update` からアップロードしてください。
- **Docker Compose**: ホスト側で `git pull --ff-only && docker compose up -d --build` を実行してください。
- **互換性・事前準備メモ**: 新規 `.env` 環境変数、Python/Node 要件変更、閉域環境での依存パッケージ追加有無があれば明記します。

### チェックサム検証と配布ファイル
```bash
sha256sum -c SectorTail-v0.0.1.zip.sha256
sha256sum -c SHA256SUMS.txt
```
- **関連ガイド**: [更新とロールバック (日本語)](https://github.com/sectorsky/SectorTail/blob/main/docs/ja/updating-and-rollback.md) | [Updating & Rollback (English)](https://github.com/sectorsky/SectorTail/blob/main/docs/en/updating-and-rollback.md)
````

---

## 7. リリース公開後の確認事項と障害時対応

リリース公開直後に必ず以下を確認してください:

1. **未ログイン環境での公開ページ最終確認（シークレットブラウザ）**: GitHub リポジトリトップおよび Releases ページを開き、`README.md` / `README.ja.md` の画像・Mermaid 図・スマートフォン幅での表視認性、全 5 アセットのダウンロードリンク、**Latest** ラベルが正しく表示されていることを確認します。
2. **配布物チェックサムの実機検証**:
   ```bash
   sha256sum -c SectorTail-v<version>.zip.sha256
   sha256sum -c SHA256SUMS.txt
   ```
3. **実機からのオンライン更新疎通確認 (`/admin/update`)**: 検証用ネイティブ環境で管理画面 `/admin/update` の **更新確認** を実行し、以下を確認します:
   - `release_published: true` となり、最新バージョンおよびリリースノート（`ReleaseNotesBox` 崩れなし）が表示されること。
   - `download_url`（`SectorTail-v<version>.zip`）と `checksum_url`（`SectorTail-v<version>.zip.sha256`）が正しく解決されること。
   - 実際に更新適用および `rollback.sh` / `rollback.bat` のスナップショット退避・再起動フローが期待どおり動作すること。
4. **公開後に重大な不具合が見つかった場合の対応**:
   - 当該リリースの **Latest** 指定を外す（またはプレリリース扱い・警告注記を追加）ことで自動更新の展開を止めます。
   - すでに更新した利用者へは [`updating-and-rollback.md`](updating-and-rollback.md) の `/admin/update` スナップショット復元または `bash rollback.sh` / `rollback.bat` によるオフライン復旧を案内します。
   - 修正を施した上で、第 2 節〜第 6 節の手順どおり新しいパッチリリース（`vX.Y.(Z+1)`）を発行してください。
