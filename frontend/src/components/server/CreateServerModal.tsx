'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Dialog for creating a Minecraft server. It asks three short questions, or shows every field on one page for
 *     people who prefer to decide everything themselves. Both use the same fields and send the same data.
 * JA: Minecraft サーバーを作成するダイアログ。3 つの短い質問に答える方法と、1 画面で全項目を決める方法を選べる。
 *     どちらも同じ入力欄を使い、同じ内容を送信する。
 */
import { useState, type ReactNode } from 'react'
import { useRouter } from 'next/navigation'
import { ArrowLeft, Rocket } from 'lucide-react'
import toast from 'react-hot-toast'
import CreateBasicsStep from '@/components/server/create/CreateBasicsStep'
import CreateCareStep from '@/components/server/create/CreateCareStep'
import CreateDoneStep from '@/components/server/create/CreateDoneStep'
import CreatePurposeStep from '@/components/server/create/CreatePurposeStep'
import { useCreateServerForm, type CreatedServer } from '@/components/server/useCreateServerForm'
import Dialog from '@/components/ui/Dialog'
import StepProgress from '@/components/ui/StepProgress'
import { useI18n } from '@/contexts/I18nContext'
import { useUiPreferences } from '@/hooks/useUiPreferences'

interface CreateServerModalProps {
  onClose: () => void
  onCreated: () => void
}

const STEPS = ['purpose', 'basics', 'care'] as const
const MAIN_BUTTON = 'btn-puffy ml-auto inline-flex min-h-12 items-center justify-center gap-2 px-5 text-sm sm:px-7 sm:text-base'

export default function CreateServerModal({ onClose, onCreated }: CreateServerModalProps) {
  const { t } = useI18n()
  const router = useRouter()
  const { preferences } = useUiPreferences()
  const [created, setCreated] = useState<CreatedServer | null>(null)
  const [everything, setEverything] = useState(preferences.advanced_open)
  const [step, setStep] = useState(0)
  const [nameTouched, setNameTouched] = useState(false)
  const [eulaMissing, setEulaMissing] = useState(false)
  const s = useCreateServerForm((server) => {
    setCreated(server)
    onCreated()
  })

  const name = s.form.name.trim()
  const nameTaken = s.existingServers.some((server) => server.name.toLowerCase() === name.toLowerCase())
  const nameProblem = !name
    ? t('servers.create.name_required')
    : nameTaken
      ? t('servers.create.name_taken')
      : /[\\/]|\.\./.test(name) || name === '.'
        ? t('servers.create.name_invalid')
        : ''
  const nameError = nameTouched || name ? nameProblem : ''
  const canCreate = !s.loading && !s.verState.isAnyVersionLoading && !s.memoryRangeInvalid

  const next = () => {
    if (step === 1) {
      setNameTouched(true)
      if (nameProblem || s.memoryRangeInvalid) return
    }
    setStep(step + 1)
  }
  const create = () => {
    setNameTouched(true)
    if (nameProblem) {
      setStep(1)
      toast.error(nameProblem)
      return
    }
    if (s.needsEula && !s.form.eula_accepted) {
      setEulaMissing(true)
      return
    }
    void s.submit()
  }

  if (created) {
    return (
      <Dialog
        open
        onClose={onClose}
        title={t('servers.create.done_title', { name: created.name })}
        footer={
          <>
            <button type="button" onClick={onClose} className="btn-plain min-h-12 px-5 text-sm">{t('common.close')}</button>
            <button type="button" onClick={() => { onClose(); router.push(`/servers/${created.id}`) }} className={MAIN_BUTTON}>{t('servers.create.open_server')}</button>
          </>
        }
      >
        <CreateDoneStep server={created} />
      </Dialog>
    )
  }

  const purpose = <CreatePurposeStep form={s} showAllTypes={everything} />
  const basics = <CreateBasicsStep form={s} nameError={nameError} showEverything={everything} />
  const care = <CreateCareStep form={s} eulaMissing={eulaMissing && !s.form.eula_accepted} />
  const bodies: Record<(typeof STEPS)[number], ReactNode> = { purpose, basics, care }
  const createButton = (
    <button type="button" onClick={create} disabled={!canCreate} className={MAIN_BUTTON}>
      <Rocket size={18} aria-hidden="true" />
      {s.loading ? t('common.creating') : t('servers.create_btn')}
    </button>
  )
  const modeLink = (
    <button type="button" onClick={() => setEverything(!everything)} className="min-h-11 text-sm font-bold text-blue-700 underline underline-offset-4 dark:text-dream-neon-blue">
      {everything ? t('servers.create.use_guide') : t('servers.create.decide_everything')}
    </button>
  )

  if (everything) {
    return (
      <Dialog open onClose={onClose} size="lg" closeOnBackdrop={false} title={t('servers.create_modal_title')} footer={<>{modeLink}{createButton}</>}>
        <div className="space-y-7">
          {STEPS.map((key) => (
            <section key={key} aria-labelledby={`create-${key}`} className="space-y-3">
              <h3 id={`create-${key}`} className="text-lg font-extrabold text-gray-800 dark:text-white">{t(`servers.create.${key}_title`)}</h3>
              {bodies[key]}
            </section>
          ))}
        </div>
      </Dialog>
    )
  }

  return (
    <Dialog
      open
      onClose={onClose}
      closeOnBackdrop={false}
      size="lg"
      eyebrow={<StepProgress current={step + 1} total={STEPS.length} />}
      title={t(`servers.create.${STEPS[step]}_question`)}
      footer={
        <>
          {step === 0 ? modeLink : (
            <button type="button" onClick={() => setStep(step - 1)} className="btn-plain inline-flex min-h-12 items-center gap-2 px-5 text-sm">
              <ArrowLeft size={17} aria-hidden="true" /> {t('ui.back')}
            </button>
          )}
          {step < STEPS.length - 1 ? (
            <button type="button" onClick={next} className={MAIN_BUTTON}>{t('ui.next')}</button>
          ) : createButton}
        </>
      }
    >
      {bodies[STEPS[step]]}
    </Dialog>
  )
}
