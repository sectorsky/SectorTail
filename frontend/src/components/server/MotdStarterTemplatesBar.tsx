'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Starter MOTD template selector with overwrite confirmation when the editor already contains text.
 * JA: 入力済み時の上書き確認を備えた MOTD スターターテンプレート選択バー。
 */

import { useState } from 'react'
import { Sparkles } from 'lucide-react'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import { useI18n } from '@/contexts/I18nContext'

interface MotdStarterTemplate {
  id: 'survival' | 'maintenance' | 'event'
  labelKey: string
  value: string
}

const MOTD_STARTER_TEMPLATES: readonly MotdStarterTemplate[] = [
  {
    id: 'survival',
    labelKey: 'motd_editor.starter_survival',
    value: '§b§lWelcome to Survival Server!\n§7Have fun and follow the rules.',
  },
  {
    id: 'maintenance',
    labelKey: 'motd_editor.starter_maintenance',
    value: '§c§lScheduled Maintenance\n§ePlease check back shortly.',
  },
  {
    id: 'event',
    labelKey: 'motd_editor.starter_event',
    value: '§d§lSeasonal Event Live Now!\n§aJoin today for limited rewards.',
  },
] as const

export default function MotdStarterTemplatesBar({
  currentText,
  onApply,
}: {
  currentText: string
  onApply: (next: string) => void
}) {
  const { t } = useI18n()
  const [pending, setPending] = useState<MotdStarterTemplate | null>(null)

  const handleClick = (tpl: MotdStarterTemplate) => {
    if (currentText.trim()) {
      setPending(tpl)
      return
    }
    onApply(tpl.value)
  }

  return (
    <div className="mb-3 rounded-2xl border border-pastel-blue/30 bg-pastel-blue/5 p-2.5 dark:border-dream-border dark:bg-dream-bg/40">
      <p className="mb-1.5 flex items-center gap-1 text-[11px] font-black text-gray-600 dark:text-gray-300">
        <Sparkles size={12} className="text-pastel-pink dark:text-dream-neon-pink" />
        <span>{t('motd_editor.starter_title')}</span>
      </p>
      <div className="flex flex-wrap gap-1.5">
        {MOTD_STARTER_TEMPLATES.map((tpl) => (
          <button
            key={tpl.id}
            type="button"
            onClick={() => handleClick(tpl)}
            className="rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 text-[11px] font-bold text-gray-700 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
          >
            {t(tpl.labelKey)}
          </button>
        ))}
      </div>

      <ConfirmActionModal
        open={pending !== null}
        title={t('motd_editor.starter_overwrite_title')}
        description={t('motd_editor.starter_overwrite_desc')}
        confirmLabel={t('motd_editor.starter_overwrite_confirm')}
        tone="warning"
        zIndexClass="z-[70]"
        onConfirm={() => {
          if (pending) onApply(pending.value)
          setPending(null)
        }}
        onCancel={() => setPending(null)}
      />
    </div>
  )
}
