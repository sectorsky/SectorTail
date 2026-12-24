'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Automation editor dialog: choose a trigger type, start from a template, then edit its trigger, conditions, and actions.
 * JA: オートメーション編集ダイアログ。種別の選択、テンプレートの選択、トリガー・条件・アクションの編集を順に行う。
 */

import { AnimatePresence, motion } from 'framer-motion'
import { ChevronLeft, Filter, FlaskConical, ListOrdered, Save, Settings, SlidersHorizontal, X, Zap } from 'lucide-react'
import { useEffect, useState } from 'react'
import toast from 'react-hot-toast'

import AutomationDraftDryRunModal from '@/components/automation/AutomationDraftDryRunModal'
import AutomationProfileFormBody from '@/components/automation/AutomationProfileFormBody'
import AutomationTemplateGallery from '@/components/automation/AutomationTemplateGallery'
import { buildFormStateFromTemplate, type AutomationTemplateId } from '@/components/automation/automationTemplates'
import AutomationTypePicker from '@/components/automation/AutomationTypePicker'
import { useAutomationProfileForm } from '@/components/automation/useAutomationProfileForm'
import { useI18n } from '@/contexts/I18nContext'
import {
  collectConditionLeaves,
  type Automation,
  type AutomationFormTabId,
  type AutomationPayload,
  type TriggerType,
} from '@/lib/automation'

interface Props {
  profile: Automation | null
  serverId?: string
  servers: any[]
  backupProfiles: any[]
  /** EN: Skip the choice steps and open the editor with this template. / JA: 選択画面を飛ばし、このテンプレートで編集画面を開く。 */
  initialTemplate?: AutomationTemplateId
  onSave: (data: AutomationPayload) => void
  onClose: () => void
}

type Step = 'type' | 'template' | 'editor'

const TAB_ACTIVE = 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-800 shadow-btn dark:from-dream-neon-blue/40 dark:to-dream-neon-pink/40 dark:text-white'
const TAB_IDLE = 'bg-white/70 text-gray-500 hover:bg-pastel-blue/20 dark:bg-dream-surface dark:text-gray-300'

