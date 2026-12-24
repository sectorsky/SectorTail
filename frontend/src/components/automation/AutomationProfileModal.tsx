'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Automation editor dialog: choose a trigger type, start from a template, then edit its trigger, conditions, and actions.
 * JA: オートメーション編集ダイアログ。種別の選択、テンプレートの選択、トリガー・条件・アクションの編集を順に行う。
 */

import { CalendarClock, ChevronLeft, Filter, FlaskConical, ListOrdered, Save, Settings, SlidersHorizontal } from 'lucide-react'
import { useEffect, useId, useState } from 'react'
import toast from 'react-hot-toast'

import AutomationDraftDryRunModal from '@/components/automation/AutomationDraftDryRunModal'
import AutomationProfileFormBody from '@/components/automation/AutomationProfileFormBody'
import AutomationTemplateGallery from '@/components/automation/AutomationTemplateGallery'
import { buildFormStateFromTemplate, type AutomationTemplateId } from '@/components/automation/automationTemplates'
import AutomationTypePicker from '@/components/automation/AutomationTypePicker'
import { useAutomationProfileForm } from '@/components/automation/useAutomationProfileForm'
import Dialog from '@/components/ui/Dialog'
import SectionNav from '@/components/ui/SectionNav'
import StepProgress from '@/components/ui/StepProgress'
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
  groupId?: string
  servers: any[]
  backupProfiles: any[]
  /** EN: Skip the choice steps and open the editor with this template. / JA: 選択画面を飛ばし、このテンプレートで編集画面を開く。 */
  initialTemplate?: AutomationTemplateId
  onSave: (data: AutomationPayload) => void
  onClose: () => void
}

type Step = 'type' | 'template' | 'editor'

export default function AutomationProfileModal({ profile, serverId, groupId, servers, backupProfiles, initialTemplate, onSave, onClose }: Props) {
  const { t } = useI18n()
  const formId = useId()
  const form = useAutomationProfileForm(profile, serverId, groupId)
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
    // EN: Forms inside dialogs opened from here bubble up and must not save the automation.
    // JA: この中から開いたダイアログの送信も伝わってくるため、保存として扱わない。
    if (e.target === e.currentTarget && runValidation()) onSave(form.buildSubmitPayload())
  }

  const title = profile
    ? t('automation.edit_profile')
    : t(step === 'type' ? 'automation.type_picker.title' : step === 'template' ? 'automation.templates.gallery_title' : 'automation.create_profile')

  return (
    <>
      <Dialog
        open
        onClose={onClose}
        closeOnBackdrop={step !== 'editor'}
        size={step === 'editor' ? 'xl' : 'lg'}
        title={title}
        eyebrow={!profile && <StepProgress current={step === 'type' ? 1 : step === 'template' ? 2 : 3} total={3} />}
        footer={step === 'type' ? undefined : (
          <>
            {!profile && (
              <button type="button" onClick={() => setStep(step === 'editor' ? 'template' : 'type')} className="btn-plain inline-flex min-h-12 items-center gap-1.5 px-4 text-base">
                <ChevronLeft size={18} aria-hidden="true" /> {t('common.back')}
              </button>
            )}
            {step === 'editor' && (
              <>
                <button type="button" onClick={() => { if (runValidation()) setShowDraftDryRun(true) }} className="btn-plain inline-flex min-h-12 items-center gap-2 px-4 text-base">
                  <FlaskConical size={18} aria-hidden="true" /> {t('automation.draft_dry_run_btn')}
                </button>
                <button type="submit" form={formId} className="btn-puffy ml-auto inline-flex min-h-12 flex-1 items-center justify-center gap-2 px-6 text-base sm:max-w-xs">
                  <Save size={18} aria-hidden="true" /> {t('common.save')}
                </button>
              </>
            )}
          </>
        )}
      >
        {step === 'type' && <AutomationTypePicker onSelect={(type) => { setNewType(type); setStep('template') }} />}
        {step === 'template' && <AutomationTemplateGallery type={newType} forGroup={Boolean(groupId)} onSelect={selectTemplate} />}
        {step === 'editor' && (
          <form id={formId} onSubmit={submit} className="space-y-5">
            <SectionNav
              fit="medium"
              label={title}
              active={tab}
              onSelect={(key) => setTab(key as AutomationFormTabId)}
              items={[
                { key: 'basic', label: t('automation.tab_basic'), icon: Settings },
                { key: 'trigger', label: t('automation.tab_trigger'), icon: CalendarClock },
                { key: 'conditions', label: t('automation.tab_conditions'), icon: Filter, count: collectConditionLeaves(state.definition.conditions).length },
                { key: 'tasks', label: t('automation.tab_tasks'), icon: ListOrdered, count: state.tasks.length },
                { key: 'execution', label: t('automation.tab_execution'), icon: SlidersHorizontal },
              ]}
            />
            <div className={tab === 'tasks' ? undefined : 'grid items-start gap-5 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]'}>
              <AutomationProfileFormBody
                tab={tab}
                form={form}
                servers={servers}
                backupProfiles={backupProfiles}
                serverId={serverId}
                groupId={groupId}
                onRequestTypeChange={(type) => form.changeTriggerType(type, serverId ? '' : servers[0]?.id)}
              />
            </div>
          </form>
        )}
      </Dialog>
      {showDraftDryRun && <AutomationDraftDryRunModal serverId={serverId} groupId={groupId} draft={form.buildSubmitPayload()} onClose={() => setShowDraftDryRun(false)} />}
    </>
  )
}
