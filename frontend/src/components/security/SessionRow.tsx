'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One signed-in device: what it is, where it connects from, and when it was last used.
 * JA: ログイン中の端末 1 台分。どの端末か、どこからつないでいるか、最後に使ったのはいつかを示す。
 */
import { MonitorSmartphone } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'

export interface SessionInfo {
  jti: string
  ip_address: string
  user_agent: string
  device_info: string
  os_info: string
  browser_info: string
  geo_region: string
  created_at?: string | null
  last_seen_at?: string | null
  expires_at?: string | null
  current: boolean
}

const REGION_KEYS: Record<string, string> = { '': 'sessions.region_unknown', LAN: 'sessions.region_lan', LOOPBACK: 'sessions.region_loopback' }

export default function SessionRow({ session, owner, busy, onSignOut }: { session: SessionInfo; owner?: string; busy: boolean; onSignOut: () => void }) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const device = [session.device_info, session.os_info, session.browser_info].filter(Boolean).join(' / ') || session.user_agent || t('common.unknown')
  const region = REGION_KEYS[session.geo_region ?? ''] ? t(REGION_KEYS[session.geo_region ?? '']) : session.geo_region
  const times = [
    session.last_seen_at && t('sessions.last_seen_at', { time: formatDateTZ(session.last_seen_at) }),
    session.created_at && t('sessions.signed_in_at', { time: formatDateTZ(session.created_at) }),
    session.expires_at && t('sessions.expires_at', { time: formatDateTZ(session.expires_at) }),
  ].filter(Boolean)

  return (
    <li className="flex flex-wrap items-center gap-3 rounded-2xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
      <MonitorSmartphone size={21} aria-hidden="true" className="shrink-0 text-gray-600 dark:text-gray-300" />
      <div className="min-w-0 flex-1 basis-52">
        <p className="flex flex-wrap items-center gap-2 text-sm font-bold text-gray-800 dark:text-white">
          <span className="break-words">{owner ?? device}</span>
          {session.current && <span className="rounded-full bg-green-100 px-2.5 py-0.5 text-xs font-bold text-green-800 dark:bg-green-900/40 dark:text-green-300">{t('sessions.current_badge')}</span>}
        </p>
        <p className="break-words text-sm text-gray-600 dark:text-gray-300">{[owner && device, session.ip_address, region].filter(Boolean).join(' / ')}</p>
        <p className="text-sm text-gray-600 dark:text-gray-300">{times.join(' / ')}</p>
      </div>
      {!session.current && (
        <button type="button" onClick={onSignOut} disabled={busy} className="btn-plain min-h-11 px-4 text-sm text-red-700 disabled:opacity-50 dark:text-red-300">{t('sessions.revoke_btn')}</button>
      )}
    </li>
  )
}
