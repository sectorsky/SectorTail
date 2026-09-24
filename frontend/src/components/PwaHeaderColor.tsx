'use client'
/**
 * PwaHeaderColor — PWA ヘッダー (テーマカラー) のテーマ追従コンポーネント
 *
 * [② PWA ヘッダー色がテーマに追従しない問題の修正]
 *   旧実装は I18nContext の isReady (辞書フェッチ完了) を待ってからしか
 *   theme-color を上書きしなかったため、PWA 起動直後は静的 manifest /
 *   media 付き theme-color (OS テーマ基準) のままとなり、アプリ側テーマと
 *   ページ背景が繋がらなかった。
 *   [今回修正] テーマカラーは言語辞書に一切依存しないため isReady を待たず
 *   マウント直後に即時適用する方式に変更した。初期描画でまだ <html class>
 *   が未確定の場合も、後続の MutationObserver (Header.tsx の useEffect が
 *   dark クラスを付与するタイミング) で自動的に再適用されるため、
 *   常に最新のページ背景色に追従する。
 *
 * 本コンポーネントは現在のテーマ (light/dark) に応じて、
 *   `<meta name="theme-color">` を「現在のページ背景色 (--color-bg)」で
 *   動的に上書きし、PWA のウィンドウヘッダーとページ背景を同色にして
 *   「継ぎ目が分からない」見た目にする。
 *
 * 仕組み:
 *   1. layout.tsx の Viewport API が media 付き theme-color
 *      (light: #F8FBFF / dark: #2B2D42) を SSR で出力する (これは維持)。
 *   2. 本コンポーネントはクライアント側で `getComputedStyle` から
 *      CSS 変数 `--color-bg` (ライト=#F8FBFF / ダーク=#2B2D42) を読み、
 *      末尾に単一の上書き用 theme-color meta を追加/更新する。
 *      ブラウザは DOM 上「後に出る」theme-color を優先するため、
 *      media 不一致や OS テーマ未追従時でも確実にアプリ側テーマが反映される。
 *   3. テーマ切替は `theme-change` CustomEvent (Header.tsx が dispatch)、
 *      `prefers-color-scheme` の change、および `<html class>` の
 *      MutationObserver で捕捉し、都度最新の背景色で更新する。
 *
 * HEX 直書き回避:
 *   デザインチェック (scripts/check_design.py) が frontend/src 内の
 *   HEX 直書きを禁止するため、本ファイルは HEX リテラルを持たず、
 *   必ず `getComputedStyle` で @theme トークン (--color-bg) を参照する。
 *   これにより DESIGN.md の単一ソース化も維持される。
 *
 * 互換性:
 *   getComputedStyle / MutationObserver / matchMedia / CustomEvent は
 *   すべてブラウザ標準 API で、Windows / Ubuntu / Termux の各ブラウザで
 *   利用可能。Node 側の処理は含まない。
 */
import { useEffect } from 'react'

/** 現在のページ背景色 (--color-bg) を computed style から読む。 */
export function readPageBg(): string {
  if (typeof window === 'undefined') return ''
  return getComputedStyle(document.documentElement)
    .getPropertyValue('--color-bg')
    .trim()
}

export default function PwaHeaderColor() {
  // [今回修正 ②] isReady (言語辞書のフェッチ完了) を待たずに即時適用する。
  //   テーマカラーは言語に依存しないため、待つ理由がなく、待つことで
  //   PWA 起動直後のヘッダー色がテーマとズレる原因になっていた。
  useEffect(() => {

    const apply = () => {
      const color = readPageBg()
      if (!color) return
      // 末尾に単一の上書き用 meta を追加/更新 (後勝ちで確実に反映)。
      let meta = document.head.querySelector<HTMLMetaElement>(
        'meta[name="theme-color"][data-sector-tail="dynamic"]',
      )
      if (!meta) {
        meta = document.createElement('meta')
        meta.setAttribute('name', 'theme-color')
        meta.setAttribute('data-sector-tail', 'dynamic')
        document.head.appendChild(meta)
      }
      meta.setAttribute('content', color)
    }

    apply()

    // Header.tsx のテーマ切替イベント
    const onTheme = () => apply()
    window.addEventListener('theme-change', onTheme)

    // OS テーマ変化
    const mq = window.matchMedia('(prefers-color-scheme: dark)')
    const onMq = () => apply()
    mq.addEventListener?.('change', onMq)

    // 他経路での <html class> 変更 (テーマ切替) も捕捉
    const mo = new MutationObserver(apply)
    mo.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ['class'],
    })

    return () => {
      window.removeEventListener('theme-change', onTheme)
      mq.removeEventListener?.('change', onMq)
      mo.disconnect()
    }
  }, [])

  return null
}
