'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Backup settings: what is saved, where, and how many copies are kept. Each one can also be run right away.
 * JA: バックアップの設定。何を、どこに、何回分残すかを決める。設定ごとに、その場で実行することもできる。
 */
import { Play, Plus, SlidersHorizontal, Sparkles, Trash2 } from 'lucide-react'
import ActionMenu from '@/components/ui/ActionMenu'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { enabledPlaces, parseTargets } from '@/lib/backupLocation'
import { formatBytes } from '@/lib/utils'
import type { BackupProfile } from '@/types'

interface BackupProfilesSectionProps {
  profiles: BackupProfile[]
  loading: boolean
  resolveProfileName: (rawName?: string | null, fallback?: string) => string
  canCreate: boolean
  canDelete: boolean
  creatingRecommended: boolean
  onCreate: () => void
  onCreateRecommended: () => void
  onEdit: (profile: BackupProfile) => void
  onRun: (profile: BackupProfile) => void
  onDelete: (profile: BackupProfile) => void
}

function keepRule(profile: BackupProfile, t: (key: string, params?: Record<string, string | number>) => string): string {
  const limits = [
    profile.max_keep_count > 0 && t('backup.keep_count', { count: profile.max_keep_count }),
    profile.max_keep_count === 0 && t('backup.keep_shared'),
    profile.max_keep_days > 0 && t('backup.keep_days', { days: profile.max_keep_days }),
    profile.max_keep_bytes > 0 && t('backup.keep_size', { size: formatBytes(profile.max_keep_bytes) }),
  ].filter(Boolean)
  return limits.length > 0 ? limits.join(t('ui.list_separator')) : t('backup.keep_all')
}

/** EN: Where these settings save to, in one line. JA: この設定の保存先を 1 行で示す。 */
function placesOf(profile: BackupProfile, t: (key: string) => string): string {
  const targets = enabledPlaces(parseTargets(profile.storage_targets))
  const local = profile.keep_local === false ? [] : [profile.storage_path || t('backup.source_label_local')]
  return [...local, ...targets.map((target) => target.name)].join(t('ui.list_separator'))
}

export default function BackupProfilesSection({ profiles, loading, resolveProfileName, canCreate, canDelete, creatingRecommended, onCreate, onCreateRecommended, onEdit, onRun, onDelete }: BackupProfilesSectionProps) {
  const { t } = useI18n()
  const preset = (profile: BackupProfile) => t(`backup.compression_preset_${profile.compression_preset === 'store' ? 'none' : profile.compression_preset || 'medium'}`)
  return (
    <SectionCard
      title={t('backup.settings_title')}
      icon={SlidersHorizontal}
      description={t('backup.settings_desc')}
      actions={canCreate && (
        <button type="button" onClick={onCreate} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
          <Plus size={17} aria-hidden="true" /> {t('backup.create_profile')}
        </button>
      )}
    >
      {profiles.length === 0 && !loading ? (
        <div className="flex flex-wrap items-center gap-3 rounded-3xl bg-pastel-yellow/45 p-4 dark:bg-dream-neon-yellow/10">
          <Sparkles size={21} aria-hidden="true" className="shrink-0 text-amber-700 dark:text-dream-neon-yellow" />
          <div className="min-w-0 flex-1 basis-56">
            <p className="text-base font-extrabold text-gray-800 dark:text-white">{t('backup.recommended_quick_title')}</p>
            <p className="text-sm text-gray-600 dark:text-gray-300">{t('backup.recommended_quick_desc')}</p>
          </div>
          {canCreate && (
            <button type="button" disabled={creatingRecommended} onClick={onCreateRecommended} className="btn-plain min-h-11 px-4 text-sm disabled:opacity-50">
              {creatingRecommended ? t('common.loading') : t('backup.recommended_quick_btn')}
            </button>
          )}
        </div>
      ) : (
        <ul className="grid gap-3 lg:grid-cols-2">
          {profiles.map((profile) => (
            <li key={profile.id} className="flex flex-wrap items-center gap-3 rounded-3xl surface-inset p-4">
              <div className="min-w-0 flex-1 basis-48">
                <h3 className="break-words text-base font-extrabold text-gray-800 dark:text-white">{resolveProfileName(profile.name)}</h3>
                <p className="text-sm text-gray-600 dark:text-gray-300">{keepRule(profile, t)}</p>
                <p className="break-all text-sm text-gray-600 dark:text-gray-300">
                  {[`${profile.format} (${preset(profile)})`, placesOf(profile, t)].join(t('ui.list_separator'))}
                </p>
              </div>
              <div className="flex shrink-0 items-center gap-3">
                {canCreate && <button type="button" onClick={() => onEdit(profile)} className="btn-plain min-h-11 px-4 text-sm">{t('common.edit')}</button>}
                <ActionMenu
                  items={[
                    { key: 'run', label: t('backup.run_with_this'), icon: Play, onSelect: () => onRun(profile), hidden: !canCreate },
                    { key: 'delete', label: t('common.delete'), icon: Trash2, danger: true, onSelect: () => onDelete(profile), hidden: !canDelete },
                  ]}
                />
              </div>
            </li>
          ))}
        </ul>
      )}
    </SectionCard>
  )
}
