'use client'

/**
 * DynamicManifest — PWA マニフェスト動的切替コンポーネント
 *
 * [今回追加: PWA manifest の i18n 対応]
 *
 * 背景:
 *   - `manifest.json` は静的ファイルのため、ブラウザがページ読み込み時に
 *     一度だけフェッチする。name / description を日本語・英語で出し分ける
 *     仕組みが従来は無かった (常に英語固定)。
 *   - 本コンポーネントは、I18nContext が確定した表示言語
 *     (localStorage `sector-tail-lang` → ブラウザ言語の優先順位と同じ) に
 *     応じて、静的 `manifest.json` を fetch し、name / description /
 *     short_name / lang だけを言語辞書 (`data/lang/*.json` の
 *     `pwa.manifest_*` キー) で上書きした JSON を Blob URL 化して
 *     `<link rel="manifest">` を差し替える。
 *
 * 仕組み:
 *   1. layout.tsx (サーバ) が出力する `<link rel="manifest"
 *      href="/manifest.json">` がフォールバックとして常に存在する。
 *   2. 本コンポーネントの useEffect で辞書確定後に Blob URL を生成し、
 *      同じ link 要素の href を書き換える。
 *   3. アンマウント時 / 言語再切替時は前の Blob URL を revokeObjectURL で
 *      解放し、メモリリークを防ぐ。
 *
 * document.title の同期について:
 *   - React は子コンポーネントの effect を親より先に実行する。
 *     本コンポーネントは I18nProvider の「子」に配置されるため、
 *     useServerPageTitle (ページ側 = 孫) の effect が先に走る。
 *   - 初回マウント時: ページ側が先に「ページ名 | Sector-Tail」を設定する
 *     場合があるため、ここでは「現在のタイトルが静的既定値のまま」の
 *     場合のみ既定タイトルで上書きする (サーバー個別タイトルを潰さない)。
 *   - 言語切替時: ページ側の useServerPageTitle も同じ `t` 変更で
 *     再実行され最終的に正しいタイトルになるが、effect 順は孫→子のため
 *     本コンポーネントが最後に走る。その場合も現在タイトルが
 *     「旧言語の既定タイトル」と一致する時だけ更新し、
 *     ページ個別タイトル (旧言語の page 部分を含む) は触らない。
 *     ページ側の再レンダリングで新言語タイトルに更新される。
 *
 * [今回修正 ② PWA ヘッダー色のテーマ追従]
 *   - 静的 manifest.json の theme_color / background_color は固定値
 *     (theme_color=#2B2D42 系) のため、アプリ側テーマとズレていた。
 *   - Blob URL 版 manifest の生成時に、現在のページ背景色
 *     (CSS 変数 --color-bg) を theme_color / background_color に埋め込む。
 *   - さらに 'theme-change' CustomEvent (Header.tsx が dispatch) を監視し、
 *     テーマ切替のたびに manifest を再生成して link href を差し替えることで、
 *     PWA ヘッダー色がダーク/ライトモードにリアルタイム追従し、
 *     ページ背景との継ぎ目が見えない見た目になる。
 *   - HEX リテラルは持たず getComputedStyle で @theme トークンを参照する
 *     (scripts/check_design.py の HEX 直書き禁止に適合)。
 *
 * 互換性メモ:
 *   - Chrome / Edge / Safari は link href の差替えで manifest を再取得する。
 *   - 「既にインストール済み」の PWA は OS 側にキャッシュされた manifest が
 *     残るため、変更は次回更新タイミングで反映される (OS の仕様)。
 *   - i18n 辞書に pwa.* キーが存在しないカスタム言語では、
 *     静的 manifest.json の値がそのまま使われる (フォールバック安全)。
 *   - fetch / Blob / URL.createObjectURL は Windows / Ubuntu / Termux の
 *     全対応ブラウザで利用可能な標準 API のみ使用 (Node 側の処理は無し)。
 */
import { useEffect, useRef } from 'react'

