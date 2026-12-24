'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Example server messages. Asks before replacing text that is already there.
 * JA: 紹介文の見本。すでに入力がある場合は、置き換える前に確認する。
 */

import { useState } from 'react'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import { useI18n } from '@/contexts/I18nContext'

const EXAMPLES = ['survival', 'maintenance', 'event'] as const
type Example = (typeof EXAMPLES)[number]

interface MotdStarterTemplatesBarProps {
  currentText: string
  onApply: (next: string) => void
}

export default function MotdStarterTemplatesBar({ currentText, onApply }: MotdStarterTemplatesBarProps) {
  const { t } = useI18n()
  const [pending, setPending] = useState<Example | null>(null)
  const apply = (example: Example) => onApply(t(`motd_editor.starter_${example}_text`))

  return (
    <div>
      <p className="mb-2 text-sm font-bold text-gray-700 dark:text-gray-100">{t('motd_editor.starter_title')}</p>
      <div className="flex flex-wrap gap-2">
        {EXAMPLES.map((example) => (
          <button
            key={example}
            type="button"
            onClick={() => (currentText.trim() ? setPending(example) : apply(example))}
            className="btn-plain min-h-10 px-3.5 text-sm"
          >
            {t(`motd_editor.starter_${example}`)}
          </button>
        ))}
      </div>

      <ConfirmActionModal
        open={pending !== null}
        title={t('motd_editor.starter_overwrite_title')}
        description={t('motd_editor.starter_overwrite_desc')}
        confirmLabel={t('motd_editor.starter_overwrite_confirm')}
        tone="warning"
        zIndexClass="z-[60]"
        onConfirm={() => {
          if (pending) apply(pending)
          setPending(null)
        }}
        onCancel={() => setPending(null)}
      />
    </div>
  )
}
