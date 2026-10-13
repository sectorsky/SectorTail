'use client'
/**
 * I18nLoadingSplash — 起動スプラッシュ画面コンポーネント
 *
 * 初回辞書フェッチ中に表示する。
 *   - ロゴアニメーション (animate-bounce)
 *   - 「読み込み中」文字 + 3 点ドット (globals.css の独自 keyframe loading-dot)
 *   - prefers-reduced-motion は globals.css 側で配慮済み
 *
 * [TSK-04] 表示文言はコンポーネント内の直書き辞書を廃止し、
 * contexts/i18nFallbacks.ts の既存フォールバックキー
 * (common.splash_loading / common.loading / common.logo_alt) を参照する。
 * 対象言語は要件どおり ja / en の 2 言語に統一 (zh/ko 等の局所辞書は削除)。
 * 辞書 API 取得前・取得失敗時でもフォールバック辞書のみで描画が完結し、
 * F-151 のウォッチドッグ機構 (8 秒で強制描画) とも競合しない。
 */
import { useState, useEffect } from 'react'
import { BUILTIN_FALLBACK_JA, BUILTIN_FALLBACK_EN } from '@/contexts/i18nFallbacks'
import { appInfo } from '@/lib/appInfo'

const LS_KEY = 'sector-tail-lang'

type SplashLang = 'ja' | 'en'

/**
 * 表示言語を解決する (ja / en のみ)。
 * 優先順位: localStorage の保存言語 → navigator.languages → ja。
 * いずれも失敗・非対応なら ja を返す (例外は握り潰して描画を継続)。
 */
function resolveSplashLang(): SplashLang {
  if (typeof navigator === 'undefined') return 'ja'
  try {
    const stored = typeof localStorage !== 'undefined'
      ? localStorage.getItem(LS_KEY)
      : null
    if (stored) {
      const prefix = stored.split('_')[0].toLowerCase()
      if (prefix === 'en') return 'en'
      if (prefix === 'ja') return 'ja'
    }
    const langs = Array.from(navigator.languages || [navigator.language || 'ja'])
    for (const nav of langs) {
      const prefix = (nav || '').split('-')[0].toLowerCase()
      if (prefix === 'en') return 'en'
      if (prefix === 'ja') return 'ja'
    }
  } catch {}
  return 'ja'
}

export default function I18nLoadingSplash() {
  const [lang, setLang] = useState<SplashLang>('ja')

  useEffect(() => {
    setLang(resolveSplashLang())
  }, [])

  // [TSK-04] フォールバック辞書の既存キーから文言を取得 (ja/en 1:1 対称)。
  const dict = lang === 'en' ? BUILTIN_FALLBACK_EN : BUILTIN_FALLBACK_JA
  const label: string = dict.common?.splash_loading || dict.common?.loading || ''
  const logoAlt: string = dict.common?.logo_alt || appInfo.name

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark">
      <div className="text-center">
        <div className="w-16 h-16 mx-auto mb-4 animate-bounce">
          <img src={appInfo.logo} alt={logoAlt} className="h-full w-full object-contain" />
        </div>
        <p
          className="font-bold text-gray-500 dark:text-gray-300 text-sm tracking-wide animate-pulse"
          aria-live="polite"
          role="status"
        >
          {label}
        </p>
        <div className="flex gap-1.5 justify-center mt-3" aria-hidden="true">
          <div className="w-2 h-2 bg-pastel-pink rounded-full loading-dot loading-dot--1" />
          <div className="w-2 h-2 bg-pastel-blue rounded-full loading-dot loading-dot--2" />
          <div className="w-2 h-2 bg-pastel-pink rounded-full loading-dot loading-dot--3" />
        </div>
      </div>
    </div>
  )
}
