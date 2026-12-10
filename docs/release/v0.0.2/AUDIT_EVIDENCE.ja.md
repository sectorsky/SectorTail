# SectorTail v0.0.2 リリース監査・検証エビデンス記録

**Language / 言語**: [English](AUDIT_EVIDENCE.md) | **日本語**

**v0.0.2 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査報告](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 監査対象と完全性保証

- **対象ブランチ状態**: `dev`（比較ベース `origin/main` の `v0.0.1` → `v0.0.2` リリース準備状態）。
- **記録方針**: 以下に示す合格件数・数値はすべて `0.0.2` 作業ツリーに対する実コマンド実行結果から直接観測した値であり、実ホスト特権や GitHub 公開基盤を必要とする項目は推測せず `[Unverified]` として明記します。

---

## 2. 実測検証エビデンス一覧 (`[Verified]`)

| 検査項目 / スイート | 実行コマンド | 実測結果 |
|---|---|---|
| **SSOT メタデータ同期** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0` — 全 9 対象が `data/app-info.json` と完全一致（`version=0.0.2`, `GPL-3.0-or-later`） |
| **Backend Ruff Lint** | `ruff check backend scripts` | Exit `0` — `All checks passed!` |
| **Backend Pytest 全件** | `.venv/bin/python -m pytest -W default backend/tests` ＆ クリーン環境 Python `3.12.16` | Exit `0` — `.venv`（Python `3.15`）およびクリーン環境 `3.12.16`（`736 passed, 6 warnings in 84.02s`）の双方で全件合格（[`test_ubuntu_systemd_service.py`](../../../backend/tests/test_ubuntu_systemd_service.py) 8 件・[`test_dashboard.py`](../../../backend/tests/test_dashboard.py) 6 件を含む） |
| **Python 依存脆弱性監査** | `uvx pip-audit --cache-dir /tmp/pip-audit-cache -r backend/requirements.txt --progress-spinner=off`（`requirements-termux.txt` 含む） | Exit `0` — 両ファイルとも `No known vulnerabilities found` |
| **設定・コメント規約検査** | `python3 scripts/check_config.py && python3 scripts/check_comments.py --strict` | Exit `0` — `check_config` 合格、`check_comments` は `806` ファイルを検査し違反ゼロ |
| **SPDX・i18n・UI デザイン** | `python3 scripts/check_spdx.py && python3 scripts/check_i18n.py && python3 scripts/check_design.py` | Exit `0` — `check_spdx` `829` ファイル、`check_i18n` `6424`/`6424` キー（フォールバック `1184` 対・未定義 0）、`check_design` 合格 |
| **日英対訳・PR 差分同期** | `python3 scripts/check_docs_sync.py --strict --require-full-tree` ＋ `origin/main` 比較差分検査 | Exit `0` — 全 `45` ペア（`v0.0.1` `12` ＋ `v0.0.2` `6` ＋ 常設/運用 `27`）構造・リンク不備 0、PR 片側差分 0（`ci.yml`・`AGENTS`・`release-guide.md` の Python `3.12` 対策含む） |
| **Shell 構文・Compose** | `bash -n install-ubuntu-service.sh start-ubuntu-prod.sh setup-ubuntu.sh rollback.sh && docker compose config --quiet` | Exit `0` |
| **Frontend 検証一式** | `cd frontend && npm ci && npm audit --audit-level=high && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null` | Exit `0` — `607` パッケージ、High/Critical CVE ゼロ（low 1 件）、Vitest `13` ファイル / `35` テスト合格（`2.22s`）、Next.js `16.4.6` ビルド成功、ライセンス `0 error(s) / 0 warning(s)` |
| **配布 ZIP ドライラン** | `services.update_archive.build_release_archive(..., "0.0.2")` | Exit `0` — `SectorTail-v0.0.2.zip`（`830` ファイル、ルート `SectorTail-v0.0.2/`、`backend/tests/`・`docs/release/`・旧 2 ユニット雛形の非収録を確認） |

---

## 3. 実機・外部基盤制約に伴う未検証項目 (`[Unverified]`)

- `[Unverified: Ubuntu 実機 PID 1 systemd 環境での sudo bash install-ubuntu-service.sh 実行と sectortail.service 起動疎通, reason: 本ワークスペースでは root sudo によるホスト systemd 登録を実行しないため, how to verify: Ubuntu 22.04/24.04 実機で 'sudo bash install-ubuntu-service.sh' を実行し 'sudo systemctl status sectortail.service' と 'sudo journalctl -u sectortail.service -n 50' を確認する]`
- `[Unverified: v0.0.2 作業ツリー状態での docker build -t sectortail:ci-test . および Playwright E2E (npm run test:e2e), reason: PR 後の GitHub Actions CI 実行へ委ねるため本ターンでは省略, how to verify: PR 送信後の CI 結果、またはローカルで docker build / npm run test:e2e を実行する]`
- `[Unverified: Windows 実機 CI 通過および v0.0.2 タグ発行による GitHub Actions release.yml 5 アセット自動生成, reason: GitHub Desktop / Web 画面からの push・PR マージ・タグ発行操作はメンテナ実施のため, how to verify: dev プッシュ〜PR マージ〜v0.0.2 タグプッシュ後に GitHub Actions 結果を確認する]`
