'use client'
/**
 * I18nLoadingSplash — 起動スプラッシュ画面コンポーネント
 *
 * 初回辞書フェッチ中に表示する。
 *   - ロゴアニメーション (animate-bounce)
 *   - 「読み込み中」文字 + 3 点ドット (globals.css の独自 keyframe loading-dot)
 *   - prefers-reduced-motion は globals.css 側で配慮済み
 */
import { useState, useEffect } from 'react'

const LS_KEY = 'sector-tail-lang'

const SPLASH_LABELS: Record<string, string> = {
  ja: '読み込み中',
  en: 'Loading',
  zh: '加载中',
  ko: '로딩 중',
  fr: 'Chargement',
  de: 'Wird geladen',
  es: 'Cargando',
  pt: 'Carregando',
}

const SPLASH_LOGO_ALTS: Record<string, string> = {
  ja: 'Sector-Tail ロゴ',
  en: 'Sector-Tail logo',
}

function pickSplashLabel(): string {
  if (typeof navigator === 'undefined') return SPLASH_LABELS.ja
  try {
    const stored = typeof localStorage !== 'undefined'
      ? localStorage.getItem(LS_KEY)
      : null
    if (stored) {
      const prefix = stored.split('_')[0].toLowerCase()
      if (SPLASH_LABELS[prefix]) return SPLASH_LABELS[prefix]
    }
    const langs = Array.from(navigator.languages || [navigator.language || 'ja'])
    for (const nav of langs) {
      const prefix = (nav || '').split('-')[0].toLowerCase()
      if (SPLASH_LABELS[prefix]) return SPLASH_LABELS[prefix]
    }
  } catch {}
  return SPLASH_LABELS.ja
}

function pickSplashLogoAlt(): string {
  if (typeof navigator === 'undefined') return SPLASH_LOGO_ALTS.ja
  try {
    const stored = typeof localStorage !== 'undefined'
      ? localStorage.getItem(LS_KEY)
      : null
    if (stored) {
      const prefix = stored.split('_')[0].toLowerCase()
      if (SPLASH_LOGO_ALTS[prefix]) return SPLASH_LOGO_ALTS[prefix]
    }
    const langs = Array.from(navigator.languages || [navigator.language || 'ja'])
    for (const nav of langs) {
      const prefix = (nav || '').split('-')[0].toLowerCase()
      if (SPLASH_LOGO_ALTS[prefix]) return SPLASH_LOGO_ALTS[prefix]
    }
  } catch {}
  return SPLASH_LOGO_ALTS.ja
}

export default function I18nLoadingSplash() {
  const [label, setLabel] = useState<string>(SPLASH_LABELS.ja)
  const [logoAlt, setLogoAlt] = useState<string>(SPLASH_LOGO_ALTS.ja)

  useEffect(() => {
    setLabel(pickSplashLabel())
    setLogoAlt(pickSplashLogoAlt())
  }, [])

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark">
      <div className="text-center">
        <div className="w-16 h-16 mx-auto mb-4 animate-bounce">
          <img src="/images/icon-pwa.svg" alt={logoAlt} className="h-full w-full" />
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

