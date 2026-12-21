'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal dialog managing scheduler profiles with beginner template gallery, progressive tabs, and draft dry-run testing.
 * JA: 初心者向けテンプレート、段階的タブ、およびドラフトドライラン検証を備えたスケジューラプロファイル編集モーダル。
 */

import { AnimatePresence, motion } from 'framer-motion'
import {
  Calendar,
  Filter,
  FlaskConical,
  ListOrdered,
  Save,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  X,
} from 'lucide-react'
import { useState } from 'react'
import toast from 'react-hot-toast'

import SchedulerDraftDryRunModal from '@/components/scheduler/SchedulerDraftDryRunModal'
import SchedulerProfileFormBody from '@/components/scheduler/SchedulerProfileFormBody'
import SchedulerTemplateGallery from '@/components/scheduler/SchedulerTemplateGallery'
import {
  buildFormStateFromTemplate,
  hasAdvancedSchedulerConfig,
  type SchedulerTemplateId,
} from '@/components/scheduler/schedulerTemplates'
import {
  type SchedulerModalTab,
  useSchedulerProfileForm,
} from '@/components/scheduler/useSchedulerProfileForm'
import { useI18n } from '@/contexts/I18nContext'
import { countConditionLeaves } from '@/lib/scheduler'

interface Props {
  profile?: any
  serverId?: string
  servers: any[]
  backupProfiles: any[]
  onSave: (data: any) => void
  onClose: () => void
}

const TAB_ACTIVE = 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-800 shadow-btn dark:text-white'
const TAB_IDLE = 'bg-white/70 text-gray-500 hover:bg-pastel-blue/20 dark:bg-dream-surface dark:text-gray-300'

/**
 * EN: Render scheduler profile creation/edition modal with template picker, advanced toggle, and isolated dry-run preview.
 * JA: テンプレート選択、詳細設定トグル、およびドラフト検証モーダルを備えたスケジューラプロファイルダイアログを描画する。
 */
