'use client'
/**
 * I18nContext — 多言語化コンテキスト
 *
 * ● data/lang/{lang_code}.json をバックエンド API 経由で配信
 * ● navigator.language でブラウザ言語を自動検出
 * ● localStorage に言語設定を保存し、次回訪問時に復元
 * ● SSR / CSR のハイドレーションエラーを防ぐため、
 *   mounted フラグが true になるまではキーをそのまま返す
 */
import React, {
  createContext, useContext, useState,
  useEffect, useCallback, ReactNode,
} from 'react'

type LangData = Record<string, any>

export interface I18nContextType {
  /** 翻訳文字列を取得する。{key} プレースホルダーに params を展開する */
  t: (key: string, params?: Record<string, string | number>) => string
  /** 現在の言語コード (例: "ja_JP") */
  lang: string
  /** 言語を切り替える */
  setLang: (code: string) => void
  /** 利用可能な言語一覧 */
  availableLanguages: { code: string; label: string }[]
}

const I18nContext = createContext<I18nContextType | null>(null)

// ── 組み込みフォールバック (API が落ちていても最低限動く) ──────────
const BUILTIN_FALLBACK: LangData = {
  common: { loading: '読み込み中...', error: 'エラー', saving: '保存中...' },
  footer: '© 2026 Shimarisu All Rights Reserved.',
}

// ── ヘルパー: ドット記法でネストしたオブジェクトから値を取得 ─────────
function getNestedValue(obj: LangData, path: string): string | undefined {
  const parts = path.split('.')
  let cur: any = obj
  for (const p of parts) {
    if (cur == null || typeof cur !== 'object') return undefined
    cur = cur[p]
  }
  return typeof cur === 'string' ? cur : undefined
}

// ── ブラウザ言語 → 言語コード変換 ─────────────────────────────────
function detectBrowserLang(): string {
  if (typeof window === 'undefined') return 'ja_JP'
  const nav = navigator.language || 'ja'
  if (nav.startsWith('ja')) return 'ja_JP'
  if (nav.startsWith('en')) return 'en_US'
  if (nav.startsWith('zh')) return 'zh_CN'
  if (nav.startsWith('ko')) return 'ko_KR'
  return 'ja_JP'
}

// ── API ベース URL ────────────────────────────────────────────────
function getApiBase(): string {
  if (typeof window === 'undefined') return 'http://localhost:11443'
  if (process.env.NEXT_PUBLIC_API_URL) return process.env.NEXT_PUBLIC_API_URL
  return `${window.location.protocol}//${window.location.hostname}:11443`
}

const LS_KEY = 'sector-tail-lang'

// デフォルトの利用可能言語 (API から /api/i18n/languages で上書き可能)
const DEFAULT_LANGUAGES = [
  { code: 'ja_JP', label: '日本語' },
  { code: 'en_US', label: 'English' },
]

export function I18nProvider({ children }: { children: ReactNode }) {
  const [langData, setLangData] = useState<LangData>(BUILTIN_FALLBACK)
  const [lang, setLangState] = useState<string>('ja_JP')
  const [mounted, setMounted] = useState(false)
  const [availableLanguages, setAvailableLanguages] = useState(DEFAULT_LANGUAGES)

  // ── 言語ファイルを取得 ───────────────────────────────────────
  const fetchLang = useCallback(async (code: string) => {
    try {
      const res = await fetch(`${getApiBase()}/api/i18n/${code}`)
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data: LangData = await res.json()
      setLangData(data)
    } catch {
      // フォールバック: ja_JP を試みる
      if (code !== 'ja_JP') {
        try {
          const res = await fetch(`${getApiBase()}/api/i18n/ja_JP`)
          if (res.ok) {
            const data: LangData = await res.json()
            setLangData(data)
          }
        } catch {
          setLangData(BUILTIN_FALLBACK)
        }
      } else {
        setLangData(BUILTIN_FALLBACK)
      }
    }
  }, [])

  // ── 利用可能言語一覧を取得 ────────────────────────────────────
  const fetchLanguages = useCallback(async () => {
    try {
      const res = await fetch(`${getApiBase()}/api/i18n/languages`)
      if (res.ok) {
        const data = await res.json()
        if (data.languages?.length > 0) setAvailableLanguages(data.languages)
      }
    } catch {}
  }, [])

  // ── マウント後: 言語設定を復元 ──────────────────────────────
  useEffect(() => {
    setMounted(true)
    const stored = localStorage.getItem(LS_KEY)
    const initial = stored || detectBrowserLang()
    setLangState(initial)
    fetchLang(initial)
    fetchLanguages()
  }, [fetchLang, fetchLanguages])

  // ── 言語切り替え ──────────────────────────────────────────
  const setLang = useCallback((code: string) => {
    setLangState(code)
    localStorage.setItem(LS_KEY, code)
    fetchLang(code)
  }, [fetchLang])

  // ── 翻訳関数 ─────────────────────────────────────────────
  const t = useCallback((
    key: string,
    params?: Record<string, string | number>,
  ): string => {
    // SSR 時はキーをそのまま返す (ハイドレーション差分を防ぐ)
    if (!mounted) return key

    const value = getNestedValue(langData, key) ?? getNestedValue(BUILTIN_FALLBACK, key)
    if (!value) return key
    if (!params) return value

    return value.replace(/\{(\w+)\}/g, (_: string, k: string) =>
      params[k] !== undefined ? String(params[k]) : `{${k}}`
    )
  }, [mounted, langData])

  return (
    <I18nContext.Provider value={{ t, lang, setLang, availableLanguages }}>
      {children}
    </I18nContext.Provider>
  )
}

export function useI18n(): I18nContextType {
  const ctx = useContext(I18nContext)
  if (!ctx) throw new Error('useI18n must be used within I18nProvider')
  return ctx
}
