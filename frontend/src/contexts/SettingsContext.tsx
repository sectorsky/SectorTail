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
import { langToBcp47 } from '@/lib/utils'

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
  timezone: 'Asia/Tokyo',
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
  const [mounted,  setMounted]  = useState(false)

  const reload = useCallback(async () => {
    const token = getToken()
    if (!token) return
    try {
      //  生 fetch を廃止し axios クライアント (settingsApi) に統一。
      // これにより  のスラッシュ自動除去と  の 401 インターセプタ
      // (セッション切れ時の正規ログアウト遷移) の保護対象になる。
      const res = await settingsApi.get()
      setSettings(prev => ({ ...prev, ...res.data }))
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
  // [今回修正] lang.replace('_', '-') は最初の 1 個しか置換しないため
  // zh_Hant_TW のような 3 セグメントコードで不正タグとなり、
  // Intl.DateTimeFormat が RangeError → フォーマット連動が無効化されていた。
  // langToBcp47() で全区切りを正規化し、不正値は 'ja-JP' に倒す。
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
