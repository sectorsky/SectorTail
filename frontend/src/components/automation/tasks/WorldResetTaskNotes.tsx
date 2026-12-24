'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Short notes about the consequences of the currently selected world reset settings.
 * JA: 選択中のワールドリセット設定によって起こることを伝える短い注意書き。
 */

import { AlertTriangle, Info } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'

interface Props {
  params: Record<string, unknown>
  isBedrock: boolean
}

export default function WorldResetTaskNotes({ params, isBedrock }: Props) {
  const { t } = useI18n()
  const notes: { key: string; warning: boolean }[] = []
  if (isBedrock) notes.push({ key: 'bedrock_note', warning: true })
  else if (params.mode === 'recreate' && params.keep_player_data !== false) {
    notes.push({ key: 'player_position_note', warning: false })
  }
  if (params.backup_enabled === false) notes.push({ key: 'no_backup_warning', warning: true })
  if (params.timing === 'next_start' && params.on_start_failure === 'start') {
    notes.push({ key: 'start_anyway_warning', warning: true })
  }

  return (
    <>
      {notes.map(({ key, warning }) => {
        const Icon = warning ? AlertTriangle : Info
        return (
          <p
            key={key}
            role="note"
            className={`flex items-start gap-2 rounded-2xl border px-3 py-2 text-[11px] leading-relaxed ${
              warning
                ? 'border-amber-200 bg-amber-50 text-amber-700 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-200'
                : 'border-pastel-blue/30 bg-pastel-blue/10 text-gray-600 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300'
            }`}
          >
            <Icon size={14} className="mt-0.5 shrink-0" />
            <span>{t(`automation.world_reset.${key}`)}</span>
          </p>
        )
      })}
    </>
  )
}
