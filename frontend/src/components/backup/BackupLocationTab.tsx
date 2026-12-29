'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Where a backup is saved: locally, elsewhere, or both. Further choices appear below the cards instead of inside
 *     them, which leaves them the full width on a phone.
 * JA: バックアップを保存する場所。ローカル、別の場所、その両方から選ぶ。追加の選択肢はカードの中ではなく下に並べ、
 *     スマホでも横幅いっぱいに使えるようにする。
 */
import { useEffect, useRef } from 'react'
import BackupStorageTargetsEditor from '@/components/backup/BackupStorageTargetsEditor'
import DirectWriteOptions from '@/components/backup/DirectWriteOptions'
import ChoiceCard from '@/components/ui/ChoiceCard'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import type { BackupProfileForm } from '@/hooks/useBackupProfileForm'
import { relaySourceId, type BackupLocation } from '@/lib/backupLocation'
import type { BackupProfile } from '@/types'

const LOCATIONS: BackupLocation[] = ['local', 'both', 'external']

interface Props {
  form: BackupProfileForm
  serverId: string
  profile: BackupProfile | null
}

export default function BackupLocationTab({ form, serverId, profile }: Props) {
  const { t } = useI18n()
  const { location, writeMode, format, directTypes } = form
  const external = location === 'external'
  const settings = { location, writeMode, format, targets: form.storageTargets, directTypes }

  // EN: The message may be outside the visible area when save is pressed, so bring it to the user.
  // JA: 保存を押したとき、問題の説明は見えない位置にあることがあるため、そこまで移動する。
  const root = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (form.problemRequests > 0) root.current?.querySelector('[role="alert"]')?.scrollIntoView({ block: 'center', behavior: 'smooth' })
  }, [form.problemRequests])

  return (
    <div ref={root} className="space-y-6">
      <section className="space-y-2.5">
        <h3 id="backup-location-title" className="text-base font-extrabold text-gray-800 dark:text-white">{t('backup.location_title')}</h3>
        <p className="text-sm text-gray-600 dark:text-gray-300">{t('backup.location_local_note')}</p>
        <div role="radiogroup" aria-labelledby="backup-location-title" className="space-y-2.5">
          {LOCATIONS.map((value) => (
            <ChoiceCard key={value} selected={location === value} onSelect={() => form.setLocation(value)} title={t(`backup.location_${value}`)} description={t(`backup.location_${value}_desc`)} />
          ))}
        </div>
        {location === 'local' && form.storageTargets.length > 0 && (
          <p className="text-sm text-gray-600 dark:text-gray-300">{t('backup.location_kept_note')}</p>
        )}
      </section>

      {external && <DirectWriteOptions form={form} />}

      {location !== 'local' && (
        <section className="space-y-3">
          <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('backup.places_title')}</h3>
          {form.problemRequests > 0 && form.problems.includes('no_place') && (
            <p role="alert" className="rounded-2xl bg-red-50 px-4 py-3 text-sm font-bold text-red-700 dark:bg-red-500/10 dark:text-red-200">{t('backup.location_problem_none')}</p>
          )}
          <BackupStorageTargetsEditor
            value={form.storageTargets}
            onChange={form.setStorageTargets}
            serverId={serverId}
            profileId={profile?.id || null}
            relaySourceId={relaySourceId(settings)}
            externalOnly={profile?.external_only_by_target ?? {}}
            onPersistDraft={form.persistDraft}
            onForgetConnection={form.forgetConnection}
          />
        </section>
      )}

      {location !== 'local' && (
        <section className="space-y-4">
          {external
            ? <p className="text-sm text-gray-600 dark:text-gray-300">{t('backup.external_retention_note')}</p>
            : <Switch checked={form.remoteRetentionEnabled} onChange={form.setRemoteRetentionEnabled} label={t('backup.remote_retention_label')} description={t('backup.remote_retention_hint')} />}
          <Switch checked={form.verifyReadback} onChange={form.setVerifyReadback} label={t('backup.verify_readback')} description={t('backup.verify_readback_hint')} />
        </section>
      )}
    </div>
  )
}
