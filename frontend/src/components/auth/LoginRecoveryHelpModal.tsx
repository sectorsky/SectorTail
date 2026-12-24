'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: What to do when signing in is not possible. Resetting a password needs access to the machine itself, so this only
 *     explains the steps and never sends anything.
 * JA: ログインできないときの案内。パスワードの再設定には端末そのものの操作が必要なため、手順の説明だけを行い、
 *     何も送信しない。
 */
import { ExternalLink } from 'lucide-react'
import CopyField from '@/components/ui/CopyField'
import Dialog from '@/components/ui/Dialog'
import { useI18n } from '@/contexts/I18nContext'

const COMMANDS = [
  ['env_linux', 'sudo ./recover-admin.sh'],
  ['env_docker', 'docker compose exec sectortail ./recover-admin.sh'],
  ['env_windows', 'recover-admin.bat'],
] as const
const HEADING = 'text-base font-extrabold text-gray-800 dark:text-white'
const TEXT = 'text-sm text-gray-600 dark:text-gray-300'

export default function LoginRecoveryHelpModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t, lang } = useI18n()
  const docsUrl = `https://github.com/sectorsky/SectorTail/blob/main/docs/${lang.startsWith('ja') ? 'ja' : 'en'}/admin-recovery.md`

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={t('login.recovery_modal.title')}
      footer={<button type="button" onClick={onClose} className="btn-plain min-h-12 flex-1 px-5 text-base">{t('common.close')}</button>}
    >
      <div className="space-y-6">
        <section className="space-y-1">
          <h3 className={HEADING}>{t('login.recovery_modal.standard_user_title')}</h3>
          <p className={TEXT}>{t('login.recovery_modal.standard_user_desc')}</p>
        </section>
        <section className="space-y-4">
          <div className="space-y-1">
            <h3 className={HEADING}>{t('login.recovery_modal.admin_title')}</h3>
            <p className={TEXT}>{t('login.recovery_modal.admin_desc')}</p>
          </div>
          {COMMANDS.map(([key, command]) => <CopyField key={key} label={t(`login.recovery_modal.${key}`)} value={command} />)}
          <CopyField label={t('login.recovery_modal.env_trigger')} value="data/RESET_ADMIN_REQUEST" hint={t('login.recovery_modal.env_trigger_hint', { file: 'data/admin_recovery_password.txt' })} />
          <a href={docsUrl} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center gap-1.5 text-sm font-bold text-blue-600 underline-offset-4 hover:underline dark:text-dream-neon-blue">
            {t('login.recovery_modal.docs_link')} <ExternalLink size={16} aria-hidden="true" />
          </a>
        </section>
        <p className={TEXT}>{t('login.recovery_modal.security_notice')}</p>
      </div>
    </Dialog>
  )
}
