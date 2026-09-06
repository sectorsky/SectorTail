'use client'
/**
 * I18nContext — 多言語化コンテキスト (Pending State 完全実装版)
 *
 * [F-151] 不具合⑤「LAN IP 直打ちでログイン画面が永久ローディング」対策:
 *   1. 各 fetch に AbortController + タイムアウト (4 秒) を設定。
 *      AbortSignal.timeout() が使える環境ではそれを利用し、不可なら
 *      setTimeout + controller.abort() にフォールバック (いずれも Web 標準
 *      API のみで OS 非依存。Windows / Ubuntu / Termux の全ブラウザで動作)。
 *      旧実装は「応答もエラーも返さず保留し続ける fetch」(プロキシ /
 *      ファイアウォールでの接続停止等) に無限待機していた。
 *   2. ウォッチドッグ: 初期化開始から 8 秒経っても isReady が true に
 *      ならない場合、内蔵フォールバック辞書 (i18nFallbacks.ts の
 *      BUILTIN_FALLBACK_JA/EN) で強制的に isReady=true とする。
 *      バックエンドが応答不能でもログイン画面は必ず描画されることを
 *      構造的に保証する (=「ログイン画面が表示されない」事象の封じ込め)。
 *   3. 辞書取得失敗時は login.network_error (既存キー) のトーストで
 *      バックエンド未接続であることをユーザーへ通知する。
 *
 * 過去の修正 (維持):
 *   - 不具合①「起動アニメーションの 3 点ドットが静止に見える」:
 *     globals.css の独自 keyframe `loading-dot` + delay クラスで描画。
 *   - `useI18n()` の `t()` には頼らず、辞書フェッチ前でも文言が出るようにする。
 */
import React, {
  createContext, useContext, useState,
  useEffect, useCallback, useRef, ReactNode,
} from 'react'
import toast from 'react-hot-toast'
import { getApiBase, resolveBuiltinMessage } from '@/lib/api'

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
  /** [F-151] バックエンドの辞書 API に到達できなかった場合 true。 */
  networkError: boolean
}

const I18nContext = createContext<I18nContextType | null>(null)

/** [F-151] fetch タイムアウト (辞書取得の無限保留を防ぐ) */
const FETCH_TIMEOUT_MS = 4000
/** [F-151] ウォッチドッグ (この時間を超えたら内蔵辞書で強制描画) */
const WATCHDOG_MS = 8000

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
  const [networkError, setNetworkError] = useState<boolean>(false)
  const isReadyRef = useRef(false)

  // [F-151] ウォッチドッグとのレースを避けるため、ref と state を同時に立てる。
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

  // [F-151] タイムアウト付き fetch。AbortSignal.timeout() 優先、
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
      // 開発モードで Dev Overlay が発火しないよう console.warn に留める
      console.warn("Could not fetch languages from backend, using default fallback list", e)
    }
    setAvailableLanguages(DEFAULT_LANGUAGES)
    return DEFAULT_LANGUAGES.map(l => l.code)
  }, [fetchWithTimeout])

  useEffect(() => {
    let cancelled = false
    // [F-151] 2. ウォッチドッグ: 初期化チェーンのどこかが保留し続けても、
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
      // [F-151] 辞書 API の到達可否を en_US フェッチで判定する。
      let backendFailed = false
      try {
        const english = await fetchWithTimeout(`${getApiBase()}/api/i18n/en_US`)
        if (english.ok) setEnglishData(await english.json())
        else backendFailed = true
      } catch { backendFailed = true }
      await fetchLang(initial)
      if (cancelled) return
      // [F-151] 3. 辞書取得に失敗した場合はネットワークエラーとして通知する。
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

  // [F-151] 3. 辞書取得失敗時はバックエンド未接続をトーストで通知する
  // (ログイン画面が描画された直後に表示される)。
  useEffect(() => {
    if (isReady && networkError) {
      toast.error(resolveBuiltinMessage('login.network_error'))
    }
  }, [isReady, networkError])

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
      // [TSK-07] 再発防止: 未定義キー (翻訳結果がキー文字列と一致) を
      // 開発ビルドでのみ console.warn で検出する。本番ビルドでは no-op であり、
      // 既存表示への影響はない開発支援のみの変更。
      if (process.env.NODE_ENV !== 'production' && typeof console !== 'undefined') {
        console.warn(`[i18n] undefined key: ${key}`)
      }
      return key
    }
    if (!params) return value
    return value.replace(/\{(\w+)\}/g, (_: string, k: string) =>
      params[k] !== undefined ? String(params[k]) : `{${k}}`
    )
  }, [langData, englishData, getFallback])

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
