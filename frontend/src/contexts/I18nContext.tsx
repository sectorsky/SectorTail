'use client'
/**
 * I18nContext — 多言語化コンテキスト（Pending State 完全実装版）
 *
 * ステート設計:
 *  ┌─ lang          : 現在 UI に適用中の言語コード（確定済み）
 *  ├─ langData      : 現在 UI に適用中の翻訳データ
 *  └─ applyLang()   : lang を変更し langData を更新する（=「適用」ボタン押下時のみ呼ぶ）
 *
 * 設定画面の責任:
 *  ┌─ pendingLang   : ローカル state（コンポーネント内で管理）
 *  ├─ カード選択     : pendingLang を更新するだけ。Context は変更しない
 *  └─ 適用ボタン     : applyLang(pendingLang) + DB 保存を呼ぶ
 *
 * これにより「選択してもUIは変わらず、適用して初めて変わる」挙動を実現。
 */
import React, {
  createContext, useContext, useState,
  useEffect, useCallback, ReactNode,
} from 'react'

type LangData = Record<string, any>

export interface I18nContextType {
  /** 翻訳文字列を取得する */
  t: (key: string, params?: Record<string, string | number>) => string
  /** 現在 UI に適用中の言語コード */
  lang: string
  /**
   * 言語を即時適用する（Context + localStorage を更新）。
   * DB 保存は呼び出し元が責任を持つこと。
   * 設定画面では「適用」ボタンの onClick からのみ呼ぶ。
   */
  applyLang: (code: string) => void
  /** 利用可能な言語一覧（data/lang/ から動的取得） */
  availableLanguages: { code: string; label: string }[]
}

const I18nContext = createContext<I18nContextType | null>(null)

// ── 最低限の組み込みフォールバック ──────────────────────────────────
// API が落ちていても UI が壊れないように主要キーを収録
const BUILTIN_FALLBACK: LangData = {
  nav: {
    dashboard: 'ダッシュボード', servers: 'サーバー管理',
    analytics: '分析・メトリクス', mods: 'Mod/Plugin',
    files: 'ファイル管理', transfer: 'ファイル転送',
    users: 'ユーザー管理', audit: '監査ログ',
    scheduler: 'スケジューラ', settings: '全体設定',
    admin_section: '管理者', light_mode: 'ライトモード',
    dark_mode: 'ダークモード', logout: 'ログアウト',
  },
  common: {
    loading: '読み込み中...', error: 'エラーが発生しました',
    saving: '保存中...', save: '保存', cancel: 'キャンセル',
    back_to_server: 'サーバー詳細に戻る',
  },
  tasks: {
    title: 'バックグラウンドタスク',
    button: 'タスク',
    running_count: '{count} 実行中',
    empty: '実行中のタスクはありません',
  },
  settings: {
    title: '全体設定',
    language_section: '🌐 言語設定',
    language_label: '表示言語',
    language_desc: 'UIの表示言語を選択してください。',
    language_applied: '言語を変更しました',
    language_pending: '適用待ち',
    save_button: '設定を保存',
    saving_button: '保存中...',
    load_error: '設定の読み込みに失敗しました',
    save_success: '設定を保存しました',
    save_error: '保存に失敗しました',
    apply_lang_btn: '設定を適用',
    applying_lang_btn: '適用中...',
    lang_search_placeholder: '言語を検索...',
  },
  footer: '© 2026 Shimarisu All Rights Reserved.',
}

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
  return available.includes('ja_JP') ? 'ja_JP'
       : available.includes('en_US') ? 'en_US'
       : available[0] ?? 'ja_JP'
}

function getApiBase(): string {
  if (process.env.NEXT_PUBLIC_API_URL) return process.env.NEXT_PUBLIC_API_URL
  if (typeof window === 'undefined') return 'http://localhost:11443'
  return `${window.location.protocol}//${window.location.hostname}:11443`
}

const LS_KEY = 'sector-tail-lang'

const DEFAULT_LANGUAGES =[
  { code: 'ja_JP', label: '日本語' },
  { code: 'en_US', label: 'English' },
]

export function I18nProvider({ children }: { children: ReactNode }) {
  const [langData,           setLangData]          = useState<LangData>(BUILTIN_FALLBACK)
  const [lang,               setLang]               = useState<string>('ja_JP')
  const[availableLanguages, setAvailableLanguages] = useState(DEFAULT_LANGUAGES)

  // 言語ファイル取得
  const fetchLang = useCallback(async (code: string) => {
    try {
      const res = await fetch(`${getApiBase()}/api/i18n/${code}`)
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      setLangData(await res.json())
    } catch {
      if (code !== 'ja_JP') {
        try {
          const r = await fetch(`${getApiBase()}/api/i18n/ja_JP`)
          if (r.ok) setLangData(await r.json())
          else setLangData(BUILTIN_FALLBACK)
        } catch { setLangData(BUILTIN_FALLBACK) }
      } else {
        setLangData(BUILTIN_FALLBACK)
      }
    }
  },[])

  // 利用可能言語一覧取得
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
      console.error("Failed to fetch languages", e)
    }
    // エラー時や空の場合はフォールバックを確実にセット
    setAvailableLanguages(DEFAULT_LANGUAGES)
    return DEFAULT_LANGUAGES.map(l => l.code)
  },[])

  // マウント後初期化
  useEffect(() => {
    ;(async () => {
      const availCodes = await fetchLanguages()
      let initial: string
      try {
        const stored = localStorage.getItem(LS_KEY)
        initial = (stored && availCodes.includes(stored))
          ? stored
          : detectBrowserLang(availCodes)
        localStorage.setItem(LS_KEY, initial)
      } catch { initial = 'ja_JP' }
      setLang(initial)
      fetchLang(initial)
    })()
  },[fetchLang, fetchLanguages])

  /**
   * 言語を確定・適用する。
   * これは「適用ボタン押下時」にのみ呼ぶ。
   * カード選択時は呼ばない（pendingLang はコンポーネント内で管理）。
   */
  const applyLang = useCallback((code: string) => {
    setLang(code)
    try { localStorage.setItem(LS_KEY, code) } catch {}
    fetchLang(code)
  }, [fetchLang])

  const t = useCallback((
    key: string,
    params?: Record<string, string | number>,
  ): string => {
    const value = getNestedValue(langData, key)
                  ?? getNestedValue(BUILTIN_FALLBACK, key)
    if (!value) return key
    if (!params) return value
    return value.replace(/\{(\w+)\}/g, (_: string, k: string) =>
      params[k] !== undefined ? String(params[k]) : `{${k}}`
    )
  }, [langData])

  return (
    <I18nContext.Provider value={{ t, lang, applyLang, availableLanguages }}>
      {children}
    </I18nContext.Provider>
  )
}

export function useI18n(): I18nContextType {
  const ctx = useContext(I18nContext)
  if (!ctx) throw new Error('useI18n must be used within I18nProvider')
  return ctx
}
