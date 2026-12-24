'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Internationalization context managing locale state, dictionary loading, timeouts, and fallbacks.
 * JA: ロケール状態、辞書読み込み、タイムアウト制御、およびフォールバック機構を管理する多言語化コンテキスト。
 */
import React, {
  createContext, useContext, useState,
  useEffect, useCallback, useRef, ReactNode,
} from 'react'
import { getApiBase } from '@/lib/api'
import { logger } from '@/lib/logger'
import { registerActiveTranslator } from '@/lib/utils'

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
  /**
   * EN: True if backend dictionary API could not be reached.
   * JA: バックエンドの辞書APIに到達できなかった場合true。
   */
  networkError: boolean
}

const I18nContext = createContext<I18nContextType | null>(null)

/**
 * EN: Fetch timeout in milliseconds to prevent indefinite pending on network stalls.
 * JA: ネットワーク停止時の無限保留を防止するfetchタイムアウト（ミリ秒）。
 */
const FETCH_TIMEOUT_MS = 4000
/**
 * EN: Watchdog threshold in milliseconds after which built-in fallback dictionaries are applied.
 * JA: 組み込みフォールバック辞書を適用して描画を強制するウォッチドッグ閾値（ミリ秒）。
 */
const WATCHDOG_MS = 8000

function getNestedValue(obj: LangData, path: string): string | undefined {
  if (!obj || typeof obj !== 'object') return undefined
  if (typeof obj[path] === 'string') return obj[path]
  const parts = path.split('.')
  let cur: any = obj
  for (let i = 0; i < parts.length; i++) {
    if (cur == null || typeof cur !== 'object') return undefined
    const remaining = parts.slice(i).join('.')
    if (typeof cur[remaining] === 'string') return cur[remaining]
    cur = cur[parts[i]]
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
  const [networkError, setNetworkError] = useState<boolean>(false)
  const isReadyRef = useRef(false)
  const langRef = useRef(lang)
  useEffect(() => {
    langRef.current = lang
    // EN: Screen readers choose their voice, and browsers their line breaks, from this attribute.
    // JA: 読み上げの声や改行位置は、この属性をもとに決まる。
    document.documentElement.lang = lang.replace('_', '-')
  }, [lang])

  //  ウォッチドッグとのレースを避けるため、ref と state を同時に立てる。
  const markReady = useCallback(() => {
    isReadyRef.current = true
    setIsReady(true)
  }, [])

  const getFallback = useCallback((k: string): string | undefined => {
    const isJa = lang.startsWith('ja')
    const primary = isJa ? BUILTIN_FALLBACK_JA : BUILTIN_FALLBACK_EN
    const secondary = isJa ? BUILTIN_FALLBACK_EN : BUILTIN_FALLBACK_JA
    return getNestedValue(primary, k) ?? getNestedValue(secondary, k)
  }, [lang])

  //  タイムアウト付き fetch。AbortSignal.timeout() 優先、
  // 非対応環境では setTimeout + abort() にフォールバックする。
  const fetchWithTimeout = useCallback(
    async (url: string, timeoutMs: number = FETCH_TIMEOUT_MS): Promise<Response> => {
      const controller = new AbortController()
      let timeoutId: ReturnType<typeof setTimeout> | null = null
      let signal: AbortSignal = controller.signal
      try {
        const anySignal = AbortSignal as any
        if (typeof anySignal?.timeout === 'function') {
          signal = anySignal.timeout(timeoutMs)
        } else {
          timeoutId = setTimeout(() => controller.abort(), timeoutMs)
        }
      } catch { /* noop */ }
      try {
        return await fetch(url, { signal })
      } finally {
        if (timeoutId) clearTimeout(timeoutId)
      }
    },
    [],
  )

  const fetchLang = useCallback(async (code: string): Promise<void> => {
    try {
      const res = await fetchWithTimeout(`${getApiBase()}/api/i18n/${code}`)
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      setLangData(await res.json())
    } catch {
      if (code !== 'ja_JP') {
        try {
          const r = await fetchWithTimeout(`${getApiBase()}/api/i18n/ja_JP`)
          if (r.ok) {
            setLangData(await r.json())
            return
          }
        } catch {}
      }
      setLangData(code.startsWith('ja') ? BUILTIN_FALLBACK_JA : BUILTIN_FALLBACK_EN)
    }
  }, [fetchWithTimeout])

  const fetchLanguages = useCallback(async (): Promise<string[]> => {
    try {
      const res = await fetchWithTimeout(`${getApiBase()}/api/i18n/languages`)
      if (res.ok) {
        const data = await res.json()
        if (data.languages?.length > 0) {
          setAvailableLanguages(data.languages)
          return data.languages.map((l: { code: string }) => l.code)
        }
      }
    } catch (e) {
      // EN: Warn cleanly via logger so fallback language list loads without triggering Next Dev Overlay.
      // JA: 言語一覧取得失敗時はフォールバック一覧を使用し、開発オーバーレイ発火を防ぐため logger.warn に留める。
      logger.warn('Could not fetch languages from backend, using default fallback list', e)
    }
    setAvailableLanguages(DEFAULT_LANGUAGES)
    return DEFAULT_LANGUAGES.map(l => l.code)
  }, [fetchWithTimeout])

  useEffect(() => {
    let cancelled = false
    //  2. ウォッチドッグ: 初期化チェーンのどこかが保留し続けても、
    // 8 秒後には内蔵フォールバック辞書で強制的に描画を開始する。
    const watchdog = setTimeout(() => {
      if (!cancelled && !isReadyRef.current) {
        setNetworkError(true)
        markReady()
      }
    }, WATCHDOG_MS)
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
      //  辞書 API の到達可否を en_US フェッチで判定する。
      let backendFailed = false
      try {
        const english = await fetchWithTimeout(`${getApiBase()}/api/i18n/en_US`)
        if (english.ok) setEnglishData(await english.json())
        else backendFailed = true
      } catch { backendFailed = true }
      await fetchLang(initial)
      if (cancelled) return
      //  3. 辞書取得に失敗した場合はネットワークエラーとして通知する。
      if (backendFailed) setNetworkError(true)
      markReady()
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
      clearTimeout(watchdog)
      window.removeEventListener('storage', onStorage)
    }
  }, [fetchLang, fetchLanguages, fetchWithTimeout, markReady])

  // EN: Refresh server dictionaries automatically once backend connectivity is restored.
  // JA: バックエンド復旧通知を受信した際、サーバー上の最新翻訳辞書を再取得して状態を正常化する。
  useEffect(() => {
    const onRecovered = () => {
      if (!networkError) return
      void (async () => {
        await fetchLanguages()
        try {
          const english = await fetchWithTimeout(`${getApiBase()}/api/i18n/en_US`)
          if (english.ok) setEnglishData(await english.json())
        } catch {}
        await fetchLang(langRef.current)
        setNetworkError(false)
      })()
    }
    window.addEventListener('sectortail:server-recovered', onRecovered)
    return () => window.removeEventListener('sectortail:server-recovered', onRecovered)
  }, [networkError, fetchLang, fetchLanguages, fetchWithTimeout])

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
    if (!value) {
      // EN: Log missing translation keys in development builds only to aid localization audits.
      // JA: 未定義翻訳キーの検出を支援するため、開発ビルドに限定して warn ログへ出力する。
      if (process.env.NODE_ENV !== 'production') {
        logger.warn(`[i18n] undefined key: ${key}`)
      }
      return key
    }
    if (!params) return value
    return value.replace(/\{(\w+)\}/g, (_: string, k: string) =>
      params[k] !== undefined ? String(params[k]) : `{${k}}`
    )
  }, [langData, englishData, getFallback])

  useEffect(() => {
    registerActiveTranslator(t)
  }, [t])

  return (
    <I18nContext.Provider value={{ t, lang, applyLang, availableLanguages, isReady, networkError }}>
      {isReady ? children : <I18nLoadingSplash />}
    </I18nContext.Provider>
  )
}

export function useI18n(): I18nContextType {
  const ctx = useContext(I18nContext)
  if (!ctx) throw new Error('useI18n must be used within I18nProvider')
  return ctx
}
