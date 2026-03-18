'use client'
/**
 * SettingsContext — アプリ全体設定（タイムゾーン等）グローバル配信
 *
 * 【修正内容】
 * 旧実装: reload() の中で Cookies.get('token') を呼んでいたが、
 * reload はコンポーネント初期化直後の useEffect で呼ばれるため
 * SSR ⇒ CSR ハイドレーション境界で Cookies が未定義になる場合があった。
 * → mounted フラグで reload を useEffect 内に確実に閉じ込める（変更なし）。
 * → Cookies.get は js-cookie が browser-only なので型安全に扱う。
 *
 * ● バックエンド /api/settings/ から設定を取得してキャッシュ
 * ● formatDateTZ() でタイムゾーン対応の日時フォーマットを提供
 * ● SSR 時は Asia/Tokyo をデフォルトにして hydration ズレを防止
 */
import React, {
  createContext, useContext, useState,
  useEffect, useCallback, ReactNode,
} from 'react'

export interface AppSettings {
  timezone: string
  language: string
  discord_webhook_url: string
  backup_max_count: string
  metrics_interval_seconds: string
  auto_restart_on_crash: string
}

export interface SettingsContextType {
  settings: AppSettings
  timezone: string
  patchSettings: (patch: Partial<AppSettings>) => void
  formatDateTZ: (iso: string, opts?: Intl.DateTimeFormatOptions) => string
  reload: () => Promise<void>
}

const DEFAULT_SETTINGS: AppSettings = {
  timezone: 'Asia/Tokyo',
  language: 'ja_JP',
  discord_webhook_url: '',
  backup_max_count: '10',
  metrics_interval_seconds: '10',
  auto_restart_on_crash: 'true',
}

const SettingsContext = createContext<SettingsContextType | null>(null)

function getApiBase(): string {
  if (process.env.NEXT_PUBLIC_API_URL) return process.env.NEXT_PUBLIC_API_URL
  if (typeof window === 'undefined') return 'http://localhost:11443'
  return `${window.location.protocol}//${window.location.hostname}:11443`
}

/** Cookies.get をブラウザ環境のみで安全に実行 */
function getToken(): string {
  if (typeof document === 'undefined') return ''
  try {
    // js-cookie の Cookies.get を使わず直接 document.cookie をパース
    // これにより SSR 時の import 副作用を回避
    const match = document.cookie.match(/(?:^|;\s*)token=([^;]*)/)
    return match ? decodeURIComponent(match[1]) : ''
  } catch {
    return ''
  }
}

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = useState<AppSettings>(DEFAULT_SETTINGS)
  const [mounted,  setMounted]  = useState(false)

  const reload = useCallback(async () => {
    const token = getToken()
    if (!token) return
    try {
      const res = await fetch(`${getApiBase()}/api/settings/`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.ok) {
        const data = await res.json()
        setSettings(prev => ({ ...prev, ...data }))
      }
    } catch {}
  }, [])

  useEffect(() => {
    setMounted(true)
    reload()
  }, [reload])

  const patchSettings = useCallback((patch: Partial<AppSettings>) => {
    setSettings(prev => ({ ...prev, ...patch }))
  }, [])

  // SSR 時は固定値を返してハイドレーションエラーを防ぐ
  const timezone = mounted ? settings.timezone : 'Asia/Tokyo'
  const locale   = (mounted ? settings.language : 'ja_JP').replace('_', '-')

  const formatDateTZ = useCallback((
    iso: string,
    opts?: Intl.DateTimeFormatOptions,
  ): string => {
    if (!iso) return ''
    try {
      const defaultOpts: Intl.DateTimeFormatOptions = {
        timeZone: timezone,
        year:     'numeric',
        month:    '2-digit',
        day:      '2-digit',
        hour:     '2-digit',
        minute:   '2-digit',
        second:   '2-digit',
      }
      return new Date(iso).toLocaleString(locale, { ...defaultOpts, ...opts })
    } catch {
      return new Date(iso).toLocaleString()
    }
  }, [timezone, locale])

  return (
    <SettingsContext.Provider value={{ settings, timezone, patchSettings, formatDateTZ, reload }}>
      {children}
    </SettingsContext.Provider>
  )
}

export function useAppSettings(): SettingsContextType {
  const ctx = useContext(SettingsContext)
  if (!ctx) throw new Error('useAppSettings must be used within SettingsProvider')
  return ctx
}
