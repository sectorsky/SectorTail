'use client'
/**
 * SettingsContext — アプリ全体設定（タイムゾーン等）をグローバルに配信
 *
 * ● バックエンド /api/settings/ から設定を取得してキャッシュ
 * ● 設定画面で変更した値をリアルタイムに全コンポーネントへ反映
 * ● formatDateTZ() でタイムゾーン対応の日時フォーマットを提供
 * ● SSR 時は Asia/Tokyo をデフォルトにして hydration ズレを防止
 */
import React, {
  createContext, useContext, useState,
  useEffect, useCallback, ReactNode,
} from 'react'
import Cookies from 'js-cookie'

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
  /** 現在有効なタイムゾーン文字列 (例: "Asia/Tokyo") */
  timezone: string
  /** 設定を部分的に上書き (ローカルステートのみ: 保存は別途 API へ) */
  patchSettings: (patch: Partial<AppSettings>) => void
  /** ISO 8601 文字列をタイムゾーン設定に従いフォーマット */
  formatDateTZ: (iso: string, opts?: Intl.DateTimeFormatOptions) => string
  /** 設定の再取得 */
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
  if (typeof window === 'undefined') return 'http://localhost:11443'
  if (process.env.NEXT_PUBLIC_API_URL) return process.env.NEXT_PUBLIC_API_URL
  return `${window.location.protocol}//${window.location.hostname}:11443`
}

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = useState<AppSettings>(DEFAULT_SETTINGS)
  const [mounted, setMounted] = useState(false)

  const reload = useCallback(async () => {
    const token = Cookies.get('token')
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

  // ロケール: 言語設定から en_US → 'en-US' / ja_JP → 'ja-JP' 等に変換
  const locale = (mounted ? settings.language : 'ja_JP').replace('_', '-')

  const formatDateTZ = useCallback((
    iso: string,
    opts?: Intl.DateTimeFormatOptions,
  ): string => {
    if (!iso) return ''
    try {
      const defaultOpts: Intl.DateTimeFormatOptions = {
        timeZone: timezone,
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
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
