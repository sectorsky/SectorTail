# SectorTail フロントエンド開発ガイド (`frontend/AGENTS.ja.md`)

> **Language / 言語**: [English](AGENTS.md) | **日本語**

**適用範囲**: `frontend/` 配下の全モジュール。  
**適用優先順位**: ルート直下の [AGENTS.ja.md](../AGENTS.ja.md)（[English](../AGENTS.md)）と矛盾が生じる場合は、常にルート側が最優先されます。

---

## 1. デザインシステム・コンポーネント制約

- **デザインの正本**: UI コードを編集する前に必ず [DESIGN.ja.md](../DESIGN.ja.md) と [frontend/src/app/globals.css](../frontend/src/app/globals.css) を確認してください。
- **色直書き・フラットデザインの禁止**:
  - 外部ブランド固定色（Minecraft / Discord）以外の生 HEX や任意色クラス（`bg-[#...]` 等）は禁止です（[scripts/check_design.py](../scripts/check_design.py)）。`@theme` トークン（`bg-pastel-blue`, `dark:bg-dream-surface`, `text-dream-neon-pink` 等）と共通クラス（`.card-puffy`, `.btn-puffy*`）のみを使用します。
  - 常に `dark:` バリアントを併記し、`rounded-xl` 以上＋影を維持し、Disabled は `opacity` 減色で表現し、モーダルは標準アニメーション（`bg-black/40 backdrop-blur-sm` ＋ `.card-puffy` ＋ Framer Motion スプリング）を踏襲します。
- **ローディング表示・ファイル分割上限**:
  - 読み込み表現には `LoadingSpinner` または `.loading-dot` を使用します（`animate-bounce` とインライン `animationDelay` の併用禁止）。
  - 1 ファイルが 300 行を超える場合は、状態管理を `frontend/src/hooks/` 配下のカスタムフックへ分割します。

---

## 2. i18n・ロギング・セキュリティ規約

- **日英 i18n 同期**: UI テキストをハードコードせず `data/lang/en_US.json` と `data/lang/ja_JP.json` の両方へ同一キーを追加して `t('key')` で参照し、`frontend/src/contexts/i18nFallbacks.ts` も同期した上で `python3 scripts/check_i18n.py` をパスさせます。
- **ロガー利用**: アプリケーション内で直接 `console.*` を呼び出さず `@/lib/logger` を使用します。想定される 404（未設定アイコン等）には `suppressErrorStatuses: [404]` や `skipErrorLog: true` を指定します。
- **認証・キャッシュ・PWA**:
  - [frontend/src/lib/api.ts](../frontend/src/lib/api.ts) の `withCredentials: true` および `X-CSRF-Token` / `X-Reauth-Token` 付与機構を維持します。`NEXT_PUBLIC_*` に機密値を含めることは厳禁です。
  - [next.config.js](next.config.js) の `Cache-Control: no-store, must-revalidate` を維持し、Service Worker 管理は `@serwist/next`（`src/app/sw.ts`）に統一して手動 `navigator.serviceWorker.register` を行いません。

---

## 3. メタデータ・互換性・ライセンス・検証コマンド

- `frontend/package.json` や `frontend/src/lib/appInfo.generated.json` を直接手編集せず、必ず `node frontend/scripts/sync-app-info.js` を経由して同期します。
- すべての `dependencies` / `devDependencies` は CI マトリックスの Node.js **20.18** / **22** および Docker ビルド環境（`node:20-bookworm-slim`）の `engines` 要件に適合させ、CommonJS 設定ファイルから ESM 専用パッケージ（`next.config.js` の `@serwist/next` 等）を読み込む場合は `async` 設定ファクトリと動的 `import()` を使用します。
- `frontend/package.json` を変更した場合は、`npm 10`（`Node 20.18` / `22`）およびホスト環境双方で `npm ci` が通る `package-lock.json` を生成・検証し、`npm run licenses`・`node scripts/validate-licenses.js`・`npm audit --audit-level=high`（High/Critical 脆弱性 0 件）・`npm run sbom` を実行してください。UI 変更時は `python3 ../scripts/check_design.py` も実行します。

```bash
# frontend/ ディレクトリから実行
npm ci
npm audit --audit-level=high
npm run sync-app-info
npx tsc --noEmit
npm run lint
npm run test:unit
npm run build
npm run sbom > /dev/null
node scripts/validate-licenses.js
# 任意の E2E スモークテスト:
npm run test:e2e
```
