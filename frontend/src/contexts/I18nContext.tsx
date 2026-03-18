'use client'
/**
 * I18nContext — 多言語化コンテキスト
 *
 * 【修正内容】
 * Bug①: BUILTIN_FALLBACK が nav.* / footer / settings.* 等のキーを持たなかった。
 *       → mounted=true になった直後（langData がまだ BUILTIN_FALLBACK のまま）に
 *         t('nav.dashboard') → "nav.dashboard" がそのまま表示されていた。
 *       → BUILTIN_FALLBACK を全 nav キーおよび頻出キーで補完し、
 *         API 取得完了前でも日本語テキストを表示できるようにした。
 *
 * Bug②: mounted=false 中に t() がキーをそのまま返す設計だった。
 *       → ハイドレーション差分を防ぐ目的だが、Sidebar は Client Component なので
 *         SSR 時に問題は起きない。mounted フラグに関わらず BUILTIN_FALLBACK を参照
 *         することで初期表示でもキー名が露出しなくなる。
 *
 * ● data/lang/{lang_code}.json をバックエンド API 経由で配信
 * ● navigator.language でブラウザ言語を自動検出（マウント後のみ）
 * ● localStorage に言語設定を保存し、次回訪問時に復元
 */
import React, {
  createContext, useContext, useState,
  useEffect, useCallback, ReactNode,
} from 'react'

type LangData = Record<string, any>

export interface I18nContextType {
  /** 翻訳文字列を取得する */
  t: (key: string, params?: Record<string, string | number>) => string
  /** 現在の言語コード */
  lang: string
  /** 言語を切り替える */
  setLang: (code: string) => void
  /** 利用可能な言語一覧 */
  availableLanguages: { code: string; label: string }[]
}

const I18nContext = createContext<I18nContextType | null>(null)

// ── 組み込みフォールバック ────────────────────────────────────────────
// 【修正】nav.* / settings.* / common.* など UI の基盤となるキーを全て収録。
// API が落ちていても、あるいは fetch 完了前でも正しい日本語が表示される。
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
    delete:    '削除',
    add:       '追加',
    create:    '作成',
    loading:   '読み込み中...',
    error:     'エラーが発生しました',
    success:   '成功しました',
    saving:    '保存中...',
    creating:  '作成中...',
    deleting:  '削除中...',
    importing: 'インポート中...',
    refresh:   '更新',
    import:    'インポート',
    export:    'エクスポート',
    back:      '戻る',
    close:     '閉じる',
    send:      '送信',
    clear:     'クリア',
    search:    '検索',
    confirm:   '確認',
    yes:       'はい',
    no:        'いいえ',
    unknown:   '不明',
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
  settings: {
    title:                  '全体設定',
    language_section:       '🌐 言語設定',
    language_desc:          'UIの表示言語を選択してください。',
    language_label:         '表示言語',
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

// ── ドット記法でネストしたオブジェクトから値取得 ──────────────────────
function getNestedValue(obj: LangData, path: string): string | undefined {
  const parts = path.split('.')
  let cur: any = obj
  for (const p of parts) {
    if (cur == null || typeof cur !== 'object') return undefined
    cur = cur[p]
  }
  return typeof cur === 'string' ? cur : undefined
}

// ── ブラウザ言語 → 言語コード変換（useEffect 内から呼ぶこと）───────────
function detectBrowserLang(): string {
  try {
    const nav = navigator.language || 'ja'
    if (nav.startsWith('ja')) return 'ja_JP'
    if (nav.startsWith('en')) return 'en_US'
    if (nav.startsWith('zh')) return 'zh_CN'
    if (nav.startsWith('ko')) return 'ko_KR'
  } catch {}
  return 'ja_JP'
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
  // 【修正】初期値を BUILTIN_FALLBACK にすることで、
  // API fetch 完了前でもフォールバック翻訳が参照できる
  const [langData,           setLangData]          = useState<LangData>(BUILTIN_FALLBACK)
  const [lang,               setLangState]          = useState<string>('ja_JP')
  const [mounted,            setMounted]            = useState(false)
  const [availableLanguages, setAvailableLanguages] = useState(DEFAULT_LANGUAGES)

  // ── 言語ファイル取得 ────────────────────────────────────────────
  const fetchLang = useCallback(async (code: string) => {
    try {
      const res = await fetch(`${getApiBase()}/api/i18n/${code}`)
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data: LangData = await res.json()
      // API から取得したデータで langData を上書き
      // BUILTIN_FALLBACK のキーも含まれるので翻訳が完全になる
      setLangData(data)
    } catch {
      // フォールバック: ja_JP を試みる
      if (code !== 'ja_JP') {
        try {
          const res = await fetch(`${getApiBase()}/api/i18n/ja_JP`)
          if (res.ok) {
            setLangData(await res.json())
          }
          // ja_JP も取れない場合は BUILTIN_FALLBACK のまま（初期値として既にセット済み）
        } catch {}
      }
      // ja_JP 取得失敗 or code === 'ja_JP' の場合は BUILTIN_FALLBACK のまま継続
    }
  }, [])

  // ── 利用可能言語一覧取得 ──────────────────────────────────────
  const fetchLanguages = useCallback(async () => {
    try {
      const res = await fetch(`${getApiBase()}/api/i18n/languages`)
      if (res.ok) {
        const data = await res.json()
        if (data.languages?.length > 0) setAvailableLanguages(data.languages)
      }
    } catch {}
  }, [])

  // ── マウント後: ブラウザ API を安全に使用 ───────────────────────
  useEffect(() => {
    setMounted(true)

    let initial: string
    try {
      initial = localStorage.getItem(LS_KEY) || detectBrowserLang()
    } catch {
      initial = 'ja_JP'
    }

    setLangState(initial)
    fetchLang(initial)
    fetchLanguages()
  }, [fetchLang, fetchLanguages])

  // ── 言語切り替え ───────────────────────────────────────────────
  const setLang = useCallback((code: string) => {
    setLangState(code)
    try {
      localStorage.setItem(LS_KEY, code)
    } catch {}
    fetchLang(code)
  }, [fetchLang])

  // ── 翻訳関数 ──────────────────────────────────────────────────
  const t = useCallback((
    key: string,
    params?: Record<string, string | number>,
  ): string => {
    // 【修正】mounted=false (SSR) 中も BUILTIN_FALLBACK を参照する。
    // Client Component (Sidebar 等) は CSR 専用なので hydration 差分は起きない。
    // mounted=false でキーをそのまま返す設計は「キー名露出バグ」の根本原因だった。
    const value = getNestedValue(langData, key)
                  ?? getNestedValue(BUILTIN_FALLBACK, key)
    if (!value) return key   // キーが本当に存在しない場合のみキー名を返す
    if (!params) return value

    return value.replace(/\{(\w+)\}/g, (_: string, k: string) =>
      params[k] !== undefined ? String(params[k]) : `{${k}}`
    )
  }, [langData])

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
