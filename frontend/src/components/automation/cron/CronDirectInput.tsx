'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Cron direct expression input editor with seconds and year extension support.
 * JA: 秒および年の拡張フィールドに対応した Cron 式直接入力エディター。
 */

import { useI18n } from '@/contexts/I18nContext'

interface Props {
  cron: string
  seconds: string
  year: string
  timezone: string
  onChange: (next: { cron: string; seconds: string; year: string; timezone: string }) => void
}

const INPUT_CLS =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

export default function CronDirectInput({ cron, seconds, year, timezone, onChange }: Props) {
  const { t } = useI18n()
  return (
    <div className="space-y-3">
      <div>
        <label className="mb-1 block text-xs font-bold text-gray-500">{t('automation.cron_label')}</label>
        <input
          value={cron}
          onChange={(e) => onChange({ cron: e.target.value, seconds, year, timezone })}
          className={`${INPUT_CLS} font-mono`}
          placeholder="0 3 * * *"
        />
        <p className="mt-1 text-xs text-gray-400">{t('automation.cron_help')}</p>
      </div>
      <div className="grid gap-3 md:grid-cols-2">
        <div>
          <label className="mb-1 block text-xs font-bold text-gray-500">{t('automation.cron_field.second')}</label>
          <input
            value={seconds}
            onChange={(e) => onChange({ cron, seconds: e.target.value, year, timezone })}
            className={`${INPUT_CLS} font-mono`}
            placeholder="0"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-bold text-gray-500">{t('automation.cron_field.year')}</label>
          <input
            value={year}
            onChange={(e) => onChange({ cron, seconds, year: e.target.value, timezone })}
            className={`${INPUT_CLS} font-mono`}
            placeholder="*"
          />
        </div>
      </div>
      {/*
        EN: Timezone selection is unified in TimezonePicker; provide a guidance hint here.
        JA: タイムゾーン設定は共通の TimezonePicker に集約されているため、設定場所を案内するヒントを表示。
      */}
      <p className="text-xs text-gray-400">
        {t('automation.cron_timezone_moved_hint')}
      </p>
    </div>
  )
}
