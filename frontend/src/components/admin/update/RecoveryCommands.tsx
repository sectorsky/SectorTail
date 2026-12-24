'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Commands that return to the previous version when this screen can no longer be opened.
 * JA: この画面を開けなくなったときに、前のバージョンへ戻すためのコマンド。
 */
import CopyField from '@/components/ui/CopyField'
import { useI18n } from '@/contexts/I18nContext'

export default function RecoveryCommands() {
  const { t } = useI18n()
  return (
    <section className="space-y-3">
      <div>
        <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('update.cli.title')}</h3>
        <p className="mt-1 text-sm text-gray-600 dark:text-gray-300">{t('update.cli.desc')}</p>
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        <CopyField label={t('update.cli.linux_label')} value="bash rollback.sh" />
        <CopyField label={t('update.cli.windows_label')} value="rollback.bat" />
      </div>
    </section>
  )
}
