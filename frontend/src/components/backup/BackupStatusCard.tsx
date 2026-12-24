'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Answers "is my world safe?": when it was last saved, whether that happens on its own, and a button to save now.
 * JA: 「ワールドは守られているか」に答えるカード。最後に保存した日時と、自動で保存されるかを示し、すぐに保存もできる。
 */
import { useState } from 'react'
import Link from 'next/link'
import { ArchiveRestore, CheckCircle2, CircleAlert, Save } from 'lucide-react'
import AutoBackupDialog from '@/components/server/care/AutoBackupDialog'
import SectionCard from '@/components/ui/SectionCard'
import { useAppSettings } from '@/contexts/SettingsContext'
import { useI18n } from '@/contexts/I18nContext'
import { useAutoBackups } from '@/hooks/useAutoBackups'
import type { Backup } from '@/types'

interface BackupStatusCardProps {
  serverId: string
  serverType: string | undefined
  latest: Backup | undefined
  loading: boolean
  canCreate: boolean
  saving: boolean
  onSaveNow: () => void
}

export default function BackupStatusCard({ serverId, serverType, latest, loading, canCreate, saving, onSaveNow }: BackupStatusCardProps) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const { automations, canSetUp, reload } = useAutoBackups(serverId)
  const [asking, setAsking] = useState(false)
  const automatic = Boolean(automations?.length)

  return (
    <SectionCard
      title={t('backup.status_title')}
      icon={ArchiveRestore}
      actions={canCreate && (
        <button type="button" onClick={onSaveNow} disabled={saving} className="btn-puffy inline-flex min-h-12 items-center gap-2 px-5 text-base disabled:opacity-60">
          <Save size={18} aria-hidden="true" /> {saving ? t('backup.creating') : t('server_detail.backup_create_btn')}
        </button>
      )}
    >
      <p className="text-base font-bold leading-relaxed text-gray-800 dark:text-white sm:text-lg">
        {loading ? t('server_detail.backup_loading') : latest ? t('backup.status_last', { time: formatDateTZ(latest.created_at) }) : t('backup.status_never')}
      </p>
      {automations !== null && (
        <div className="flex flex-wrap items-center gap-3 rounded-3xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
          {automatic
            ? <CheckCircle2 size={20} aria-hidden="true" className="shrink-0 text-emerald-700 dark:text-dream-neon-green" />
            : <CircleAlert size={20} aria-hidden="true" className="shrink-0 text-amber-700 dark:text-amber-200" />}
          <p className="min-w-0 flex-1 basis-48 text-sm font-semibold text-gray-700 dark:text-gray-200">
            {automatic ? t('backup.status_auto', { names: automations.map((item) => item.name).join(t('ui.list_separator')) }) : t('care.backup_off')}
          </p>
          {automatic
            ? <Link href={`/servers/${encodeURIComponent(serverId)}/automation`} className="btn-plain inline-flex min-h-11 items-center px-4 text-sm">{t('care.change')}</Link>
            : canSetUp && <button type="button" onClick={() => setAsking(true)} className="btn-plain min-h-11 px-4 text-sm">{t('backup.status_auto_start')}</button>}
        </div>
      )}
      {asking && <AutoBackupDialog serverId={serverId} serverType={serverType} onClose={() => setAsking(false)} onDone={() => void reload()} />}
    </SectionCard>
  )
}
