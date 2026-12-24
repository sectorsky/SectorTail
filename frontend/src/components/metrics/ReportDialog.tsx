'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Daily and weekly reports in a dialog, for places where a menu entry opens them.
 * JA: 1 日分・1 週間分のレポートを選ぶダイアログ。メニューの項目から開く場所で使う。
 */
import { useReport } from '@/components/metrics/useReport'
import Dialog from '@/components/ui/Dialog'
import { useI18n } from '@/contexts/I18nContext'

interface ReportDialogProps {
  serverId: string
  timezone: string
  onClose: () => void
}

export default function ReportDialog({ serverId, timezone, onClose }: ReportDialogProps) {
  const { t } = useI18n()
  const { busy, choices, preview } = useReport({ serverId, timezone, onDone: onClose })
  if (preview) return preview

  return (
    <Dialog open onClose={onClose} title={t('analytics.report_title')} description={t('analytics.report_dialog_hint')}>
      <div className="grid gap-2.5 pt-1 sm:grid-cols-2">
        {choices.map(({ key, label, icon: Icon, onSelect }) => (
          <button key={key} type="button" disabled={busy} onClick={onSelect} className="btn-plain inline-flex min-h-12 items-center gap-2.5 px-4 text-left text-sm disabled:opacity-50">
            <Icon size={18} aria-hidden="true" className="shrink-0 text-blue-600 dark:text-dream-neon-blue" /> {label}
          </button>
        ))}
      </div>
      <p role="status" className="min-h-6 pt-3 text-sm font-medium text-gray-700 dark:text-gray-200">{busy && t('analytics.report_preparing')}</p>
    </Dialog>
  )
}
