'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Last step of server creation: what SectorTail looks after on its own, and the Minecraft terms.
 * JA: サーバー作成の最後の手順で、SectorTail に任せることと、Minecraft の規約への同意を確認する。
 */
import { useEffect, useRef } from 'react'
import type { useCreateServerForm } from '@/components/server/useCreateServerForm'
import AutoBackupQuestion from '@/components/server/care/AutoBackupQuestion'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { supportsAfterPlayBackup } from '@/lib/autoBackup'

const PANEL = 'rounded-3xl border-2 border-pastel-blue/50 bg-white p-4 dark:border-dream-border dark:bg-dream-surface/60'

interface CreateCareStepProps {
  form: ReturnType<typeof useCreateServerForm>
  /** EN: Set after trying to continue without agreeing. JA: 同意せずに進もうとした場合に true。 */
  eulaMissing: boolean
}

export default function CreateCareStep({ form: s, eulaMissing }: CreateCareStepProps) {
  const { t } = useI18n()
  const eulaRef = useRef<HTMLInputElement>(null)
  useEffect(() => {
    if (!eulaMissing) return
    eulaRef.current?.focus({ preventScroll: true })
    eulaRef.current?.scrollIntoView({ block: 'center', behavior: 'smooth' })
  }, [eulaMissing])
  return (
    <div className="space-y-4">
      <div className={PANEL}>
        <Switch
          checked={s.form.auto_restart_on_crash}
          onChange={(checked) => s.setForm((current) => ({ ...current, auto_restart_on_crash: checked, auto_restart: checked }))}
          label={t('care.restart_title')}
          description={t('care.restart_desc')}
        />
      </div>
      {s.canAutoBackup && (
        <div className={`${PANEL} space-y-4`}>
          <Switch checked={s.autoBackup} onChange={s.setAutoBackup} label={t('care.backup_title')} description={t('care.backup_desc')} />
          {s.autoBackup && supportsAfterPlayBackup(s.form.server_type) && <AutoBackupQuestion value={s.backupMode} onChange={s.setBackupMode} />}
        </div>
      )}
      <p className="text-sm text-gray-600 dark:text-gray-300">{t('care.change_later')}</p>
      {s.needsEula && (
        <label className="flex cursor-pointer items-start gap-3.5 rounded-3xl border-2 border-pastel-pink bg-pastel-pink/20 p-4 dark:border-dream-neon-pink/50 dark:bg-dream-neon-pink/10">
          <input
            ref={eulaRef}
            type="checkbox"
            aria-invalid={eulaMissing}
            checked={Boolean(s.form.eula_accepted)}
            onChange={(event) => s.setForm((current) => ({ ...current, eula_accepted: event.target.checked }))}
            className="mt-1 h-5 w-5 shrink-0 cursor-pointer"
          />
          <span className="min-w-0 text-sm leading-relaxed text-gray-700 dark:text-gray-200">
            <span className="block text-base font-extrabold text-gray-800 dark:text-white">{t('servers.eula_checkbox_label')}</span>
            {t('servers.create.eula_hint')}{' '}
            <a href="https://aka.ms/MinecraftEULA" target="_blank" rel="noopener noreferrer" className="font-bold text-blue-700 underline underline-offset-2 dark:text-dream-neon-blue">
              {t('servers.create.eula_link')}
            </a>
            {eulaMissing && <span role="alert" className="mt-1 block font-bold text-red-600 dark:text-red-300">{t('servers.create.eula_required')}</span>}
          </span>
        </label>
      )}
    </div>
  )
}
