'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Automation list with type tabs and actions, shared by the global and per-server pages.
 * JA: 種別タブと操作を備え、全体画面とサーバー別画面で共用するオートメーション一覧。
 */

import { AnimatePresence, motion } from 'framer-motion'
import { FlaskConical, History, Plus, Upload, Workflow } from 'lucide-react'
import Link from 'next/link'
import { usePathname, useRouter, useSearchParams } from 'next/navigation'
import { useEffect, useRef, useState } from 'react'

import AutomationConfirmationsBanner from '@/components/automation/AutomationConfirmationsBanner'
import AutomationExecutionHistoryDrawer from '@/components/automation/AutomationExecutionHistoryDrawer'
import AutomationProfileCard from '@/components/automation/AutomationProfileCard'
import AutomationProfileModal from '@/components/automation/AutomationProfileModal'
import AutomationRunNowModal from '@/components/automation/AutomationRunNowModal'
import type { AutomationTemplateId } from '@/components/automation/automationTemplates'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { useAutomations } from '@/hooks/useAutomations'
import type { Automation, TriggerType } from '@/lib/automation'
import { langToBcp47 } from '@/lib/utils'

const FILTERS = ['all', 'schedule', 'event'] as const
type Filter = 'all' | TriggerType

const TOOL_BTN =
  'flex items-center gap-1.5 rounded-2xl border border-pastel-blue/40 bg-white/80 px-3 py-2 text-xs font-bold text-gray-700 shadow-xs transition hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200 dark:hover:bg-dream-bg'

interface Props {
  serverId?: string
  canWrite: boolean
  canExecute: boolean
}

