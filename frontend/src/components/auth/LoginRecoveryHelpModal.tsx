'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Read-only login recovery help modal guiding regular users and host administrators without leaking account state.
 * JA: アカウント存在有無や内部パスを開示せず、一般ユーザーおよびサーバー管理者向けの復旧手順のみを案内するモーダル。
 */

import { useEffect } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ExternalLink, KeyRound, ShieldAlert, Terminal, UserCheck, X } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  open: boolean
  onClose: () => void
}

/**
 * EN: Display host-authenticated recovery overview for administrators and contact guidance for standard users.
 * JA: ログイン画面から一般ユーザー向けの問い合わせ案内と管理者向けのホスト操作復旧コマンド概要を表示する。
 */
export default function LoginRecoveryHelpModal({ open, onClose }: Props) {
  const { t, lang } = useI18n()

  useEffect(() => {
    if (!open) return
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', handleKey)
    return () => window.removeEventListener('keydown', handleKey)
  }, [open, onClose])

  const docsUrl = lang.startsWith('ja')
    ? 'https://github.com/sectorsky/SectorTail/blob/main/docs/ja/admin-recovery.md'
    : 'https://github.com/sectorsky/SectorTail/blob/main/docs/en/admin-recovery.md'

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={onClose}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
        >
          <motion.div
            role="dialog"
            aria-modal="true"
            aria-labelledby="recovery-help-title"
            initial={{ opacity: 0, scale: 0.94, y: 14 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.94, y: 14 }}
            transition={{ type: 'spring', damping: 24, stiffness: 320 }}
            onClick={(e) => e.stopPropagation()}
            className="card-puffy custom-scrollbar max-h-[88vh] w-full max-w-xl overflow-y-auto rounded-3xl p-6 text-left shadow-xl"
          >
            <div className="mb-4 flex items-start justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-pastel-blue/20 text-blue-600 shadow-sm dark:bg-dream-surface dark:text-dream-neon-blue">
                  <KeyRound size={20} />
                </div>
                <div>
                  <h2 id="recovery-help-title" className="text-lg font-black text-gray-800 dark:text-white">
                    {t('login.recovery_modal.title')}
                  </h2>
                  <p className="text-xs font-semibold text-gray-500 dark:text-gray-400">
                    {t('login.recovery_modal.subtitle')}
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label={t('common.close')}
                className="rounded-xl p-1.5 text-gray-400 transition-colors hover:bg-pastel-blue/15 hover:text-gray-700 dark:hover:bg-dream-surface dark:hover:text-white"
              >
                <X size={18} />
              </button>
            </div>

            <div className="space-y-4">
              <div className="rounded-2xl border border-amber-300/60 bg-amber-50/80 p-3.5 shadow-xs dark:border-amber-700/50 dark:bg-amber-950/30">
                <div className="flex items-start gap-2.5">
                  <ShieldAlert size={16} className="mt-0.5 shrink-0 text-amber-600 dark:text-amber-400" />
                  <p className="text-xs font-semibold leading-relaxed text-amber-900 dark:text-amber-200">
                    {t('login.recovery_modal.security_notice')}
                  </p>
                </div>
              </div>

              <div className="rounded-2xl border border-pastel-blue/30 bg-white/70 p-4 shadow-xs dark:border-dream-border dark:bg-dream-surface/70">
                <h3 className="mb-1.5 flex items-center gap-2 text-sm font-extrabold text-gray-800 dark:text-white">
                  <UserCheck size={15} className="text-blue-500 dark:text-dream-neon-blue" />
                  {t('login.recovery_modal.standard_user_title')}
                </h3>
                <p className="text-xs leading-relaxed text-gray-600 dark:text-gray-300">
                  {t('login.recovery_modal.standard_user_desc')}
                </p>
              </div>

              <div className="rounded-2xl border border-pastel-pink/35 bg-white/70 p-4 shadow-xs dark:border-dream-border dark:bg-dream-surface/70">
                <h3 className="mb-2 flex items-center gap-2 text-sm font-extrabold text-gray-800 dark:text-white">
                  <Terminal size={15} className="text-pink-500 dark:text-dream-neon-pink" />
                  {t('login.recovery_modal.admin_title')}
                </h3>
                <p className="mb-3 text-xs leading-relaxed text-gray-600 dark:text-gray-300">
                  {t('login.recovery_modal.admin_desc')}
                </p>
                <div className="space-y-2 text-xs">
                  <div className="rounded-xl bg-gray-100/90 p-2.5 shadow-inner dark:bg-black/35">
                    <div className="mb-1 font-bold text-gray-600 dark:text-gray-300">
                      {t('login.recovery_modal.env_linux')}
                    </div>
                    <code className="block break-all font-mono text-[11px] text-gray-800 dark:text-dream-neon-blue">
                      sudo ./recover-admin.sh
                    </code>
                  </div>
                  <div className="rounded-xl bg-gray-100/90 p-2.5 shadow-inner dark:bg-black/35">
                    <div className="mb-1 font-bold text-gray-600 dark:text-gray-300">
                      {t('login.recovery_modal.env_docker')}
                    </div>
                    <code className="block break-all font-mono text-[11px] text-gray-800 dark:text-dream-neon-blue">
                      docker compose exec sectortail ./recover-admin.sh
                    </code>
                  </div>
                  <div className="rounded-xl bg-gray-100/90 p-2.5 shadow-inner dark:bg-black/35">
                    <div className="mb-1 font-bold text-gray-600 dark:text-gray-300">
                      {t('login.recovery_modal.env_windows')}
                    </div>
                    <code className="block break-all font-mono text-[11px] text-gray-800 dark:text-dream-neon-blue">
                      recover-admin.bat
                    </code>
                  </div>
                  <div className="rounded-xl bg-gray-100/90 p-2.5 shadow-inner dark:bg-black/35">
                    <div className="mb-1 font-bold text-gray-600 dark:text-gray-300">
                      {t('login.recovery_modal.env_trigger')}
                    </div>
                    <code className="block break-all font-mono text-[11px] text-gray-800 dark:text-dream-neon-pink">
                      data/RESET_ADMIN_REQUEST -&gt; data/admin_recovery_password.txt
                    </code>
                  </div>
                </div>
              </div>
            </div>

            <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
              <a
                href={docsUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 rounded-xl px-2 py-1.5 text-xs font-bold text-blue-600 transition-colors hover:bg-pastel-blue/15 hover:underline dark:text-dream-neon-blue dark:hover:bg-dream-surface"
              >
                <ExternalLink size={14} />
                {t('login.recovery_modal.docs_link')}
              </a>
              <button
                type="button"
                onClick={onClose}
                className="btn-puffy rounded-2xl px-5 py-2 text-sm font-bold text-gray-700"
              >
                {t('common.close')}
              </button>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}
