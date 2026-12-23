'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server page card explaining the latest crash, whether automatic starts are blocked, and what to do next.
 * JA: 直近のクラッシュの内容、自動起動の遮断状況、および次に行う操作を案内するサーバー画面のカード。
 */

import Link from 'next/link'
import { FileText, Package, Play, ServerCrash, ShieldOff } from 'lucide-react'

import CrashAnalysisDetails from '@/components/crash/CrashAnalysisDetails'
import { useI18n } from '@/contexts/I18nContext'
import { useServerCrashes } from '@/hooks/useServerCrashes'
import { isProxyServerType } from '@/lib/serverTypes'
import { formatDate, formatUptime } from '@/lib/utils'
import type { MinecraftServer, ServerCrashOverview } from '@/types'

// EN: A server that restarted successfully still shows its crash for a day, then the card disappears.
// JA: 自動再起動に成功した場合も 1 日間はクラッシュの内容を表示し、その後カードを非表示にする。
const RECENT_CRASH_MS = 24 * 60 * 60 * 1000

const LINK_CLS =
  'inline-flex items-center gap-1.5 rounded-2xl border border-pastel-blue/50 bg-white px-3.5 py-2 text-xs font-bold text-gray-700 shadow-btn transition-all hover:-translate-y-0.5 hover:bg-pastel-blue/15 disabled:opacity-50 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200'

interface ServerCrashCardProps {
  server: MinecraftServer
  canRead: boolean
  canStart: boolean
  canReadFiles: boolean
  busy: boolean
  timezone: string
  locale: string
  onStart: () => void
  onGuardReset: () => void
}

function GuardNotice({ guard }: { guard: ServerCrashOverview['guard'] }) {
  const { t } = useI18n()
  if (guard.state === 'closed') return null
  const open = guard.state === 'open'
  return (
    <div className="rounded-2xl border border-amber-200 bg-pastel-yellow/35 p-3 text-sm text-gray-700 shadow-xs dark:border-amber-700/50 dark:bg-amber-900/20 dark:text-gray-200">
      <p className="font-black text-amber-800 dark:text-dream-neon-yellow">
        {t(open ? 'crash.guard.open_title' : 'crash.guard.half_open_title')}
      </p>
      {open && guard.reason && (
        <p>{t(`crash.guard.reason.${guard.reason}`, { minutes: guard.window_minutes, max: guard.max_restarts })}</p>
      )}
      <p>{t(open ? 'crash.guard.open_hint' : 'crash.guard.half_open_desc')}</p>
    </div>
  )
}

export default function ServerCrashCard({
  server,
  canRead,
  canStart,
  canReadFiles,
  busy,
  timezone,
  locale,
  onStart,
  onGuardReset,
}: ServerCrashCardProps) {
  const { t } = useI18n()
  const { overview, fetchedAt, resetting, resetGuard } = useServerCrashes({
    serverId: server.id,
    enabled: canRead,
    status: server.status,
    guardState: server.crash_guard_state,
  })

  const latest = overview?.items?.[0]
  if (!overview || !latest) return null
  const { guard } = overview
  const stopped = server.status === 'crashed' || server.status === 'stopped'
  // EN: Same prerequisites as the start button in the page header, which also explains what is missing.
  // JA: 画面上部の起動ボタンと同じ前提条件。不足している内容は上部のボタンで案内する。
  const launchable = Boolean(server.jar_ready) && (server.eula_accepted || isProxyServerType(server.server_type))
  const recent = fetchedAt - new Date(latest.occurred_at).getTime() < RECENT_CRASH_MS
  if (guard.state === 'closed' && server.status !== 'crashed' && !recent) return null

  const earlier = overview.items.slice(1)
  const handleReset = async () => {
    await resetGuard()
    onGuardReset()
  }

  return (
    <section
      aria-label={t('crash.title')}
      className="card-puffy space-y-4 border-2 border-red-200 p-6 dark:border-red-900/50"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-lg font-black text-gray-800 dark:text-white">
          <ServerCrash size={20} className="text-red-500 dark:text-red-400" />
          {t('crash.title')}
        </h3>
        <p className="text-xs font-bold text-gray-500 dark:text-gray-400">
          {t('crash.occurred_at')}: {formatDate(latest.occurred_at, timezone, locale)}
          {latest.exit_code != null && ` · ${t('crash.exit_code')}: ${latest.exit_code}`}
          {latest.uptime_seconds != null && ` · ${t('crash.uptime')}: ${formatUptime(latest.uptime_seconds, t)}`}
        </p>
      </div>

      <GuardNotice guard={guard} />
      <CrashAnalysisDetails analysis={latest} />

      <div className="flex flex-wrap items-center gap-2">
        {canStart && stopped && (
          <button
            type="button"
            onClick={onStart}
            disabled={busy || resetting || !launchable}
            className="btn-puffy btn-puffy-green inline-flex items-center gap-1.5 px-4 py-2 text-xs disabled:opacity-50"
          >
            <Play size={13} /> {t('crash.start_server')}
          </button>
        )}
        <Link
          href={`/servers/${server.id}/logs${latest.source_log_id ? `?log=${encodeURIComponent(latest.source_log_id)}` : ''}`}
          className={LINK_CLS}
        >
          <FileText size={13} /> {t('crash.open_report')}
        </Link>
        {canReadFiles && latest.suspects.length > 0 && (
          <Link href={`/servers/${server.id}/mods`} className={LINK_CLS}>
            <Package size={13} /> {t('crash.open_mods')}
          </Link>
        )}
        {canStart && guard.state === 'open' && (
          <button type="button" onClick={() => void handleReset()} disabled={busy || resetting} className={LINK_CLS}>
            <ShieldOff size={13} /> {t('crash.reset')}
          </button>
        )}
      </div>

      {earlier.length > 0 && (
        <details className="text-xs text-gray-600 dark:text-gray-300">
          <summary className="cursor-pointer font-bold">{t('crash.history', { count: earlier.length })}</summary>
          <ul className="mt-2 space-y-1">
            {earlier.map((item) => (
              <li key={item.id} className="flex flex-wrap gap-x-2">
                <span className="font-semibold">{formatDate(item.occurred_at, timezone, locale)}</span>
                <span>{t(`crash.category.${item.category}`)}</span>
                <span className="break-all text-gray-500 dark:text-gray-400">
                  {item.suspects.map((suspect) => suspect.name).join(', ')}
                </span>
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  )
}