export default function AutomationProfileModal({ profile, serverId, servers, backupProfiles, initialTemplate, onSave, onClose }: Props) {
  const { t } = useI18n()
  const form = useAutomationProfileForm(profile, serverId)
  const { state } = form
  const [step, setStep] = useState<Step>(profile ? 'editor' : 'type')
  const [newType, setNewType] = useState<TriggerType>('schedule')
  const [tab, setTab] = useState<AutomationFormTabId>('basic')
  const [showDraftDryRun, setShowDraftDryRun] = useState(false)

  const selectTemplate = (templateId: AutomationTemplateId) => {
    form.replaceFormState(buildFormStateFromTemplate(templateId, { t, type: newType, serverId, servers, backupProfiles }))
    setTab('basic')
    setStep('editor')
  }

  useEffect(() => {
    if (initialTemplate) selectTemplate(initialTemplate)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialTemplate])

  const runValidation = () => {
    const check = form.validateForm(t)
    if (!check.error) return true
    if (check.tab) setTab(check.tab)
    toast.error(check.error)
    return false
  }

  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    if (runValidation()) onSave(form.buildSubmitPayload())
  }

  const tabs: { id: AutomationFormTabId; icon: typeof Settings; count?: number }[] = [
    { id: 'basic', icon: Settings },
    { id: 'trigger', icon: Zap },
    { id: 'conditions', icon: Filter, count: collectConditionLeaves(state.definition.conditions).length },
    { id: 'tasks', icon: ListOrdered, count: state.tasks.length },
    { id: 'execution', icon: SlidersHorizontal },
  ]
  const title = profile
    ? t('automation.edit_profile')
    : t(step === 'type' ? 'automation.type_picker.title' : step === 'template' ? 'automation.templates.gallery_title' : 'automation.create_profile')

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-2 backdrop-blur-sm sm:p-4"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <motion.div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        initial={{ scale: 0.9, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.9, y: 20 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy relative flex max-h-[92vh] w-full max-w-5xl flex-col p-3.5 sm:p-6"
      >
        <button
          type="button"
          onClick={onClose}
          aria-label={t('common.cancel')}
          className="absolute right-3 top-3 rounded-2xl p-2 text-gray-400 transition hover:bg-white/70 sm:right-4 sm:top-4 dark:hover:bg-dream-surface"
        >
          <X size={18} />
        </button>

        <div className="mb-3 flex flex-wrap items-center gap-2 pr-10">
          {!profile && step !== 'type' && (
            <button
              type="button"
              onClick={() => setStep(step === 'editor' ? 'template' : 'type')}
              className="inline-flex items-center gap-1 rounded-2xl border border-pastel-blue/40 bg-white/80 px-2.5 py-1.5 text-xs font-bold text-gray-600 shadow-xs transition hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200 dark:hover:bg-dream-bg"
            >
              <ChevronLeft size={14} /> {t('common.back')}
            </button>
          )}
          <h2 className="text-lg font-black text-gray-800 sm:text-xl dark:text-white">{title}</h2>
          {step === 'editor' && (
            <button
              type="button"
              onClick={() => { if (runValidation()) setShowDraftDryRun(true) }}
              className="ml-auto inline-flex items-center gap-1.5 rounded-2xl border border-violet-300/60 bg-violet-50 px-3 py-1.5 text-xs font-bold text-violet-700 shadow-xs transition hover:bg-violet-100 dark:border-dream-neon-purple/40 dark:bg-dream-neon-purple/15 dark:text-violet-200 dark:hover:bg-dream-neon-purple/25"
            >
              <FlaskConical size={13} />
              <span>{t('automation.draft_dry_run_btn')}</span>
            </button>
          )}
        </div>

        {step === 'type' && (
          <div className="flex-1 overflow-y-auto p-1">
            <AutomationTypePicker onSelect={(type) => { setNewType(type); setStep('template') }} />
          </div>
        )}
        {step === 'template' && (
          <div className="flex-1 overflow-y-auto pr-1">
            <AutomationTemplateGallery type={newType} onSelect={selectTemplate} />
          </div>
        )}
        {step === 'editor' && (
          <>
            {/* EN: Equal columns keep every tab visible on phones, where a scrolling row would hide the last ones. */}
            {/* JA: 横スクロールでは末尾のタブが隠れるため、スマホ幅では等幅の列にして全タブを表示する。 */}
            <div role="tablist" className="-mx-1 mb-3 grid grid-cols-5 gap-0.5 border-b border-pastel-blue/20 px-1 pb-3 sm:flex sm:gap-2 sm:overflow-x-auto dark:border-dream-border">
              {tabs.map(({ id, icon: Icon, count }) => (
                <button
                  key={id}
                  type="button"
                  role="tab"
                  aria-selected={tab === id}
                  onClick={() => setTab(id)}
                  className={`relative flex min-w-0 flex-col items-center gap-1 rounded-2xl py-2 text-[10px] font-black tracking-tight transition sm:shrink-0 sm:flex-row sm:gap-1.5 sm:px-3 sm:py-1.5 sm:text-xs sm:tracking-normal ${tab === id ? TAB_ACTIVE : TAB_IDLE}`}
                >
                  <Icon size={13} className="shrink-0" />
                  <span className="max-w-full truncate">{t(`automation.tab_${id}`)}</span>
                  {count !== undefined && (
                    <span className="absolute right-1 top-1 rounded-full bg-white/70 px-1.5 text-[10px] sm:static sm:py-0.5 font-black text-gray-700 dark:bg-dream-bg/80 dark:text-gray-200">{count}</span>
                  )}
                </button>
              ))}
            </div>

            <form
              onSubmit={submit}
              className={`grid flex-1 content-start gap-3 overflow-y-auto pb-2 pr-1 sm:pr-2 ${tab === 'tasks' ? 'grid-cols-1' : 'lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]'}`}
            >
              <AutomationProfileFormBody
                tab={tab}
                form={form}
                servers={servers}
                backupProfiles={backupProfiles}
                serverId={serverId}
                onRequestTypeChange={(type) => form.changeTriggerType(type, serverId ? '' : servers[0]?.id)}
              />
              <div className={`mt-2 flex gap-3 ${tab === 'tasks' ? '' : 'lg:col-span-2'}`}>
                <button
                  type="button"
                  onClick={onClose}
                  className="flex-1 rounded-2xl border-2 border-gray-200 py-3 font-bold text-gray-500 transition hover:bg-gray-50 dark:border-dream-border dark:text-gray-200 dark:hover:bg-dream-bg"
                >
                  {t('common.cancel')}
                </button>
                <button type="submit" className="btn-puffy flex-1 py-3 font-bold text-gray-700">
                  <Save size={16} className="mr-2 inline" />
                  {t('common.save')}
                </button>
              </div>
            </form>
          </>
        )}
      </motion.div>

      <AnimatePresence>
        {showDraftDryRun && (
          <AutomationDraftDryRunModal serverId={serverId} draft={form.buildSubmitPayload()} onClose={() => setShowDraftDryRun(false)} />
        )}
      </AnimatePresence>
    </motion.div>
  )
}