import { useI18n } from '@/contexts/I18nContext'
import { langToBcp47 } from '@/lib/utils'
import { appInfo } from '@/lib/appInfo'

const STATIC_MANIFEST_URL = '/manifest.json'

/** layout.tsx の metadata.title と同一値 (SSR 直後の静的タイトル) */
const STATIC_DEFAULT_TITLE = `${appInfo.name} | Minecraft Server Manager`

export default function DynamicManifest() {
  const { t, lang, isReady } = useI18n()
  // 直近の言語の既定タイトルを保持し、言語切替時の「上書きしてよいか」
  // 判定に使う (現在タイトルが旧既定と一致 = まだページ側未設定の証拠)。
  const lastDefaultTitleRef = useRef<string>(STATIC_DEFAULT_TITLE)

  // ── document.title の言語同期 ──────────────────────────────
  useEffect(() => {
    if (!isReady) return
    const title = t('pwa.document_title')
    if (title === 'pwa.document_title') return // キー未定義言語は静的維持

    const current = document.title
    const prevDefault = lastDefaultTitleRef.current
    // 現在のタイトルが「静的既定値」または「直前言語の既定値」のままなら
    // ページ固有タイトルではないと判断して更新する。
    if (current === STATIC_DEFAULT_TITLE || current === prevDefault) {
      document.title = title
    }
    lastDefaultTitleRef.current = title
  }, [isReady, lang, t])

  // ── manifest の Blob URL 差し替え ─────────────────────────
  useEffect(() => {
    if (!isReady) return

    const link = document.querySelector<HTMLLinkElement>('link[rel="manifest"]')
    if (!link) return

    // i18n キーが無い言語では t() がキー文字列をそのまま返すため、
    // その場合は静的 manifest (英語既定) を維持する。
    const name = t('pwa.manifest_name')
    const description = t('pwa.manifest_description')
    const shortName = t('pwa.manifest_short_name')
    if (name === 'pwa.manifest_name') return

    let objectUrl: string | null = null
    let cancelled = false
    let baseCache: Record<string, any> | null = null

    // [今回修正 ②] 現在のページ背景色 (--color-bg) を manifest の
    //   theme_color / background_color に反映して Blob URL を再生成する。
    //   テーマ切替 (theme-change) のたびに呼ばれ、PWA ヘッダー色が
    //   リアルタイムに追従する。
    const build = async () => {
      try {
        if (!baseCache) {
          const res = await fetch(STATIC_MANIFEST_URL, { cache: 'no-store' })
          if (!res.ok) return
          baseCache = await res.json()
        }
        if (cancelled || !baseCache) return
        const base = baseCache

        const localized: Record<string, any> = {
          ...base,
          name,
          short_name:
            shortName !== 'pwa.manifest_short_name' ? shortName : base.short_name,
          description:
            description !== 'pwa.manifest_description'
              ? description
              : base.description,
          lang: langToBcp47(lang),
          orientation: 'any',
        }

        // [②] PWA ヘッダー色 = 現在のページ背景色 (--color-bg)。
        //   HEX 直書きを避けるため computed style から読む。
        const bg = getComputedStyle(document.documentElement)
          .getPropertyValue('--color-bg')
          .trim()
        if (bg) {
          localized.theme_color = bg
          localized.background_color = bg
        }

        const blob = new Blob([JSON.stringify(localized)], {
          type: 'application/manifest+json',
        })
        const nextUrl = URL.createObjectURL(blob)
        if (objectUrl) URL.revokeObjectURL(objectUrl)
        objectUrl = nextUrl
        link.href = nextUrl
      } catch {
        // 失敗時は静的 manifest のまま (フォールバック安全)
      }
    }

    void build()

    // [②] テーマ切替で manifest を再生成し、ヘッダー色にリアルタイム追従する。
    const onTheme = () => { void build() }
    window.addEventListener('theme-change', onTheme)

    return () => {
      cancelled = true
      window.removeEventListener('theme-change', onTheme)
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl)
        link.href = STATIC_MANIFEST_URL
      }
    }
  }, [isReady, lang, t])

  return null
}
