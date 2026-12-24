'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Returns to the version that was saved automatically before the last update.
 * JA: 前回の更新の直前に自動で保存したバージョンへ戻すカード。
 */
import { RotateCcw } from 'lucide-react'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import type { SystemUpdateCheckResponse } from '@/types'

interface RollbackRecoveryCardProps {
  info: SystemUpdateCheckResponse | null
  isBusy: boolean
  onRequestRollback: () => void
}

export default function RollbackRecoveryCard({ info, isBusy, onRequestRollback }: RollbackRecoveryCardProps) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const isContainer = Boolean(info?.is_container)
  const version = !isContainer && info?.can_rollback ? info.last_backup_version : null

  return (
    <SectionCard title={t('update.rollback.title')} icon={RotateCcw} description={t('update.rollback.desc')}>
      {version ? (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
          <div className="min-w-0">
            <p className="text-lg font-black text-gray-800 dark:text-white">v{version}</p>
            {info?.last_backup_at && <p className="text-sm text-gray-600 dark:text-gray-300">{t('update.rollback.backup_created_at', { time: formatDateTZ(info.last_backup_at) })}</p>}
          </div>
          <button type="button" onClick={onRequestRollback} disabled={isBusy} className="btn-plain min-h-11 px-5 text-sm disabled:opacity-50">{t('update.rollback.btn')}</button>
        </div>
      ) : (
        <p className="text-sm font-semibold text-gray-700 dark:text-gray-200">{t(isContainer ? 'update.container.rollback_disabled_desc' : 'update.rollback.no_backup')}</p>
      )}
    </SectionCard>
  )
}
