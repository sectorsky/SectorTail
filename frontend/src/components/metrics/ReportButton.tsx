'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Daily and weekly reports in a menu of their own.
 * JA: 1 日分・1 週間分のレポートを、専用のメニューから選ぶボタン。
 */
import { useReport } from '@/components/metrics/useReport'
import ActionMenu from '@/components/ui/ActionMenu'
import { useI18n } from '@/contexts/I18nContext'

export default function ReportButton({ serverId, timezone }: { serverId: string; timezone: string }) {
  const { t } = useI18n()
  const { busy, choices, preview } = useReport({ serverId, timezone })

  return (
    <>
      <ActionMenu
        showLabel
        label={busy ? t('analytics.report_preparing') : t('analytics.report_title')}
        items={choices.map((choice) => ({ ...choice, disabled: busy }))}
      />
      {preview}
    </>
  )
}
