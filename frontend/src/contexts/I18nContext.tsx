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

type LangData = Record<string, any>

export interface I18nContextType {
  t: (key: string, params?: Record<string, string | number>) => string
  lang: string
  applyLang: (code: string) => void
  availableLanguages: { code: string; label: string }[]
  isReady: boolean
}

const I18nContext = createContext<I18nContextType | null>(null)

// ── 最低限の組み込みフォールバック ──────────────────────────────────
const BUILTIN_FALLBACK: LangData = {
  nav: {
    dashboard: 'ダッシュボード', servers: 'サーバー管理',
    analytics: '分析・メトリクス', mods: 'Mod/Plugin',
    files: 'ファイル管理', transfer: 'ファイル転送',
    users: 'ユーザー管理', audit: '監査ログ',
    // [今回追加] セキュリティ設定ページ (辞書フェッチ失敗時のフォールバック)
    security: 'セキュリティ', java: 'Java 管理',
    scheduler: 'スケジューラ', settings: '全体設定',
    admin_section: '管理者', light_mode: 'ライトモード',
    dark_mode: 'ダークモード', logout: 'ログアウト',
    // [i18n] Header.tsx のテーマ切替ボタン aria-label 用 (辞書フェッチ失敗時のフォールバック)
    switch_to_light_mode: 'ライトモードに切り替え',
    switch_to_dark_mode: 'ダークモードに切り替え',
  },
  common: {
    loading: '読み込み中...',
    splash_loading: '読み込み中',
    error: 'エラーが発生しました',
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
    // [改修⑤] login.hint (初期ログイン情報の画面表示) は廃止。README.md に記載。
  },
  tasks: {
    title: 'バックグラウンドタスク',
    button: 'タスク',
    running_count: '{count} 実行中',
    empty: '実行中のタスクはありません',
  },
  settings: {
    title: '全体設定',
    sftp_running: '稼働中', sftp_stopped: '停止中', sftp_loading: '状態を取得中...',
    sftp_restart: '再起動', sftp_restart_success: 'SFTP を再起動しました', sftp_restart_failed: 'SFTP の再起動に失敗しました',
    sftp_host: 'ホスト', sftp_port: 'ポート', sftp_last_error: '最終エラー', sftp_host_keys: 'ホストキー',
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
  return available.includes('en_US') ? 'en_US'
       : available.includes('ja_JP') ? 'ja_JP'
       : available[0] ?? 'en_US'
}

const LS_KEY = 'sector-tail-lang'

const DEFAULT_LANGUAGES = [
  { code: 'ja_JP', label: '日本語' },
  { code: 'en_US', label: 'English' },
]

// ── 不具合①: 起動スプラッシュ用「読み込み中」文言 ────────────────
//   I18nProvider はマウント直後 (まだ辞書フェッチが完了していない時点) に
//   スプラッシュを描画する必要があるため、`useI18n()` の `t()` には頼らず
//   ブラウザ言語プレフィックスから ja/en を推定して文言を選ぶ。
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

// [i18n] 起動スプラッシュのロゴ alt 文言。
//   スプラッシュは辞書フェッチ完了前に描画されるため t() を使えず、
//   SPLASH_LABELS と同様にブラウザ言語プレフィックスから推定する。
//   data/lang/*.json の common.logo_alt (ja: Sector-Tail ロゴ / en: Sector-Tail logo)
//   と値を揃えている。
const SPLASH_LOGO_ALTS: Record<string, string> = {
  ja: 'Sector-Tail ロゴ',
  en: 'Sector-Tail logo',
}

function pickSplashLabel(): string {
  if (typeof navigator === 'undefined') return SPLASH_LABELS.ja
  try {
    // localStorage に確定済み言語があればそれを最優先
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

// [i18n] pickSplashLabel と同じ優先順位でロゴ alt 文言を選ぶ。
//   未対応言語の場合は英語表記にフォールバックする。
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

/**
 * 不具合①: 初回辞書フェッチ中に表示する起動スプラッシュ。
 *   - ロゴアニメーション (animate-bounce) は維持
 *   - 「読み込み中」文字 + 3 点ドットを globals.css 上の独自 keyframe
 *     `loading-dot` で動かす (delay は long-hand プロパティのみ → shorthand 衝突無し)。
 *   - ロゴアニメ (bounce) と 3 点ドットアニメ (scale + opacity) は別キーフレーム
 *     なので干渉しない。
 *   - `prefers-reduced-motion` は globals.css 側で配慮済み。
 */
function I18nLoadingSplash() {
  // クライアントマウント前は「読み込み中」基本値を使う (Hydration safe)
  const [label, setLabel] = useState<string>(SPLASH_LABELS.ja)
  // [i18n] ロゴ alt 文言も同様にデフォルト (ja) → マウント後に言語推定で更新
  const [logoAlt, setLogoAlt] = useState<string>(SPLASH_LOGO_ALTS.ja)
  useEffect(() => {
    setLabel(pickSplashLabel())
    setLogoAlt(pickSplashLogoAlt())
  }, [])
  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark">
      <div className="text-center">
        {/* [改修①] 起動スプラッシュのロゴ背景 (グラデーション + 角丸 + 影) の
            表示領域を削除し、icon-pwa.svg をコンテナ (w-16 h-16) いっぱいに
            表示する。バウンスアニメーションはコンテナ側に残す。 */}
        <div className="w-16 h-16 mx-auto mb-4 animate-bounce">
          {/* [i18n] alt のハードコード英語を廃止し言語推定値を使用 */}
          <img src="/images/icon-pwa.svg" alt={logoAlt} className="h-full w-full" />
        </div>
        {/* 不具合①: 「読み込み中」テキスト (アニメーション付き) */}
        <p
          className="font-bold text-gray-500 dark:text-gray-300 text-sm tracking-wide animate-pulse"
          aria-live="polite"
          role="status"
        >
          {label}
        </p>
        {/*
          不具合①: 3 点ドットアニメーション。
          独自 keyframe `loading-dot` を `loading-dot--1/2/3` で位相をずらす。
          aria-hidden で支援技術には伝えない (上の text 表示で十分なため)。
        */}
        <div className="flex gap-1.5 justify-center mt-3" aria-hidden="true">
          <div className="w-2 h-2 bg-pastel-pink rounded-full loading-dot loading-dot--1" />
          <div className="w-2 h-2 bg-pastel-blue rounded-full loading-dot loading-dot--2" />
          <div className="w-2 h-2 bg-pastel-pink rounded-full loading-dot loading-dot--3" />
        </div>
      </div>
    </div>
  )
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [langData, setLangData] = useState<LangData>(BUILTIN_FALLBACK)
  const [englishData, setEnglishData] = useState<LangData>({})
  const [lang, setLang] = useState<string>('en_US')
  const [availableLanguages, setAvailableLanguages] = useState(DEFAULT_LANGUAGES)
  const [isReady, setIsReady] = useState<boolean>(false)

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
                  ?? getNestedValue(BUILTIN_FALLBACK, key)
    if (!value) return key
    if (!params) return value
    return value.replace(/\{(\w+)\}/g, (_: string, k: string) =>
      params[k] !== undefined ? String(params[k]) : `{${k}}`
    )
  }, [langData, englishData])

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
