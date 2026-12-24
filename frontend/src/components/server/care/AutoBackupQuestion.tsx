'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Decides when automatic backups run from one everyday question instead of schedule settings.
 * JA: スケジュールの設定ではなく、普段の使い方についての 1 つの質問から、自動バックアップの時期を決める。
 */
import ChoiceCard from '@/components/ui/ChoiceCard'
import { useI18n } from '@/contexts/I18nContext'
import type { AutoBackupMode } from '@/lib/autoBackup'

export default function AutoBackupQuestion({ value, onChange }: { value: AutoBackupMode; onChange: (mode: AutoBackupMode) => void }) {
  const { t } = useI18n()
  return (
    <div role="radiogroup" aria-label={t('care.night_question')} className="space-y-2.5">
      <p className="text-base font-extrabold text-gray-800 dark:text-white">{t('care.night_question')}</p>
      <ChoiceCard selected={value === 'nightly'} onSelect={() => onChange('nightly')} title={t('care.night_yes')} description={t('care.night_yes_desc')} />
      <ChoiceCard selected={value === 'after_play'} onSelect={() => onChange('after_play')} title={t('care.night_no')} description={t('care.night_no_desc')} />
    </div>
  )
}
