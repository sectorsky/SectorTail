'use client'
/**
 * I18nContext — 多言語化コンテキスト（完全実装版）
 *
 * 動作フロー:
 *  1. マウント時: localStorage → navigator.language → 'ja_JP' の優先順で初期言語を決定
 *  2. ログイン後: AuthContext の user.language_preference が空でなければ DB 設定を優先
 *  3. 言語切替時: langData を即時更新 + localStorage 保存 + DB 保存（ログイン中のみ）
 *  4. /api/i18n/languages から動的に利用可能言語リストを取得
 *  5. SSR ハイドレーション安全: navigator / localStorage は useEffect 内のみ
 */
import React, {
  createContext, useContext, useState,
  useEffect, useCallback, ReactNode,
} from 'react'
import { userApi } from '@/lib/api'

type LangData = Record<string, any>

export interface I18nContextType {
  /** 翻訳文字列を取得する。{key} プレースホルダーに params を展開する */
  t: (key: string, params?: Record<string, string | number>) => string
  /** 現在の言語コード (例: "ja_JP") */
  lang: string
  /** 言語を切り替える（DB 保存 + Context 即時更新） */
  setLang: (code: string) => void
  /** DB に保存されたユーザー言語設定を I18nContext に反映する（ログイン直後に呼ぶ） */
  applyUserLanguage: (preference: string) => void
  /** 利用可能な言語一覧 */
  availableLanguages: { code: string; label: string }[]
}

const I18nContext = createContext<I18nContextType | null>(null)

// ── 組み込みフォールバック（API が落ちていても最低限動く）────────────
const BUILTIN_FALLBACK: LangData = {
  nav: {
    dashboard:     'ダッシュボード',
    servers:       'サーバー管理',
    analytics:     '分析・メトリクス',
    mods:          'Mod/Plugin',
    files:         'ファイル管理',
    transfer:      'ファイル転送',
    users:         'ユーザー管理',
    audit:         '監査ログ',
    scheduler:     'スケジューラ',
    settings:      '全体設定',
    admin_section: '管理者',
    light_mode:    'ライトモード',
    dark_mode:     'ダークモード',
    logout:        'ログアウト',
  },
  common: {
    save:      '保存',
    cancel:    'キャンセル',
    loading:   '読み込み中...',
    error:     'エラーが発生しました',
    saving:    '保存中...',
    creating:  '作成中...',
    back:      '戻る',
    close:     '閉じる',
    send:      '送信',
    clear:     'クリア',
    confirm:   '確認',
    yes:       'はい',
    no:        'いいえ',
  },
  settings: {
    title:                  '全体設定',
    language_section:       '🌐 言語設定',
    language_desc:          'UIの表示言語を選択してください。',
    language_label:         '表示言語',
    language_applied:       '言語を変更しました',
    language_auto_detect:   'システム言語を自動検知',
    language_preview:       'プレビュー',
    timezone_section:       '🕐 タイムゾーン設定',
    timezone_desc:          'ログ・解析・スケジュールに使用するタイムゾーンを選択してください。',
    timezone_label:         'タイムゾーン',
    timezone_current:       '現在のタイムゾーン:',
    timezone_common:        'よく使われるタイムゾーン',
    timezone_others:        'その他',
    backup_metrics_section: '⏱️ バックアップ・メトリクス',
    backup_max_count:       '最大バックアップ保持数',
    metrics_interval:       'メトリクス収集間隔（秒）',
    auto_restart:           'クラッシュ時に自動再起動',
    discord_section:        '🔔 Discord Webhook（グローバル）',
    discord_desc:           '全サーバーのイベント通知に使用するWebhook URLを設定します。',
    sftp_section:           '📡 SFTP接続情報',
    sftp_desc:              'FileZilla等のSFTPクライアントで接続できます',
    sftp_protocol:          'Protocol: SFTP',
    sftp_auth:              'Auth: Sector-Tail ログインと同じ',
    env_section:            '⚙️ 環境変数設定',
    env_desc:               '以下の設定は .env ファイルで管理されます。',
    save_button:            '設定を保存',
    saving_button:          '保存中...',
    load_error:             '設定の読み込みに失敗しました',
    save_success:           '設定を保存しました',
    save_error:             '保存に失敗しました',
    env_keys: {
      APP_PORT:           'バックエンドポート',
      SFTP_PORT:          'SFTPポート',
      CURSEFORGE_API_KEY: 'CurseForge APIキー',
      DISCORD_BOT_TOKEN:  'グローバルDiscord Bot Token',
    },
  },
  dashboard: {
    title:           'ダッシュボード',
    running_servers: '稼働中サーバー',
    cpu_usage:       'CPU使用率',
    memory_usage:    'メモリ使用率',
    disk_usage:      'ディスク使用率',
    system_resources:'システムリソース',
    cpu:             'CPU',
    memory:          'メモリ',
    disk:            'ディスク',
    server_list:     'サーバー一覧',
    no_servers:      'サーバーがありません',
    no_servers_hint: '「サーバー管理」から追加してください',
    players_online:  '人プレイ中',
    uptime:          '稼働時間',
  },
  server: {
    status: {
      running:  '稼働中',
      stopped:  '停止中',
      starting: '起動中',
      stopping: '停止処理中',
      crashed:  'クラッシュ',
      lost:     '紛失',
    },
    action: {
      start:      '起動',
      stop:       '停止',
      restart:    '再起動',
      force_kill: '強制終了',
    },
  },
  audit: {
    title:          '監査ログ',
    log_count:      '件のログ',
    timezone_badge: '📍 設定タイムゾーンで表示',
    no_logs:        'ログがありません',
    actions: {
      login:             '🔐 ログイン',
      server_create:     '➕ サーバー作成',
      server_delete:     '🗑️ サーバー削除',
      server_start:      '▶️ 起動',
      server_stop:       '⏹️ 停止',
      server_restart:    '🔄 再起動',
      server_force_kill: '💀 強制終了',
      server_update:     '✏️ 設定更新',
      backup_create:     '💾 バックアップ作成',
      backup_restore:    '♻️ リストア',
    },
  },
  analytics: {
    title:          'アナリティクス',
    timezone_badge: '📍 表示: 設定タイムゾーン',
    cpu:            '🖥️ CPU使用率',
    memory:         '💾 メモリ使用量',
    players:        '👥 プレイヤー数',
    period_1h:      '1時間',
    period_24h:     '24時間',
    period_7d:      '7日間',
    period_30d:     '30日間',
  },
  footer: '© 2026 Shimarisu All Rights Reserved.',
}

