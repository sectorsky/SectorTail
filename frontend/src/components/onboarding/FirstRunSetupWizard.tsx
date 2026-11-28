'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: 3-step administrator first-run onboarding wizard for password hardening, locale setup, and server launchpad.
 * JA: 初回ログイン管理者向けの 3 ステップ簡易セットアップウィザード（パスワード変更・言語/TZ・初期サーバー導線）。
 */
import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { AnimatePresence, motion } from 'framer-motion'
import { Globe, Plus, Rocket, Upload, X } from 'lucide-react'
import toast from 'react-hot-toast'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { settingsApi, userApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import LanguageSelector from '@/components/LanguageSelector'
import TimezonePicker from '@/components/TimezonePicker'
import WizardPasswordStep from '@/components/onboarding/WizardPasswordStep'

interface FirstRunSetupWizardProps {
  open: boolean
  onClose: () => void
}

const WIZARD_DISMISS_KEY = 'sectortail_setup_wizard_dismissed'

/**
 * EN: Guides newly initialized administrators cleanly through essential setup steps with skip controls.
 * JA: スキップ可能な 3 段階フローで管理者初期パスワード更新からサーバー作成までを案内するウィザード。
 */
export default function FirstRunSetupWizard({ open, onClose }: FirstRunSetupWizardProps) {
  const router = useRouter()
  const { refreshUser } = useAuth()
  const { t, lang, applyLang } = useI18n()
  const { timezone, patchSettings, reload } = useAppSettings()

  const [step, setStep] = useState<1 | 2 | 3>(1)
  const [langDraft, setLangDraft] = useState(lang)
  const [tzDraft, setTzDraft] = useState(timezone || 'UTC')
  const [localeSaving, setLocaleSaving] = useState(false)

  const dismissWizard = () => {
    try {
      sessionStorage.setItem(WIZARD_DISMISS_KEY, '1')
    } catch {
      // EN: Ignore storage restrictions cleanly. JA: sessionStorage 制限時は無視して閉じる。
    }
    onClose()
  }

  const handleLocaleSave = async () => {
    setLocaleSaving(true)
    try {
      await settingsApi.update({ language: langDraft, timezone: tzDraft })
      await userApi.updateMyLanguage(langDraft).catch(() => {})
      applyLang(langDraft)
      patchSettings({ language: langDraft, timezone: tzDraft })
      await reload()
      await refreshUser()
      toast.success(t('settings.save_success'))
      setStep(3)
    } catch (err: unknown) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setLocaleSaving(false)
    }
  }

  const goLaunchpad = (href?: string) => {
    dismissWizard()
    if (href) router.push(href)
  }

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
        >
          <motion.div
            initial={{ scale: 0.9, y: 20, opacity: 0 }}
            animate={{ scale: 1, y: 0, opacity: 1 }}
            exit={{ scale: 0.9, y: 20, opacity: 0 }}
            transition={{ type: 'spring', damping: 26, stiffness: 310 }}
            role="dialog"
            aria-modal="true"
            aria-label={t('onboarding.title')}
            className="card-puffy w-full max-w-lg p-6 sm:p-7 relative max-h-[90vh] overflow-y-auto space-y-5"
          >
            <button
              type="button"
              onClick={dismissWizard}
              className="absolute top-4 right-4 p-2 rounded-xl text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-surface"
              aria-label={t('onboarding.skip_all')}
            >
              <X size={18} />
            </button>

            <div className="space-y-1 pr-8">
              <p className="text-xs font-black uppercase tracking-wider text-pastel-pink">
                {t('onboarding.step_indicator', { current: step, total: 3 })}
              </p>
              <h2 className="text-xl font-black text-gray-800 dark:text-white">{t('onboarding.title')}</h2>
              <p className="text-xs font-semibold text-gray-500 dark:text-gray-400">{t('onboarding.subtitle')}</p>
            </div>

            <div className="grid grid-cols-3 gap-2">
              {[1, 2, 3].map(idx => (
                <div
                  key={idx}
                  className={`h-2 rounded-full transition-colors ${
                    step >= idx ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink' : 'bg-pastel-blue/20 dark:bg-dream-surface'
                  }`}
                />
              ))}
            </div>

            {step === 1 && <WizardPasswordStep onCompleted={() => setStep(2)} onSkipAll={dismissWizard} />}

            {step === 2 && (
              <div className="space-y-4">
                <div className="flex items-center gap-2 text-sm font-black text-gray-800 dark:text-white">
                  <Globe size={17} className="text-blue-500 dark:text-dream-neon-blue" />
                  <span>{t('onboarding.step2_title')}</span>
                </div>
                <p className="text-xs text-gray-500 dark:text-gray-400">{t('onboarding.step2_desc')}</p>
                <div>
                  <label className="block text-xs font-bold text-gray-500 dark:text-gray-300 mb-1.5">{t('language.language')}</label>
                  <LanguageSelector value={langDraft} onChange={setLangDraft} fullWidth />
                </div>
                <TimezonePicker label={t('settings.timezone_label')} value={tzDraft} onChange={setTzDraft} showFollowsGlobalHint={false} />
                <div className="flex gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => setStep(3)}
                    disabled={localeSaving}
                    className="px-4 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border text-xs font-bold text-gray-500 dark:text-gray-300"
                  >
                    {t('onboarding.skip_step')}
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleLocaleSave()}
                    disabled={localeSaving}
                    className="flex-1 btn-puffy py-2.5 text-sm font-black text-gray-700 disabled:opacity-60"
                  >
                    {localeSaving ? t('common.saving') : t('onboarding.save_and_next')}
                  </button>
                </div>
              </div>
            )}

            {step === 3 && (
              <div className="space-y-4">
                <div className="flex items-center gap-2 text-sm font-black text-gray-800 dark:text-white">
                  <Rocket size={17} className="text-pastel-pink" />
                  <span>{t('onboarding.step3_title')}</span>
                </div>
                <p className="text-xs text-gray-500 dark:text-gray-400">{t('onboarding.step3_desc')}</p>
                <div className="grid gap-2.5">
                  <button type="button" onClick={() => goLaunchpad('/servers?openCreate=1')} className="btn-puffy w-full flex items-center justify-center gap-2 py-3 text-sm font-black text-gray-800">
                    <Plus size={16} /> {t('onboarding.action_create_server')}
                  </button>
                  <button type="button" onClick={() => goLaunchpad('/servers?openImport=1')} className="btn-puffy btn-puffy-violet w-full flex items-center justify-center gap-2 py-3 text-sm font-black text-gray-800">
                    <Upload size={16} /> {t('onboarding.action_import_server')}
                  </button>
                  <button type="button" onClick={() => goLaunchpad()} className="w-full py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border text-xs font-bold text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/10">
                    {t('onboarding.action_finish')}
                  </button>
                </div>
              </div>
            )}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}
