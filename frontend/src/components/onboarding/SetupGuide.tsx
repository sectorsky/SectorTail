'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Greets the administrator of a new installation and leads to the first server. It opens by itself only while no
 *     server exists and it has not been closed before; the settings page can open it again at any time.
 * JA: 新しく導入した環境の管理者を迎え、最初のサーバーまで案内する。自動で開くのは、サーバーがまだなく、
 *     一度も閉じていない間だけ。設定画面からいつでも開き直せる。
 */
import { useEffect, useRef, useState } from 'react'
import { useRouter } from 'next/navigation'
import { HardDriveDownload, Plus } from 'lucide-react'
import toast from 'react-hot-toast'
import LanguageSelector from '@/components/LanguageSelector'
import TimezonePicker from '@/components/TimezonePicker'
import WizardPasswordStep from '@/components/onboarding/WizardPasswordStep'
import CastImage from '@/components/ui/CastImage'
import ChoiceCard from '@/components/ui/ChoiceCard'
import Dialog from '@/components/ui/Dialog'
import StepProgress from '@/components/ui/StepProgress'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { useServerList } from '@/hooks/useServerList'
import { useUiPreferences } from '@/hooks/useUiPreferences'
import { settingsApi, userApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

const GUIDE_ID = 'setup'
type Step = 'locale' | 'password' | 'start'

function initialTimezone(configured: string | undefined): string {
  if (configured && configured !== 'UTC') return configured
  return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'
}

interface SetupGuideProps {
  open: boolean
  onOpenChange: (open: boolean) => void
}

export default function SetupGuide({ open, onOpenChange }: SetupGuideProps) {
  const router = useRouter()
  const { user, refreshUser } = useAuth()
  const { t, lang, applyLang } = useI18n()
  const { timezone, patchSettings, reload } = useAppSettings()
  const { servers, loaded } = useServerList()
  const { preferences, dismissGuide } = useUiPreferences()
  const autoOpened = useRef(false)
  const [index, setIndex] = useState(0)
  const [steps, setSteps] = useState<Step[]>(['locale', 'start'])
  const [timezoneDraft, setTimezoneDraft] = useState('')
  const [saving, setSaving] = useState(false)
  const step = steps[index]
  const finished = preferences.dismissed_guides.includes(GUIDE_ID)

  useEffect(() => {
    if (autoOpened.current || finished || !loaded || servers.length > 0) return
    autoOpened.current = true
    onOpenChange(true)
  }, [finished, loaded, onOpenChange, servers.length])

  // EN: Fix the steps when the guide opens, so changing the password does not renumber them halfway.
  // JA: 手順は案内を開いた時点で決める。途中でパスワードを変えても、手順の数が変わらないようにする。
  const needsPassword = Boolean(user?.default_password_active)
  const wasOpen = useRef(false)
  useEffect(() => {
    if (open && !wasOpen.current) {
      setSteps(needsPassword ? ['locale', 'password', 'start'] : ['locale', 'start'])
      setIndex(0)
      setTimezoneDraft(initialTimezone(timezone))
    }
    wasOpen.current = open
  }, [needsPassword, open, timezone])

  const close = (href?: string) => {
    if (!finished) void dismissGuide(GUIDE_ID)
    onOpenChange(false)
    if (href) router.push(href)
  }

  const saveLocale = async () => {
    setSaving(true)
    try {
      await settingsApi.update({ language: lang, timezone: timezoneDraft })
      await userApi.updateMyLanguage(lang).catch(() => undefined)
      patchSettings({ language: lang, timezone: timezoneDraft })
      await Promise.all([reload(), refreshUser()])
      setIndex(index + 1)
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setSaving(false)
    }
  }

  const later = <button type="button" onClick={() => close()} className="btn-plain min-h-12 px-5 text-sm">{t('onboarding.skip_all')}</button>

  return (
    <Dialog
      open={open}
      onClose={() => close()}
      closeOnBackdrop={false}
      eyebrow={<StepProgress current={index + 1} total={steps.length} />}
      title={t(`onboarding.${step}_title`)}
      description={t(`onboarding.${step}_desc`)}
      footer={
        step === 'locale' ? (
          <>
            {later}
            <button type="button" disabled={saving} onClick={() => void saveLocale()} className="btn-puffy ml-auto min-h-12 px-7 text-base">
              {saving ? t('common.saving') : t('ui.next')}
            </button>
          </>
        ) : step === 'start' ? later : undefined
      }
    >
      {step === 'locale' && (
        <div className="space-y-5">
          <CastImage pose="wave" className="mx-auto h-36 w-auto sm:h-44" />
          <div>
            <p className="mb-1.5 text-sm font-bold text-gray-700 dark:text-gray-200">{t('language.language')}</p>
            <LanguageSelector value={lang} onChange={applyLang} fullWidth />
          </div>
          <TimezonePicker label={t('settings.timezone_label')} value={timezoneDraft} onChange={setTimezoneDraft} showFollowsGlobalHint={false} />
        </div>
      )}
      {step === 'password' && <WizardPasswordStep onCompleted={() => setIndex(index + 1)} onSkip={() => setIndex(index + 1)} />}
      {step === 'start' && (
        <div className="space-y-3">
          <CastImage pose="point" className="mx-auto h-36 w-auto sm:h-44" />
          <ChoiceCard
            onSelect={() => close('/servers?openCreate=1')}
            icon={<Plus size={26} className="text-blue-600 dark:text-dream-neon-blue" />}
            title={t('onboarding.action_create_server')}
            description={t('onboarding.action_create_server_desc')}
          />
          <ChoiceCard
            onSelect={() => close('/servers?openImport=1')}
            icon={<HardDriveDownload size={26} className="text-blue-600 dark:text-dream-neon-blue" />}
            title={t('onboarding.action_import_server')}
            description={t('onboarding.action_import_server_desc')}
          />
        </div>
      )}
    </Dialog>
  )
}
