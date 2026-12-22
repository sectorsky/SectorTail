# SectorTail Frontend Engineering Guide (`frontend/AGENTS.md`)

> **Language / 言語**: **English** | [日本語](AGENTS.ja.md)

**Scope**: Files under `frontend/`.  
**Precedence**: Repository root [AGENTS.md](../AGENTS.md) ([日本語](../AGENTS.ja.md)) always takes precedence if any rule here conflicts.

---

## 1. UI Design & Component Constraints

- **Token Source of Truth**: Read [DESIGN.md](../DESIGN.md) and [frontend/src/app/globals.css](../frontend/src/app/globals.css) before writing UI code.
- **No Raw Colors or Flat Elements**:
  - Never hardcode arbitrary colors (`bg-[#...]`, inline hex strings) unless explicitly justified for external brand/Minecraft colors per [scripts/check_design.py](../scripts/check_design.py). Use Tailwind `@theme` tokens (`bg-pastel-blue`, `dark:bg-dream-surface`, `text-dream-neon-pink`) and utility classes (`.card-puffy`, `.btn-puffy*`).
  - Always include `dark:` variants, keep corners rounded (`rounded-xl`+) with elevation, indicate disabled states via `opacity`, and follow standard modal motion (`bg-black/40 backdrop-blur-sm` + `.card-puffy` + Framer Motion spring).
- **Modal, Overlay, Re-Authentication & Toast Z-Index Hierarchy**:
  - Maintain strict layering across global overlays: standard modals `z-50` < nested confirmation modals `z-[60]`–`z-[70]` < navigation/splash/priority modals (`UpdateConfirmModal`, `AboutAppModal`, `AlertRuleModal`) `z-[9999]`–`z-[10000]` < fullscreen update overlay (`UpdateRestartOverlay`) `z-[10001]` < global step-up `ReauthModal` (`document.body` Portal) `z-[10020]` < `Toaster` `zIndex: 10050`.
- **Loading & File Size Limits**:
  - Always use `LoadingSpinner` or `.loading-dot` (never pair `animate-bounce` with inline `animationDelay`).
  - Keep component files concise (<= 300 lines) by separating logic into custom hooks under `frontend/src/hooks/`. `check_design.py` enforces the limit; files already listed in its `OVERSIZED_COMPONENT_BASELINE` must not grow, and their entry must be lowered or removed when they shrink.

---

## 2. i18n, Logging & Security Rules

- **Bilingual UI Dictionary**: Never hardcode user-visible labels; add identical keys to both `data/lang/en_US.json` and `data/lang/ja_JP.json`, use `t('key')`, keep `frontend/src/contexts/i18nFallbacks.ts` synchronized, and run `python3 scripts/check_i18n.py`.
- **Logger Usage**: Always log via `@/lib/logger` (`debug`, `info`, `warn`, `error`, `fatal`), never direct `console.*` calls in application components. Suppress expected 404 checks using `suppressErrorStatuses: [404]` or `skipErrorLog: true`.
- **Auth, Realtime, Cache & PWA**:
  - Keep `withCredentials: true` and automatic `X-CSRF-Token` / `X-Reauth-Token` attachment via [frontend/src/lib/api.ts](../frontend/src/lib/api.ts), and check `isReauthCancelled(err)` in `withReauth` UI callers so user cancellation of `ReauthModal` does not emit error toasts. Never store session secrets inside `NEXT_PUBLIC_*` variables.
  - Route non-console realtime subscriptions through `RealtimeContext` (`WS /api/events/ws` with silent HTTP polling fallback; never create extra per-widget WebSockets).
  - Write unit tests matching `src/__tests__/**/*.test.{ts,tsx}` (hoisting stable `vi.mock` callbacks via `vi.hoisted(...)`).
  - Keep Next.js 16 `Cache-Control: no-store, must-revalidate` configured in [next.config.js](next.config.js), and manage service worker generation solely through `@serwist/next` (`src/app/sw.ts`) without manual `navigator.serviceWorker.register` calls.

---

## 3. Metadata, Compatibility, Licensing & Verification Commands

- Sync application metadata via `node frontend/scripts/sync-app-info.js` instead of editing `frontend/package.json` or `frontend/src/lib/appInfo.generated.json` directly.
- Ensure all `dependencies` and `devDependencies` remain compatible with the supported Node.js **20.18** / **22** CI matrix and Docker **`node:22-bookworm-slim`** builder (`engines` check), and load ESM-only packages inside CommonJS config files (e.g., `@serwist/next` in `next.config.js`) via an `async` config factory using dynamic `import()`.
- Whenever modifying `frontend/package.json` or `overrides`, keep `engines` bounds compatible with Node.js `20.18` / `22` (do not pull in `22.13+`-only majors), keep `package-lock.json` diffs minimal with `lockfileVersion: 3` (avoiding extraneous newer-npm `inBundle` entries), update license data (`npm run licenses`), verify GPL-3.0-or-later compatibility with `node scripts/validate-licenses.js` (0 errors / 0 warnings), check `npm ci` + `npm audit --audit-level=high` (0 high/critical vulnerabilities) + `npm run sbom`, and run `python3 ../scripts/check_design.py` after UI changes.
- On Windows CI runners (`windows-latest`), keep `actions/setup-node` `cache` disabled and execute strict `npm ci` with an isolated per-attempt `RUNNER_TEMP` `--cache`, `--maxsockets=4`, and clean `node_modules` retries (do not downgrade to `npm install` or pass `--force`). After running `npm run build` or `npm run licenses`, inspect `git status -s` and discard incidental rewrites such as `frontend/next-env.d.ts` or untouched `data/license/python-licenses.json`.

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
# E2E smoke test (required before pushing to dev/main, and after navigation, auth, or startup changes):
npm run test:e2e
```
