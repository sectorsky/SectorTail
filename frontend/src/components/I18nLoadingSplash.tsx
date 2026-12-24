'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Startup loading splash screen component while fetching internationalization dictionaries.
 * JA: 国際化辞書データの取得完了を待機する起動スプラッシュ画面コンポーネント。
 */

import { useState, useEffect } from 'react'
import { BUILTIN_FALLBACK_JA, BUILTIN_FALLBACK_EN } from '@/contexts/i18nFallbacks'
import { appInfo } from '@/lib/appInfo'

const LS_KEY = 'sector-tail-lang'

type SplashLang = 'ja' | 'en'

/**
 * EN: Resolves the display language priority: stored localStorage language -> browser navigator -> 'ja'.
 * JA: 表示言語を解決します（localStorage の保存言語 → navigator.languages → 'ja' の優先順位）。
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

/**
 * EN: Safely resolves nested dictionary keys with fallback support.
 * JA: ネストされた辞書キーを安全に解決しフォールバックを返却するヘルパー。
 */
function getNestedFallback(dict: Record<string, any>, key: string, fallback: string): string {
  const parts = key.split('.')
  let cur: any = dict
  for (const part of parts) {
    if (cur == null || typeof cur !== 'object') return fallback
    cur = cur[part]
  }
  return typeof cur === 'string' && cur.trim().length > 0 ? cur : fallback
}

/**
 * EN: I18nLoadingSplash renders an animated brand logo and loading indicator using builtin fallback strings.
 * JA: 組み込みフォールバック辞書を用いてブランドロゴアニメーションと読み込み表示を描画します。
 */
export default function I18nLoadingSplash() {
  const [lang, setLang] = useState<SplashLang>('ja')

  useEffect(() => {
    setLang(resolveSplashLang())
  }, [])

  const dict = lang === 'en' ? BUILTIN_FALLBACK_EN : BUILTIN_FALLBACK_JA
  const defaultLoadingText = lang === 'en' ? 'Loading' : '読み込み中'
  const splashText = getNestedFallback(dict, 'common.splash_loading', '')
    || getNestedFallback(dict, 'common.loading', '')
    || defaultLoadingText
  const logoAlt = getNestedFallback(dict, 'common.logo_alt', `${appInfo.name} Logo`)

  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed inset-0 z-[9999] flex flex-col items-center justify-center bg-gradient-light dark:bg-gradient-dark select-none transition-colors duration-200"
    >
      <div className="flex flex-col items-center gap-4">
        {/*
          EN: Bouncing logo container styled with puffy card visuals for light and dark themes.
          JA: ライト・ダーク両テーマに適応するパフィカード視覚表現のバウンスロゴコンテナ。
        */}
        <div className="card-puffy p-4 rounded-3xl animate-bounce">
          <img
            src="/images/logo.svg"
            alt={logoAlt}
            width={64}
            height={64}
            className="w-16 h-16 pointer-events-none drop-shadow-md object-contain"
            loading="eager"
          />
        </div>

        {/*
          EN: Loading label with CSS keyframe animated three-dot indicator.
          JA: CSS キーフレームによる3点ドットアニメーション付きローディングラベル。
        */}
        <p className="text-sm font-bold text-gray-500 dark:text-gray-400 tracking-wide flex items-center">
          <span>{splashText}</span>
          <span className="inline-flex ml-0.5 text-pastel-pink font-extrabold text-base" aria-hidden="true">
            <span className="loading-dot loading-dot--1">.</span>
            <span className="loading-dot loading-dot--2">.</span>
            <span className="loading-dot loading-dot--3">.</span>
          </span>
        </p>
      </div>
    </div>
  )
}
