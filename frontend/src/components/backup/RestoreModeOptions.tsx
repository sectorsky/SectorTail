'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Options that change how a restore treats files and a running server.
 * JA: 今あるファイルや、動いているサーバーの扱いを変える、復元のくわしい設定。
 */
import AdvancedSection from '@/components/ui/AdvancedSection'
import ChoiceCard from '@/components/ui/ChoiceCard'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'

export interface RestoreMode {
  overwrite: boolean
  autoStop: boolean
  force: boolean
}

interface Props {
  value: RestoreMode
  onChange: (value: RestoreMode) => void
}

export default function RestoreModeOptions({ value, onChange }: Props) {
  const { t } = useI18n()
  return (
    <AdvancedSection contents={[t('backup.restore_extra_files'), t('backup.opt_auto_stop'), t('backup.opt_force')]}>
      <div role="radiogroup" aria-label={t('backup.restore_extra_files')} className="space-y-2.5">
        <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('backup.restore_extra_files')}</h3>
        <ChoiceCard selected={value.overwrite} onSelect={() => onChange({ ...value, overwrite: true })} title={t('backup.restore_mode_overwrite')} description={t('backup.restore_mode_overwrite_desc')} />
        <ChoiceCard selected={!value.overwrite} onSelect={() => onChange({ ...value, overwrite: false })} title={t('backup.restore_mode_clean')} description={t('backup.restore_mode_clean_desc')} />
      </div>
      <Switch checked={value.autoStop} onChange={(autoStop) => onChange({ ...value, autoStop })} label={t('backup.opt_auto_stop')} />
      <Switch checked={value.force} onChange={(force) => onChange({ ...value, force })} label={t('backup.opt_force')} description={t('backup.opt_force_desc')} />
    </AdvancedSection>
  )
}
