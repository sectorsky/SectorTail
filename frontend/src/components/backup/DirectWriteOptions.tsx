'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: How a backup that is saved only elsewhere is created, with one-tap fixes for combinations that cannot work.
 * JA: 別の場所にだけ保存するバックアップの作り方。成り立たない組み合わせは、その場で 1 回押すだけで直せるようにする。
 */
import { AlertTriangle } from 'lucide-react'
import { v4 as uuidv4 } from 'uuid'
import ChoiceCard from '@/components/ui/ChoiceCard'
import Field, { INPUT_CLASS, NumberInput } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import type { BackupProfileForm } from '@/hooks/useBackupProfileForm'
import { enabledPlaces, type LocationProblem } from '@/lib/backupLocation'

interface Fix {
  message: string
  label: string
  apply: () => void
}

export default function DirectWriteOptions({ form }: { form: BackupProfileForm }) {
  const { t } = useI18n()
  const direct = form.writeMode === 'direct'
  const stops = form.isBedrock || form.directServerMode === 'stop'

  const addDirectPlace = () => {
    form.setStorageTargets([
      {
        id: uuidv4(), name: `${t('backup.storage_target')} ${form.storageTargets.length + 1}`, storage_type: 'smb', remote_path: '', root_path_or_id: '', priority: 0, is_enabled: true,
        credentials: {}, credentials_json: '{}', auth_state: 'not_configured', last_test_status: 'unknown',
      },
      ...form.storageTargets,
    ])
  }
  const fixes: Partial<Record<LocationProblem, Fix>> = {
    format: { message: t('backup.direct_problem_format'), label: t('backup.direct_fix_format'), apply: () => form.setFormat('zip') },
    order: { message: t('backup.direct_problem_order', { name: enabledPlaces(form.storageTargets)[0]?.name ?? '' }), label: t('backup.direct_fix_order'), apply: form.fixOrder },
    no_direct_place: { message: t('backup.direct_problem_none'), label: t('backup.direct_fix_none'), apply: addDirectPlace },
  }

  return (
    <section className="space-y-2.5">
      <h3 id="backup-write-title" className="text-base font-extrabold text-gray-800 dark:text-white">{t('backup.write_title')}</h3>
      <div role="radiogroup" aria-labelledby="backup-write-title" className="space-y-2.5">
        <ChoiceCard selected={!direct} onSelect={() => form.setWriteMode('staged')} title={t('backup.write_staged')} badge={t('backup.write_staged_badge')} description={t('backup.write_staged_desc')} />
        <ChoiceCard selected={direct} onSelect={() => form.setWriteMode('direct')} title={t('backup.write_direct')} description={t('backup.write_direct_desc')} />
      </div>

      {direct && (
        <div className="space-y-4 pt-2">
          {form.problems.map((problem) => {
            const fix = fixes[problem]
            return fix && (
              <div key={problem} role="alert" className="flex flex-wrap items-center gap-3 rounded-2xl bg-amber-50 px-4 py-3 dark:bg-amber-500/10">
                <AlertTriangle size={18} aria-hidden="true" className="shrink-0 text-amber-700 dark:text-amber-300" />
                <p className="min-w-0 flex-1 basis-52 break-words text-sm font-bold text-amber-800 dark:text-amber-200">{fix.message}</p>
                <button type="button" onClick={fix.apply} className="btn-plain min-h-11 px-4 text-sm">{fix.label}</button>
              </div>
            )
          })}
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t('backup.direct_server')} hint={form.isBedrock ? t('backup.direct_server_bedrock_hint') : undefined}>
              <select value={stops ? 'stop' : 'live'} disabled={form.isBedrock} onChange={(event) => form.setDirectServerMode(event.target.value as 'live' | 'stop')} className={`${INPUT_CLASS} disabled:opacity-60`}>
                <option value="live">{t('backup.direct_server_live')}</option>
                <option value="stop">{t('backup.direct_server_stop')}</option>
              </select>
            </Field>
            {!stops && (
              <Field label={t('backup.freeze_limit')} hint={t('backup.freeze_limit_hint')}>
                <NumberInput value={form.freezeLimit} onCommit={form.setFreezeLimit} min={1} max={120} fallback={15} />
              </Field>
            )}
          </div>
          {!stops && <p className="text-sm text-gray-600 dark:text-gray-300">{t('backup.direct_server_live_hint')}</p>}
        </div>
      )}
    </section>
  )
}
