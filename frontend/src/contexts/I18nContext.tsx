'use client'
/**
 * I18nContext — 多言語化コンテキスト (Pending State 完全実装版)
 *
 * 修正 (今回 — 不具合 ①「起動アニメーションの 3 点ドットが静止に見える」):
 *   - 旧実装はロゴ + 「読み込み中」文字 + 3 点ドットを Tailwind の
 *     `animate-bounce` + inline `style={{ animationDelay: 'XXms' }}` で組み立てて
 *     いたが、Tailwind v4 の `animate-bounce` は `animation` shorthand なので
 *     一部の描画パスで `animationDelay` がリセットされ、3 ドットが完全同期して
 *     動くため「静止しているように見える」症状が出ていた。
 *   - 本修正では globals.css に独自 keyframe `loading-dot` と delay 用クラス
 *     `loading-dot--1/2/3` を追加し、ここではそれを使うように差し替える。
 *   - ロゴ自身は引き続き `animate-bounce` のままなので干渉しない。
 *   - `prefers-reduced-motion: reduce` への配慮は CSS 側で実施済み。
 *   - 「読み込み中」文字はこれまで通り、ブラウザ言語から推定して表示する。
 *
 * 過去の修正 (維持):
 *   - 翻訳キー (`common.splash_loading`) との整合は data/lang/*.json で担保。
 *   - `useI18n()` の `t()` には頼らず、辞書フェッチ前でも文言が出るようにする。
 */
import React, {
  createContext, useContext, useState,
  useEffect, useCallback, ReactNode,
} from 'react'
import { getApiBase } from '@/lib/api'

import {
  LangData,
  BUILTIN_FALLBACK_JA,
  BUILTIN_FALLBACK_EN,
} from './i18nFallbacks'
import I18nLoadingSplash from '@/components/I18nLoadingSplash'

export interface I18nContextType {
  t: (key: string, params?: Record<string, string | number>) => string
  lang: string
  applyLang: (code: string) => void
  availableLanguages: { code: string; label: string }[]
  isReady: boolean
}

const I18nContext = createContext<I18nContextType | null>(null)

function getNestedValue(obj: LangData, path: string): string | undefined {
  const parts = path.split('.')
  let cur: any = obj
  for (const p of parts) {
    if (cur == null || typeof cur !== 'object') return undefined
    cur = cur[p]
  }
  return typeof cur === 'string' ? cur : undefined
}

function detectBrowserLang(available: string[]): string {
  try {
    const langs = Array.from(navigator.languages || [navigator.language || 'ja'])
    for (const nav of langs) {
      const norm = nav.replace('-', '_')
      if (available.includes(norm)) return norm
      const prefix = nav.split('-')[0]
      const match = available.find(a => a.startsWith(prefix + '_'))
      if (match) return match
    }
  } catch {}
  return available.includes('en_US') ? 'en_US'
       : available.includes('ja_JP') ? 'ja_JP'
       : available[0] ?? 'en_US'
}

const LS_KEY = 'sector-tail-lang'

const DEFAULT_LANGUAGES = [
  { code: 'ja_JP', label: '日本語' },
  { code: 'en_US', label: 'English' },
]

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<string>('en_US')
  const [langData, setLangData] = useState<LangData>(() =>
    typeof navigator !== 'undefined' && !(navigator.language || '').startsWith('ja')
      ? BUILTIN_FALLBACK_EN
      : BUILTIN_FALLBACK_JA
  )
  const [englishData, setEnglishData] = useState<LangData>(BUILTIN_FALLBACK_EN)
  const [availableLanguages, setAvailableLanguages] = useState(DEFAULT_LANGUAGES)
  const [isReady, setIsReady] = useState<boolean>(false)

  const getFallback = useCallback((k: string): string | undefined => {
    const isJa = lang.startsWith('ja')
    const primary = isJa ? BUILTIN_FALLBACK_JA : BUILTIN_FALLBACK_EN
    const secondary = isJa ? BUILTIN_FALLBACK_EN : BUILTIN_FALLBACK_JA
    return getNestedValue(primary, k) ?? getNestedValue(secondary, k)
  }, [lang])

  const fetchLang = useCallback(async (code: string): Promise<void> => {
    try {
      const res = await fetch(`${getApiBase()}/api/i18n/${code}`)
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      setLangData(await res.json())
    } catch {
      if (code !== 'ja_JP') {
        try {
          const r = await fetch(`${getApiBase()}/api/i18n/ja_JP`)
          if (r.ok) {
            setLangData(await r.json())
            return
          }
        } catch {}
      }
      setLangData(code.startsWith('ja') ? BUILTIN_FALLBACK_JA : BUILTIN_FALLBACK_EN)
    }
  }, [])

  const fetchLanguages = useCallback(async (): Promise<string[]> => {
    try {
      const res = await fetch(`${getApiBase()}/api/i18n/languages`)
      if (res.ok) {
        const data = await res.json()
        if (data.languages?.length > 0) {
          setAvailableLanguages(data.languages)
          return data.languages.map((l: { code: string }) => l.code)
        }
      }
    } catch (e) {
      // 開発モードで Dev Overlay が発火しないよう console.warn に留める
      console.warn("Could not fetch languages from backend, using default fallback list", e)
    }
    setAvailableLanguages(DEFAULT_LANGUAGES)
    return DEFAULT_LANGUAGES.map(l => l.code)
  }, [])

  useEffect(() => {
    let cancelled = false
    ;(async () => {
      const availCodes = await fetchLanguages()
      let initial: string
      try {
        const stored = localStorage.getItem(LS_KEY)
        initial = (stored && availCodes.includes(stored))
          ? stored
          : detectBrowserLang(availCodes)
        localStorage.setItem(LS_KEY, initial)
      } catch { initial = 'en_US' }
      if (cancelled) return
      setLang(initial)
      // 選択言語に応じて初期フォールバックを同期
      setLangData(initial.startsWith('ja') ? BUILTIN_FALLBACK_JA : BUILTIN_FALLBACK_EN)
      try {
        const english = await fetch(`${getApiBase()}/api/i18n/en_US`)
        if (english.ok) setEnglishData(await english.json())
      } catch {}
      await fetchLang(initial)
      if (cancelled) return
      setIsReady(true)
    })()
    const onStorage = (event: StorageEvent) => {
      if (event.key === LS_KEY && event.newValue) {
        setLang(event.newValue)
        void fetchLang(event.newValue)
      }
    }
    window.addEventListener('storage', onStorage)
    return () => {
      cancelled = true
      window.removeEventListener('storage', onStorage)
    }
  }, [fetchLang, fetchLanguages])

  const applyLang = useCallback((code: string) => {
    setLang(code)
    try { localStorage.setItem(LS_KEY, code) } catch {}
    void fetchLang(code)
  }, [fetchLang])

  const t = useCallback((
    key: string,
    params?: Record<string, string | number>,
  ): string => {
    const value = getNestedValue(langData, key)
                  ?? getNestedValue(englishData, key)
                  ?? getFallback(key)
    if (!value) return key
    if (!params) return value
    return value.replace(/\{(\w+)\}/g, (_: string, k: string) =>
      params[k] !== undefined ? String(params[k]) : `{${k}}`
    )
  }, [langData, englishData, getFallback])

  return (
    <I18nContext.Provider value={{ t, lang, applyLang, availableLanguages, isReady }}>
      {isReady ? children : <I18nLoadingSplash />}
    </I18nContext.Provider>
  )
}

export function useI18n(): I18nContextType {
  const ctx = useContext(I18nContext)
  if (!ctx) throw new Error('useI18n must be used within I18nProvider')
  return ctx
}
