# SectorTail Frontend Engineering Guide (`frontend/AGENTS.md`)

> **Language / 言語**: **English** | [日本語](AGENTS.ja.md)

**Scope**: Files under `frontend/`.  
**Precedence**: Repository root [AGENTS.md](../AGENTS.md) ([日本語](../AGENTS.ja.md)) always takes precedence if any rule here conflicts.

---

## 1. Design System & Component Constraints

- **Token Source of Truth**: Read [DESIGN.md](../DESIGN.md) and [frontend/src/app/globals.css](../frontend/src/app/globals.css) before writing UI code.
- **No Raw Colors or Flat Elements**:
  - Never hardcode arbitrary colors (`bg-[#...]`, inline hex strings) unless explicitly justified for external brand/Minecraft colors per [scripts/check_design.py](../scripts/check_design.py). Use Tailwind `@theme` tokens (`bg-pastel-blue`, `dark:bg-dream-surface`, `text-dream-neon-pink`) and utility classes (`.card-puffy`, `.btn-puffy*`).
  - Always include `dark:` variants, keep corners rounded (`rounded-xl`+) with elevation, indicate disabled states via `opacity`, and follow standard modal motion (`bg-black/40 backdrop-blur-sm` + `.card-puffy` + Framer Motion spring).
- **Loading & File Size Limits**:
  - Always use `LoadingSpinner` or `.loading-dot` (never pair `animate-bounce` with inline `animationDelay`).
  - Keep component files concise (<= 300 lines) by separating logic into custom hooks under `frontend/src/hooks/`.

---

## 2. i18n, Logging & Security Rules

- **Bilingual UI Dictionary**: Never hardcode user-visible labels; add identical keys to both `data/lang/en_US.json` and `data/lang/ja_JP.json`, use `t('key')`, keep `frontend/src/contexts/i18nFallbacks.ts` synchronized, and run `python3 scripts/check_i18n.py`.
- **Logger Usage**: Always log via `@/lib/logger` (`debug`, `info`, `warn`, `error`, `fatal`), never direct `console.*` calls in application components. Suppress expected 404 checks using `suppressErrorStatuses: [404]` or `skipErrorLog: true`.
- **Auth, Cache & PWA**:
  - Keep `withCredentials: true` and automatic `X-CSRF-Token` / `X-Reauth-Token` attachment via [frontend/src/lib/api.ts](../frontend/src/lib/api.ts). Never store session secrets inside `NEXT_PUBLIC_*` variables.
  - Keep Next.js 16 `Cache-Control: no-store, must-revalidate` configured in [next.config.js](next.config.js), and manage service worker generation solely through `@serwist/next` (`src/app/sw.ts`) without manual `navigator.serviceWorker.register` calls.

---

## 3. Metadata, Compatibility, Licensing & Verification Commands

- Sync application metadata via `node frontend/scripts/sync-app-info.js` instead of editing `frontend/package.json` or `frontend/src/lib/appInfo.generated.json` directly.
- Ensure all `dependencies` and `devDependencies` remain compatible with the supported Node.js **20.18** / **22** CI matrix and Docker **`node:20-bookworm-slim`** builder (`engines` check), and load ESM-only packages inside CommonJS config files (e.g., `@serwist/next` in `next.config.js`) via an `async` config factory using dynamic `import()`.
- Whenever modifying `frontend/package.json`, regenerate `package-lock.json` reproducibly across `npm 10` (`Node 20.18` / `22`) and host `npm`, update license data (`npm run licenses`), verify GPL-3.0-or-later compatibility with `node scripts/validate-licenses.js`, check `npm ci` + `npm audit --audit-level=high` (0 high/critical vulnerabilities) + `npm run sbom`, and run `python3 ../scripts/check_design.py` after UI changes.

```bash
# Run from frontend/
npm ci
npm audit --audit-level=high
npm run sync-app-info
npx tsc --noEmit
npm run lint
npm run test:unit
npm run build
npm run sbom > /dev/null
node scripts/validate-licenses.js
# Optional E2E smoke test:
npm run test:e2e
```