export default function SchedulerProfileModal({
  profile,
  serverId,
  servers,
  backupProfiles,
  onSave,
  onClose,
}: Props) {
  const { t } = useI18n()
  const {
    state,
    definitions,
    defsError,
    presetOptions,
    taskDefs,
    taskCategories,
    taskMeta,
    credentials,
    schedulerProfiles,
    discordTemplates,
    update,
    updateConfig,
    replaceFormState,
    buildSubmitPayload,
    validateForm,
  } = useSchedulerProfileForm(profile, serverId)

  const [step, setStep] = useState<'template' | 'editor'>(() => (profile ? 'editor' : 'template'))
  const [showAdvanced, setShowAdvanced] = useState<boolean>(() =>
    profile ? hasAdvancedSchedulerConfig(state.config, serverId) : false,
  )
  const [tab, setTab] = useState<SchedulerModalTab>('basic')
  const [showDraftDryRun, setShowDraftDryRun] = useState(false)

  const handleSelectTemplate = (templateId: SchedulerTemplateId) => {
    const next = buildFormStateFromTemplate(templateId, { t, serverId, servers, backupProfiles })
    replaceFormState(next)
    setShowAdvanced(hasAdvancedSchedulerConfig(next.config, serverId))
    setTab('basic')
    setStep('editor')
  }

  const runValidation = () => {
    const check = validateForm(t)
    if (!check.error) return true
    if (check.tab) setTab(check.tab)
    toast.error(check.error)
    return false
  }

  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    if (runValidation()) onSave(buildSubmitPayload())
  }

  const isAdminMode = !serverId
  const condCount = countConditionLeaves(state.config.conditions)
  const taskCount = state.tasks.length
  const tabs: { id: SchedulerModalTab; label: string; icon: any; show: boolean; count?: number }[] = [
    { id: 'basic', label: t('scheduler.tab_basic'), icon: Settings, show: true },
    { id: 'schedule', label: t('scheduler.tab_schedule'), icon: Calendar, show: true },
    { id: 'tasks', label: t('scheduler.tab_tasks'), icon: ListOrdered, show: true, count: taskCount },
    { id: 'conditions', label: t('scheduler.tab_conditions'), icon: Filter, show: showAdvanced, count: condCount },
    { id: 'execution', label: t('scheduler.tab_execution'), icon: ShieldCheck, show: showAdvanced },
  ]

  const toggleAdvanced = () => {
    setShowAdvanced((prev) => {
      const next = !prev
      if (!next && (tab === 'conditions' || tab === 'execution')) setTab('basic')
      return next
    })
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-2 backdrop-blur-sm sm:p-4"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <motion.div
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
          className="absolute right-4 top-4 rounded-2xl p-2 text-gray-400 transition hover:bg-white/70 dark:hover:bg-dream-surface"
        >
          <X size={18} />
        </button>

        <div className="mb-3 flex flex-wrap items-center justify-between gap-2 pr-10">
          <h2 className="text-xl font-black text-gray-800 dark:text-white">
            {profile
              ? t('scheduler.edit_profile')
              : step === 'template'
                ? t('scheduler.templates.gallery_title')
                : t('scheduler.create_profile')}
          </h2>

          {step === 'editor' && (
            <div className="flex flex-wrap items-center gap-2">
              {!profile && (
                <button
                  type="button"
                  onClick={() => setStep('template')}
                  className="inline-flex items-center gap-1 rounded-2xl border border-pastel-pink/40 bg-pastel-pink/15 px-3 py-1.5 text-xs font-bold text-gray-700 transition-colors hover:bg-pastel-pink/25 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200"
                >
                  <Sparkles size={13} className="text-pastel-pink dark:text-dream-neon-pink" />
                  <span>{t('scheduler.templates.back_to_gallery')}</span>
                </button>
              )}
              <button
                type="button"
                onClick={() => { if (runValidation()) setShowDraftDryRun(true) }}
                className="inline-flex items-center gap-1.5 rounded-2xl border border-violet-300/60 bg-violet-50 px-3 py-1.5 text-xs font-bold text-violet-700 transition-colors hover:bg-violet-100 dark:border-dream-neon-purple/40 dark:bg-dream-neon-purple/15 dark:text-violet-200"
              >
                <FlaskConical size={13} />
                <span>{t('scheduler.draft_dry_run_btn')}</span>
              </button>
              <button
                type="button"
                onClick={toggleAdvanced}
                className={`inline-flex items-center gap-1.5 rounded-2xl border px-3 py-1.5 text-xs font-bold transition-colors ${
                  showAdvanced
                    ? 'border-pastel-purple bg-pastel-purple/20 text-purple-800 dark:border-dream-neon-purple dark:bg-dream-neon-purple/20 dark:text-white'
                    : 'border-pastel-blue/40 bg-white/80 text-gray-600 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200'
                }`}
              >
                <SlidersHorizontal size={13} />
                <span>
                  {showAdvanced ? t('scheduler.hide_advanced_options') : t('scheduler.show_advanced_options')}
                </span>
              </button>
            </div>
          )}
        </div>

        {step === 'template' ? (
          <div className="flex-1 overflow-y-auto pr-1">
            <SchedulerTemplateGallery onSelect={handleSelectTemplate} />
          </div>
        ) : (
          <>
            <div className="mb-3 flex flex-wrap gap-2 border-b border-pastel-blue/20 pb-3 dark:border-dream-border">
              {tabs
                .filter((tabDef) => tabDef.show)
                .map((tabDef) => (
                  <button
                    key={tabDef.id}
                    type="button"
                    onClick={() => setTab(tabDef.id)}
                    className={`inline-flex items-center gap-1.5 rounded-2xl px-3 py-1.5 text-xs font-black transition ${
                      tab === tabDef.id ? TAB_ACTIVE : TAB_IDLE
                    }`}
                  >
                    <tabDef.icon size={12} className="shrink-0" />
                    <span>{tabDef.label}</span>
                    {typeof tabDef.count === 'number' && (
                      <span className="rounded-full bg-white/70 px-1.5 py-0.5 text-[10px] font-black text-gray-700 dark:bg-dream-bg/80 dark:text-gray-200">
                        {tabDef.count}
                      </span>
                    )}
                  </button>
                ))}
            </div>

            <form
              onSubmit={submit}
              className={`grid flex-1 gap-3 overflow-y-auto pr-1 sm:pr-2 ${
                tab === 'tasks'
                  ? 'grid-cols-1'
                  : 'lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]'
              }`}
            >
              <SchedulerProfileFormBody
                tab={tab}
                state={state}
                definitions={definitions}
                defsError={defsError}
                presetOptions={presetOptions}
                taskDefs={taskDefs}
                taskCategories={taskCategories}
                taskMeta={taskMeta}
                credentials={credentials}
                schedulerProfiles={schedulerProfiles}
                discordTemplates={discordTemplates}
                servers={servers}
                backupProfiles={backupProfiles}
                serverId={serverId}
                isAdminMode={isAdminMode}
                update={update}
                updateConfig={updateConfig}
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
          <SchedulerDraftDryRunModal
            open={showDraftDryRun}
            serverId={serverId}
            draftPayload={buildSubmitPayload()}
            onClose={() => setShowDraftDryRun(false)}
          />
        )}
      </AnimatePresence>
    </motion.div>
  )
}