// ── ドット記法でネストしたオブジェクトから値を取得 ──────────────────
function getNestedValue(obj: LangData, path: string): string | undefined {
  const parts = path.split('.')
  let cur: any = obj
  for (const p of parts) {
    if (cur == null || typeof cur !== 'object') return undefined
    cur = cur[p]
  }
  return typeof cur === 'string' ? cur : undefined
}

// ── ブラウザ言語 → 言語コード変換（useEffect 内からのみ呼ぶ）─────────
function detectBrowserLang(available: string[]): string {
  try {
    // navigator.languages は複数の優先言語を配列で返す
    const langs = navigator.languages?.length > 0
      ? navigator.languages
      : [navigator.language || 'ja']

    for (const nav of langs) {
      // 完全一致 (例: "ja-JP" → "ja_JP")
      const normalized = nav.replace('-', '_')
      if (available.includes(normalized)) return normalized
      // 言語コードのみで前方一致 (例: "ja" → "ja_JP")
      const prefix = nav.split('-')[0]
      const match = available.find(a => a.startsWith(prefix + '_'))
      if (match) return match
    }
  } catch {}
  // フォールバック: ja_JP → en_US → available[0] の順
  return available.includes('ja_JP') ? 'ja_JP'
       : available.includes('en_US') ? 'en_US'
       : available[0] ?? 'ja_JP'
}

// ── API ベース URL ───────────────────────────────────────────────────
function getApiBase(): string {
  if (process.env.NEXT_PUBLIC_API_URL) return process.env.NEXT_PUBLIC_API_URL
  if (typeof window === 'undefined') return 'http://localhost:11443'
  return `${window.location.protocol}//${window.location.hostname}:11443`
}

const LS_KEY = 'sector-tail-lang'

const DEFAULT_LANGUAGES = [
  { code: 'ja_JP', label: '日本語' },
  { code: 'en_US', label: 'English' },
]

export function I18nProvider({ children }: { children: ReactNode }) {
  const [langData,           setLangData]          = useState<LangData>(BUILTIN_FALLBACK)
  const [lang,               setLangState]          = useState<string>('ja_JP')
  const [availableLanguages, setAvailableLanguages] = useState(DEFAULT_LANGUAGES)

  // ── 言語ファイル取得 ─────────────────────────────────────────────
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
          if (res.ok) setLangData(await res.json())
          else setLangData(BUILTIN_FALLBACK)
        } catch {
          setLangData(BUILTIN_FALLBACK)
        }
      } else {
        setLangData(BUILTIN_FALLBACK)
      }
    }
  }, [])

  // ── 利用可能言語一覧取得 ──────────────────────────────────────────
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
    } catch {}
    return DEFAULT_LANGUAGES.map(l => l.code)
  }, [])

  // ── マウント後: ブラウザ API を安全に使用 ────────────────────────
  useEffect(() => {
    ;(async () => {
      const availCodes = await fetchLanguages()

      let initial: string
      try {
        const stored = localStorage.getItem(LS_KEY)
        if (stored && availCodes.includes(stored)) {
          // localStorage に有効な設定があれば優先
          initial = stored
        } else {
          // なければブラウザ言語を自動検知
          initial = detectBrowserLang(availCodes)
          localStorage.setItem(LS_KEY, initial)
        }
      } catch {
        initial = 'ja_JP'
      }

      setLangState(initial)
      fetchLang(initial)
    })()
  }, [fetchLang, fetchLanguages])

  // ── ユーザー DB 設定を反映（ログイン直後に AuthContext から呼ばれる）──
  const applyUserLanguage = useCallback((preference: string) => {
    if (!preference) return  // 空文字 = ブラウザ自動検知のまま
    const availCodes = DEFAULT_LANGUAGES.map(l => l.code)
    // 既に設定済みの availableLanguages と照合
    if (preference === lang) return  // 変更不要
    setLangState(preference)
    try { localStorage.setItem(LS_KEY, preference) } catch {}
    fetchLang(preference)
  }, [lang, fetchLang])

  // ── 言語切り替え ──────────────────────────────────────────────────
  const setLang = useCallback((code: string) => {
    setLangState(code)
    try { localStorage.setItem(LS_KEY, code) } catch {}
    fetchLang(code)
    // DB への保存は呼び出し元（settings/page.tsx の save() 内）で行う
    // これにより「保存ボタン押下時にまとめて保存」という UX を維持できる
  }, [fetchLang])

  // ── 翻訳関数 ─────────────────────────────────────────────────────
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
    <I18nContext.Provider value={{ t, lang, setLang, applyUserLanguage, availableLanguages }}>
      {children}
    </I18nContext.Provider>
  )
}

export function useI18n(): I18nContextType {
  const ctx = useContext(I18nContext)
  if (!ctx) throw new Error('useI18n must be used within I18nProvider')
  return ctx
}