export default function AutomationListView({ serverId, canWrite, canExecute }: Props) {
  const { t, lang } = useI18n()
  const router = useRouter()
  const pathname = usePathname()
  const searchParams = useSearchParams()
  const api = useAutomations(serverId)
  const importInputRef = useRef<HTMLInputElement>(null)
  const [editing, setEditing] = useState<{ automation: Automation | null } | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<Automation | null>(null)
  const [runNowTarget, setRunNowTarget] = useState<Automation | null>(null)
  const [historyTarget, setHistoryTarget] = useState<{ profileId?: string; name?: string } | null>(null)

  // EN: Keep the tab in the URL so it survives reloads and can be shared.
  // JA: 再読み込みや共有でも維持されるよう、選択中のタブを URL に保持する。
  const requested = searchParams.get('type')
  const filter: Filter = requested === 'schedule' || requested === 'event' ? requested : 'all'
  const setFilter = (next: Filter) =>
    router.replace(next === 'all' ? pathname : `${pathname}?type=${next}`, { scroll: false })
  // EN: Lets other pages link straight to a prefilled editor. The parameter is dropped so a reload does not reopen it.
  // JA: 他の画面から入力済みの編集画面へ直接移動できるようにする。再読み込みで再び開かないよう、パラメータは取り除く。
  const [initialTemplate, setInitialTemplate] = useState<AutomationTemplateId | undefined>()
  const createRequested = searchParams.get('create')
  useEffect(() => {
    if (createRequested !== 'world_reset' || api.loading || !canWrite) return
    setInitialTemplate('monthly_world_reset')
    setEditing({ automation: null })
    router.replace(pathname, { scroll: false })
  }, [createRequested, api.loading, canWrite, router, pathname])
  const closeEditor = () => { setEditing(null); setInitialTemplate(undefined) }
  const countOf = (type: Filter) =>
    type === 'all' ? api.automations.length : api.automations.filter((a) => a.trigger.type === type).length
  const visible = api.automations.filter((a) => filter === 'all' || a.trigger.type === filter)

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="flex items-center gap-2.5 font-black text-gray-800 dark:text-white">
          <Workflow size={20} className="text-pink-400 dark:text-dream-neon-pink" />
          {t('automation.title')}
          {!serverId && <span className="text-sm text-gray-400">{t('automation.scope_global')}</span>}
        </h2>
        <div className="flex flex-wrap items-center gap-2">
          <button type="button" onClick={() => setHistoryTarget({})} className={TOOL_BTN}>
            <History size={14} /> {t('automation.history.open_all')}
          </button>
          <Link href={`${pathname}/test`} title={t('automation.test_console.open_tooltip')} className={TOOL_BTN}>
            <FlaskConical size={14} /> {t('automation.test_console.open_button')}
          </Link>
          {canWrite && (
            <>
              <input
                ref={importInputRef}
                type="file"
                accept=".json,application/json"
                aria-label={t('automation.import_json')}
                className="hidden"
                onChange={(e) => {
                  const file = e.target.files?.[0]
                  e.target.value = ''
                  if (file) void api.importJson(file)
                }}
              />
              <button type="button" onClick={() => importInputRef.current?.click()} className={TOOL_BTN}>
                <Upload size={14} /> {t('automation.import_json')}
              </button>
              <motion.button
                type="button"
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={() => setEditing({ automation: null })}
                className="btn-puffy flex items-center gap-2 px-4 py-2.5 text-sm font-bold text-gray-700"
              >
                <Plus size={14} /> {t('automation.create_profile')}
              </motion.button>
            </>
          )}
        </div>
      </div>

      <AutomationConfirmationsBanner
        confirmations={api.confirmations}
        actingConfId={api.actingConfId}
        locale={langToBcp47(lang)}
        showServerName={!serverId}
        canExecute={canExecute}
        onDecision={api.decideConfirmation}
      />

      <div role="tablist" aria-label={t('automation.filter.label')} className="grid grid-cols-3 gap-1.5 rounded-2xl bg-pastel-blue/15 p-1 sm:inline-grid sm:min-w-96 dark:bg-dream-bg/60">
        {FILTERS.map((type) => (
          <button
            key={type}
            type="button"
            role="tab"
            aria-selected={filter === type}
            onClick={() => setFilter(type)}
            className={`flex min-w-0 items-center justify-center gap-1.5 rounded-xl px-2 py-2 text-xs font-black transition sm:px-4 ${
              filter === type
                ? 'bg-white text-gray-800 shadow-sm dark:bg-dream-surface dark:text-white'
                : 'text-gray-500 hover:bg-white/50 dark:text-gray-300 dark:hover:bg-dream-surface/50'
            }`}
          >
            <span className="truncate">{t(type === 'all' ? 'automation.filter.all' : `automation.type.${type}`)}</span>
            <span className="rounded-full bg-pastel-blue/30 px-1.5 text-[10px] dark:bg-dream-border">{countOf(type)}</span>
          </button>
        ))}
      </div>

      {api.loading ? (
        <LoadingSpinner className="py-12" />
      ) : visible.length === 0 ? (
        <p className="rounded-3xl border-2 border-dashed border-pastel-blue/30 py-10 text-center text-sm text-gray-400 dark:border-dream-border">
          {t(filter === 'all' ? 'automation.no_profiles' : 'automation.filter.empty')}
        </p>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {visible.map((item) => (
            <AutomationProfileCard
              key={item.id}
              profile={item}
              servers={serverId ? undefined : api.servers}
              testHref={`${pathname}/test?profileId=${encodeURIComponent(item.id)}`}
              isRunning={api.runningIds.has(item.id)}
              canExecute={canExecute}
              canWrite={canWrite}
              onRunNow={() => setRunNowTarget(item)}
              onHistory={() => setHistoryTarget({ profileId: item.id, name: item.name })}
              onDuplicate={() => void api.duplicate(item.id)}
              onExport={() => void api.exportJson(item)}
              onToggle={() => void api.toggle(item)}
              onEdit={() => setEditing({ automation: item })}
              onDelete={() => setDeleteTarget(item)}
            />
          ))}
        </div>
      )}

      <AnimatePresence>
        {editing && (
          <AutomationProfileModal
            profile={editing.automation}
            serverId={serverId}
            servers={api.servers}
            backupProfiles={api.backupProfiles}
            initialTemplate={initialTemplate}
            onSave={async (data) => { if (await api.save(data, editing.automation?.id)) closeEditor() }}
            onClose={closeEditor}
          />
        )}
        {historyTarget && (
          <AutomationExecutionHistoryDrawer
            open
            serverId={serverId}
            profileId={historyTarget.profileId}
            profileName={historyTarget.name}
            onClose={() => setHistoryTarget(null)}
          />
        )}
      </AnimatePresence>

      <ConfirmActionModal
        open={Boolean(deleteTarget)}
        tone="danger"
        title={t('common.delete')}
        description={deleteTarget ? t('automation.delete_confirm', { name: deleteTarget.name }) : ''}
        confirmLabel={t('common.delete')}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={async () => { if (deleteTarget && (await api.remove(deleteTarget.id))) setDeleteTarget(null) }}
      />
      <AutomationRunNowModal
        profile={runNowTarget}
        loading={Boolean(runNowTarget && api.runningIds.has(runNowTarget.id))}
        onCancel={() => setRunNowTarget(null)}
        onConfirm={async ({ bypassConditions }) => {
          if (!runNowTarget) return
          await api.runNow(runNowTarget.id, bypassConditions)
          setRunNowTarget(null)
        }}
      />
    </div>
  )
}
