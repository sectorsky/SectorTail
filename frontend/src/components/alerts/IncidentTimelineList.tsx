'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Human-readable alert incident timeline cards with localized detail pills and collapsible raw JSON.
 * JA: 状態遷移・自動対応結果をわかりやすく表示し生 JSON を折りたたみ確認できるインシデントタイムラインカード。
 */

import { useState } from 'react'
import { ChevronDown, ChevronRight, Code2 } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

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
  formatTimestamp: (iso: string | null) => string
}

export default function IncidentTimelineList({ entries, formatTimestamp }: Props) {
  const { t } = useI18n()
  const [expandedIds, setExpandedIds] = useState<Record<string, boolean>>({})

  if (entries.length === 0) {
    return <p className="text-sm text-gray-400 dark:text-gray-500">{t('alerts.timeline_empty')}</p>
  }

  return (
    <ul className="space-y-3">
      {entries.map((e) => {
        const d = e.detail || {}
        const hasDetail = Object.keys(d).length > 0
        const isOpen = Boolean(expandedIds[e.id])
        const chips: string[] = []
        if (d.from && d.to) {
          chips.push(`${t(`alerts.status_${d.from}`)} → ${t(`alerts.status_${d.to}`)}`)
        }
        if (d.action) {
          const actKey = `alerts.action_${d.action}`
          const actLabel = t(actKey) !== actKey ? t(actKey) : String(d.action)
          chips.push(d.result ? `${actLabel}: ${String(d.result)}` : actLabel)
        }
        if (d.decision) {
          chips.push(d.decision === 'approved' ? t('alerts.proposal_approve_btn') : t('alerts.proposal_reject_btn'))
        }
        if (d.assignee_id !== undefined) {
          chips.push(`${t('alerts.assignee')}: ${d.assignee_id || t('alerts.assignee_none')}`)
        }
        if (d.reason) {
          chips.push(String(d.reason))
        }

        return (
          <li
            key={e.id}
            className="rounded-2xl border border-pastel-blue/25 bg-white/75 p-3 dark:border-dream-border dark:bg-dream-bg/50"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-full bg-pastel-blue/20 px-2.5 py-0.5 text-[11px] font-black text-gray-700 dark:bg-dream-neon-blue/20 dark:text-gray-100">
                  {t(`alerts.entry_${e.entry_type}`)}
                </span>
                {e.actor && (
                  <span className="text-xs font-bold text-gray-500 dark:text-gray-300">{e.actor}</span>
                )}
              </div>
              <span className="text-[11px] text-gray-400 dark:text-gray-400">{formatTimestamp(e.created_at)}</span>
            </div>

            {e.body && (
              <p className="mt-1.5 whitespace-pre-wrap break-words text-sm font-semibold text-gray-700 dark:text-gray-200">{e.body}</p>
            )}

            {chips.length > 0 && (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {chips.map((chip, idx) => (
                  <span key={idx} className="rounded-lg bg-gray-100 px-2 py-0.5 text-xs font-bold text-gray-600 dark:bg-dream-surface dark:text-gray-300">
                    {chip}
                  </span>
                ))}
              </div>
            )}

            {hasDetail && (
              <div className="mt-2">
                <button
                  type="button"
                  onClick={() => setExpandedIds((prev) => ({ ...prev, [e.id]: !prev[e.id] }))}
                  className="inline-flex items-center gap-1 text-[11px] font-bold text-blue-600 hover:underline dark:text-dream-neon-blue"
                >
                  <Code2 size={12} />
                  <span>{t('alerts.timeline_raw_json')}</span>
                  {isOpen ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
                </button>
                {isOpen && (
                  <pre className="mt-1.5 max-h-40 overflow-auto rounded-xl bg-gray-900/90 p-2 text-[11px] text-gray-100">
                    {JSON.stringify(d, null, 2)}
                  </pre>
                )}
              </div>
            )}
          </li>
        )
      })}
    </ul>
  )
}
