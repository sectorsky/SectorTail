'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: The reader's own language and password, reachable from anywhere without leaving the current screen.
 * JA: 自分の表示言語とパスワード。いまの画面から離れずに、どこからでも変えられる。
 */
import { useState } from 'react'
import Link from 'next/link'
import toast from 'react-hot-toast'
import LanguageSelector from '@/components/LanguageSelector'
import { PasswordChangeForm } from '@/components/security/PasswordChangeCard'
import Dialog from '@/components/ui/Dialog'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { userApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

export default function UserSettingsModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t, lang, applyLang } = useI18n()
  const { user, refreshUser } = useAuth()
  const [busy, setBusy] = useState(false)

  const changeLanguage = async (code: string) => {
    if (busy || code === (user?.language_preference || lang)) return
    setBusy(true)
    try {
      await userApi.updateMyLanguage(code)
      applyLang(code)
      await refreshUser()
      toast.success(t('settings.language_applied'))
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog
      open={open && Boolean(user)}
      onClose={onClose}
      closeOnBackdrop={false}
      title={t('user_settings')}
      description={user ? `${user.display_name || user.username} (@${user.username})` : undefined}
    >
      <div className="space-y-7">
        <section className="space-y-2">
          <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('language.language')}</h3>
          <LanguageSelector value={user?.language_preference || lang} onChange={(code) => void changeLanguage(code)} fullWidth />
        </section>
        <section className="space-y-3">
          <div>
            <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('users.password_change')}</h3>
            <p className="text-sm text-gray-600 dark:text-gray-300">{t('security.password_revokes_others_hint')}</p>
          </div>
          <PasswordChangeForm />
        </section>
        <Link href="/security" onClick={onClose} className="btn-plain inline-flex min-h-11 items-center px-4 text-sm">{t('security.open_personal')}</Link>
      </div>
    </Dialog>
  )
}
