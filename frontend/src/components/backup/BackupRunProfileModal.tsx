'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Asks which settings to use when a server has more than one set of backup settings.
 * JA: バックアップの設定が複数あるときに、どれを使って保存するかを選ぶダイアログ。
 */
import ChoiceCard from '@/components/ui/ChoiceCard'
import Dialog from '@/components/ui/Dialog'
import { useI18n } from '@/contexts/I18nContext'
import type { BackupProfile } from '@/types'

interface Props {
  profiles: BackupProfile[]
  onClose: () => void
  onRun: (profileId: string) => void
}

export default function BackupRunProfileModal({ profiles, onClose, onRun }: Props) {
  const { t } = useI18n()
  const preset = (profile: BackupProfile) => t(`backup.compression_preset_${profile.compression_preset === 'store' ? 'none' : profile.compression_preset || 'medium'}`)
  return (
    <Dialog open onClose={onClose} size="sm" title={t('backup.select_profile_title')} description={t('backup.select_profile_desc')}>
      <div className="space-y-2.5">
        {profiles.map((profile) => (
          <ChoiceCard key={profile.id} onSelect={() => onRun(profile.id)} title={profile.name} description={`${profile.format} (${preset(profile)})`} />
        ))}
        {profiles.length === 0 && <p className="py-6 text-center text-sm font-semibold text-gray-600 dark:text-gray-300">{t('backup.no_profiles')}</p>}
      </div>
    </Dialog>
  )
}
