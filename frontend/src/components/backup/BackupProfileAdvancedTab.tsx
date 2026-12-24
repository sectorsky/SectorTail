'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Steps before and after a backup, archive encryption, and upload retries.
 * JA: バックアップの前後に行う処理、暗号化、コピーに失敗したときのやり直し。
 */
import BackupTaskEditor from '@/components/backup/BackupTaskEditor'
import Field, { INPUT_CLASS, NumberInput } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import type { BackupProfileForm } from '@/hooks/useBackupProfileForm'

export default function BackupProfileAdvancedTab({ form, hasSavedPassword }: { form: BackupProfileForm; hasSavedPassword: boolean }) {
  const { t } = useI18n()
  const encrypted = form.encryptionPassword.trim() !== '' || hasSavedPassword

  return (
    <div className="space-y-6">
      <section className="space-y-3">
        <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('backup.encryption_title')}</h3>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t('backup.encryption_pass')} hint={hasSavedPassword && !form.isEditingNewPassword ? t('backup.encryption_saved_hint') : undefined}>
            <input type="password" autoComplete="new-password" value={form.encryptionPassword} onChange={(event) => form.setEncryptionPassword(event.target.value)} className={INPUT_CLASS} placeholder={t('backup.encryption_placeholder')} />
          </Field>
          {form.isEditingNewPassword && (
            <Field label={t('backup.encryption_pass_confirm')} error={form.passwordMismatch && t('backup.encryption_pass_mismatch')}>
              <input type="password" autoComplete="new-password" value={form.encryptionPasswordConfirm} onChange={(event) => form.setEncryptionPasswordConfirm(event.target.value)} className={INPUT_CLASS} placeholder={t('backup.encryption_pass_confirm_placeholder')} />
            </Field>
          )}
        </div>
        {encrypted && <p className="rounded-2xl bg-red-50 px-4 py-3 text-sm font-semibold text-red-700 dark:bg-red-500/10 dark:text-red-200">{t('backup.encryption_irreversible_warning')}</p>}
      </section>

      <section className="space-y-3">
        <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('backup.tasks_title')}</h3>
        <div className="grid gap-4 lg:grid-cols-2">
          <BackupTaskEditor phase="pre" label={t('backup.pre_tasks')} tasks={form.preTasks} onChange={form.setPreTasks} />
          <BackupTaskEditor phase="post" label={t('backup.post_tasks')} tasks={form.postTasks} onChange={form.setPostTasks} />
        </div>
      </section>

      <Field label={t('backup.retry_limit')} hint={t('backup.tip_retry_limit')} className="max-w-sm">
        <NumberInput value={form.retryLimit} onCommit={form.setRetryLimit} min={0} max={10} fallback={2} />
      </Field>
    </div>
  )
}
