'use client'
/**
 * I18nContext — 多言語化コンテキスト（Pending State 完全実装版）
 *
 * ステート設計:
 *  ┌─ lang          : 現在 UI に適用中の言語コード（確定済み）
 *  ├─ langData      : 現在 UI に適用中の翻訳データ
 *  ├─ isReady       : 初期辞書のフェッチが完了したかどうか (不具合 ⑥ 用)
 *  └─ applyLang()   : lang を変更し langData を更新する
 *
 * --------------------------------------------------------------------------
 * 不具合 ⑥ (今回): 全ページで翻訳キーが一瞬表示されてから言語が読み込まれる
 *
 *   旧実装は mount 直後に `langData = BUILTIN_FALLBACK` (= ごく少数のキーのみ
 *   持つ最低限の辞書) を langData に入れた状態で children をレンダリングしていた。
 *   このため、未収録キー (例: `backup.tab_basic`) を `t(...)` で取得した画面では
 *   一瞬「backup.tab_basic」のような **翻訳キーそのもの** が露出していた。
 *
 *   今回の修正:
 *     - `isReady` を導入し、初回 `fetchLang` の完了を待ってから children を
 *       レンダリングする。
 *     - 待機中は SSR / 既存の Suspense fallback と統一感のある軽量な
 *       スプラッシュ (PageSkeleton) を表示する (真っ白の長時間待ちにならない)。
 *     - 言語ファイル取得が完全に失敗したケースでも、`isReady` は最終的に
 *       true にする (= BUILTIN_FALLBACK が出るのは「API が完全に落ちている」
 *       異常時のみで、その状況では翻訳キー露出は避けられないが UI 自体は
 *       表示できる)。
 *
 *   全ページに共通で効く形 (= layout.tsx 配下で I18nProvider が children を
 *   gate する) を採用し、各ページ側に変更を入れない。
 * --------------------------------------------------------------------------
 *
 * 過去修正 (維持):
 *   - HTTPS 配下のログイン画面で翻訳キーがそのまま表示される問題:
 *       `getApiBase()` を `@/lib/api` のものに統一済み。
 */
import React, {
  createContext, useContext, useState,
  useEffect, useCallback, ReactNode,
} from 'react'
import { getApiBase } from '@/lib/api'

type LangData = Record<string, any>

export interface I18nContextType {
  /** 翻訳文字列を取得する */
  t: (key: string, params?: Record<string, string | number>) => string
  /** 現在 UI に適用中の言語コード */
  lang: string
  /**
   * 言語を即時適用する（Context + localStorage を更新）。
   * DB 保存は呼び出し元が責任を持つこと。
   */
  applyLang: (code: string) => void
  /** 利用可能な言語一覧（data/lang/ から動的取得） */
  availableLanguages: { code: string; label: string }[]
  /** 初期辞書のフェッチ完了済みかどうか (不具合 ⑥) */
  isReady: boolean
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
  login: {
    username: 'ユーザー名',
    password: 'パスワード',
    submit_btn: 'ログイン',
    submitting: 'ログイン中...',
    success: 'ログインしました',
    error: 'ユーザー名またはパスワードが正しくありません',
    hint: '初期管理者アカウント: admin / admin',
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

const LS_KEY = 'sector-tail-lang'

const DEFAULT_LANGUAGES = [
  { code: 'ja_JP', label: '日本語' },
  { code: 'en_US', label: 'English' },
]

/**
 * 不具合⑥: 初回辞書フェッチ中に表示する軽量スプラッシュ。
 *   layout.tsx の Suspense fallback (PageSkeleton) と同じテイストにすることで、
 *   ユーザーから見て「不自然に長い真っ白画面」ではなく「ローディング中」と
 *   分かるようにする。
 */
function I18nLoadingSplash() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark">
      <div className="text-center">
        <div className="w-16 h-16 mx-auto mb-4 bg-gradient-to-br from-pastel-blue to-pastel-pink rounded-3xl shadow-puffy flex items-center justify-center text-3xl animate-bounce">
          🌿
        </div>
        <div className="flex gap-1.5 justify-center mt-3">
          <div className="w-2 h-2 bg-pastel-pink rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
          <div className="w-2 h-2 bg-pastel-blue rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
          <div className="w-2 h-2 bg-pastel-pink rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
        </div>
      </div>
    </div>
  )
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [langData, setLangData] = useState<LangData>(BUILTIN_FALLBACK)
  const [lang, setLang] = useState<string>('ja_JP')
  const [availableLanguages, setAvailableLanguages] = useState(DEFAULT_LANGUAGES)
  // 不具合⑥: 初期辞書フェッチ完了フラグ
  const [isReady, setIsReady] = useState<boolean>(false)

  // 言語ファイル取得 (Promise を返すよう変更 — isReady 制御に使う)
  const fetchLang = useCallback(async (code: string): Promise<void> => {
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
  }, [])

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
    setAvailableLanguages(DEFAULT_LANGUAGES)
    return DEFAULT_LANGUAGES.map(l => l.code)
  }, [])

  // マウント後初期化 (不具合⑥: 辞書フェッチが終わるまで isReady を立てない)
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
      } catch { initial = 'ja_JP' }
      if (cancelled) return
      setLang(initial)
      // 不具合⑥: フェッチ完了を待ってから children を見せる
      await fetchLang(initial)
      if (cancelled) return
      setIsReady(true)
    })()
    return () => {
      cancelled = true
    }
  }, [fetchLang, fetchLanguages])

  /**
   * 言語を確定・適用する。
   * これは「適用ボタン押下時」にのみ呼ぶ。
   */
  const applyLang = useCallback((code: string) => {
    setLang(code)
    try { localStorage.setItem(LS_KEY, code) } catch {}
    // 適用時は既に isReady なので、UI を消さずに切替える
    void fetchLang(code)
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

  // 不具合⑥: 初回辞書ロード前は children を **描画しない**。
  //   こうすることで、t('backup.tab_basic') が key そのまま画面に出る一瞬を
  //   完全に排除する。Provider 自体は常にマウントされているため、
  //   useI18n() を呼ぶサブツリーが crash することはない (単に splash を出す)。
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
