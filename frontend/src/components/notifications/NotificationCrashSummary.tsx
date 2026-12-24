'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Crash cause and suspects shown inside a server_crash notification card.
 * JA: server_crash 通知カード内に推定原因と候補を表示するコンポーネント。
 */

import Link from 'next/link'
import { ExternalLink } from 'lucide-react'

import type { NotificationItem } from './notificationHelpers'

interface NotificationCrashSummaryProps {
  notif: NotificationItem
  rest: Record<string, any>
  t: (k: string, p?: any) => string
  onClose: () => void
}

export default function NotificationCrashSummary({ notif, rest, t, onClose }: NotificationCrashSummaryProps) {
  if (notif.type !== 'server_crash') return null
  const suspects = Array.isArray(rest.suspects) ? rest.suspects.map(String) : []
  return (
    <div className="space-y-0.5 text-xs text-gray-600 dark:text-gray-300">
      {typeof rest.category === 'string' && (
        <p>
          <span className="font-bold">{t('crash.probable_cause')}:</span> {t(`crash.category.${rest.category}`)}
        </p>
      )}
      {suspects.length > 0 && (
        <p className="break-all">
          <span className="font-bold">{t('crash.suspects')}:</span> {suspects.join(', ')}
        </p>
      )}
      {notif.server_id && (
        <Link
          href={`/servers/${notif.server_id}`}
          onClick={(ev) => { ev.stopPropagation(); onClose() }}
          className="inline-flex items-center gap-1 text-[11px] font-bold text-blue-500 hover:underline dark:text-blue-300"
        >
          <ExternalLink size={11} /> {t('notifications.crash_open_server')}
        </Link>
      )}
    </div>
  )
}
