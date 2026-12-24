'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: What happened with an incident, in order: notices sent, status changes, comments, and actions.
 * JA: トラブルの経過を順に表示する。送ったお知らせ、状態の変化、コメント、行った対応を含む。
 */
import { useState } from 'react'
import { ChevronDown, ChevronRight } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { translateKeySafe } from '@/lib/utils'

export interface IncidentTimelineEntry {
  id: string
  created_at: string | null
  entry_type: string
  actor?: string | null
  body?: string | null
  detail?: Record<string, any> | null
}

interface Props {
  entries: IncidentTimelineEntry[]
  users: { id: string; username: string; display_name?: string }[]
  formatTimestamp: (iso: string | null) => string
}

export default function IncidentTimelineList({ entries, users, formatTimestamp }: Props) {
  const { t } = useI18n()
  const [expandedIds, setExpandedIds] = useState<Record<string, boolean>>({})
  if (entries.length === 0) return <p className="text-sm text-gray-600 dark:text-gray-300">{t('alerts.timeline_empty')}</p>

  const userName = (id: string) => {
    const user = users.find((item) => item.id === id)
    return user?.display_name || user?.username || id
  }
  const factsOf = (detail: Record<string, any>): string[] => {
    const facts: string[] = []
    if (detail.from && detail.to) facts.push(`${t(`alerts.status_${detail.from}`)} → ${t(`alerts.status_${detail.to}`)}`)
    if (detail.action) {
      const action = translateKeySafe(t, `alerts.action_${detail.action}`, String(detail.action))
      facts.push(detail.result ? `${action}: ${translateKeySafe(t, `alerts.result_${detail.result}`, String(detail.result))}` : action)
    }
    if (detail.decision) facts.push(t(detail.decision === 'approved' ? 'alerts.decided_approved' : 'alerts.decided_rejected'))
    if (detail.assignee_id !== undefined) facts.push(`${t('alerts.assignee')}: ${detail.assignee_id ? userName(String(detail.assignee_id)) : t('alerts.assignee_none')}`)
    if (detail.reason) facts.push(String(detail.reason))
    return facts
  }

  return (
    <ol className="space-y-4 border-l-2 border-pastel-blue/50 pl-5 dark:border-dream-border">
      {entries.map((entry) => {
        const detail = entry.detail || {}
        const facts = factsOf(detail)
        const expanded = Boolean(expandedIds[entry.id])
        return (
          <li key={entry.id} className="relative space-y-1">
            <span aria-hidden="true" className="absolute -left-[1.72rem] top-1.5 h-3 w-3 rounded-full border-2 border-white bg-blue-400 dark:border-dream-surface dark:bg-dream-neon-blue" />
            <p className="flex flex-wrap items-baseline gap-x-2.5 text-sm">
              <span className="font-bold text-gray-800 dark:text-white">{t(`alerts.entry_${entry.entry_type}`)}</span>
              {entry.actor && <span className="text-gray-700 dark:text-gray-200">{entry.actor}</span>}
              <time className="text-xs tabular-nums text-gray-600 dark:text-gray-300">{formatTimestamp(entry.created_at)}</time>
            </p>
            {entry.body && <p className="whitespace-pre-wrap break-words text-sm text-gray-700 dark:text-gray-200">{entry.body}</p>}
            {facts.length > 0 && <p className="break-words text-sm text-gray-700 dark:text-gray-200">{facts.join(' ・ ')}</p>}
            {Object.keys(detail).length > 0 && (
              <>
                <button
                  type="button"
                  aria-expanded={expanded}
                  onClick={() => setExpandedIds((current) => ({ ...current, [entry.id]: !current[entry.id] }))}
                  className="inline-flex min-h-8 items-center gap-1 text-xs font-bold text-blue-700 hover:underline dark:text-dream-neon-blue"
                >
                  {expanded ? <ChevronDown size={14} aria-hidden="true" /> : <ChevronRight size={14} aria-hidden="true" />}
                  {t('alerts.timeline_raw_json')}
                </button>
                {expanded && (
                  <pre className="max-h-48 overflow-auto rounded-2xl bg-pastel-blue/15 p-3 font-mono text-xs text-gray-700 dark:bg-dream-bg dark:text-gray-200">{JSON.stringify(detail, null, 2)}</pre>
                )}
              </>
            )}
          </li>
        )
      })}
    </ol>
  )
}
