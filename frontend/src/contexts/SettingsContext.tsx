'use client';

/**
 * EN: Global settings context providing application-wide configuration, timezone formatting, and brand settings.
 * JA: アプリケーション全体設定、タイムゾーン考慮の日時フォーマット、およびブランド設定を提供するコンテキスト。
 */
import React, {
  createContext, useContext, useState,
  useEffect, useCallback, ReactNode,
} from 'react'
import { settingsApi } from '@/lib/api'
import { getDefaultTimezone, langToBcp47 } from '@/lib/utils'

export interface AppSettings {
  timezone: string
  language: string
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
  timezone: '',
  language: 'ja_JP',
  backup_max_count: '10',
  metrics_interval_seconds: '10',
  auto_restart_on_crash: 'true',
}

const SettingsContext = createContext<SettingsContextType | null>(null)

/**
 * EN: Safely read cookie value in browser environment only.
 * JA: ブラウザ環境のみでCookies.getを安全に実行する。
 */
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
  const [browserTz, setBrowserTz] = useState<string>('UTC')
  const [mounted,  setMounted]  = useState(false)

  const reload = useCallback(async () => {
    const token = getToken()
    if (!token) return
    try {
      // EN: Fetch via the axios client (`settingsApi`) so URL normalization and 401 interceptors apply consistently.
      // JA: スラッシュ正規化と 401 インターセプタを統一適用するため `settingsApi` 経由で取得する。
      const res = await settingsApi.get()
      setSettings(prev => ({ ...prev, ...res.data }))
    } catch {}
  }, [])

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setBrowserTz(getDefaultTimezone())
      setMounted(true)
    }, 0)
    void reload()
    return () => window.clearTimeout(timer)
  }, [reload])

  const patchSettings = useCallback((patch: Partial<AppSettings>) => {
    setSettings(prev => ({ ...prev, ...patch }))
  }, [])

  // EN: Use 'UTC' during SSR/hydration, browser IANA timezone prior to backend sync, then configured global timezone.
  // JA: SSR時はハイドレーション整合のため 'UTC'、取得前はブラウザタイムゾーン、取得後は全体設定タイムゾーンを使用する。
  const timezone = !mounted ? 'UTC' : (settings.timezone.trim() || browserTz || 'UTC')
  // EN: Normalize locale tags (including 3-part tags like `zh_Hant_TW`) via `langToBcp47()` to prevent `Intl.DateTimeFormat` RangeError.
  // JA: `zh_Hant_TW` 等の 3 セグメント言語コードでも `Intl.DateTimeFormat` が失敗しないよう `langToBcp47()` で BCP47 タグへ正規化する。
  const locale   = langToBcp47(mounted ? settings.language : 'ja_JP')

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
      try {
        return new Date(iso).toLocaleString(locale, { timeZone: 'UTC' })
      } catch {
        return iso
      }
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
