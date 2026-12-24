'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Automation list with type tabs and actions, shared by the global, per-server, and per-group pages.
 * JA: 種別タブと操作を備え、全体・サーバー別・サーバーグループ別の画面で共用するオートメーション一覧。
 */

import { FlaskConical, History, Plus, Upload } from 'lucide-react'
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
import ActionMenu from '@/components/ui/ActionMenu'
import EmptyState from '@/components/ui/EmptyState'
import SegmentedTabs from '@/components/ui/SegmentedTabs'
import { useI18n } from '@/contexts/I18nContext'
import { useAutomations } from '@/hooks/useAutomations'
import type { Automation, TriggerType } from '@/lib/automation'
import { langToBcp47 } from '@/lib/utils'

const FILTERS = ['all', 'schedule', 'event'] as const
type Filter = 'all' | TriggerType

interface Props {
  serverId?: string
  /** EN: Server group instead of a server. JA: サーバーの代わりに指定するサーバーグループ。 */
  groupId?: string
  canWrite: boolean
  canExecute: boolean
}

export default function AutomationListView({ serverId, groupId, canWrite, canExecute }: Props) {
  const { t, lang } = useI18n()
  const router = useRouter()
  const pathname = usePathname()
  const searchParams = useSearchParams()
  const api = useAutomations(serverId, groupId)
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

  const createButton = canWrite && (
    <button type="button" onClick={() => setEditing({ automation: null })} className="btn-puffy inline-flex min-h-12 items-center gap-2 px-5 text-base">
      <Plus size={18} aria-hidden="true" /> {t('automation.create_profile')}
    </button>
  )

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <SegmentedTabs
          size="small"
          label={t('automation.filter.label')}
          value={filter}
          onChange={setFilter}
          options={FILTERS.map((type) => ({ key: type, label: t(type === 'all' ? 'automation.filter.all' : `automation.type.${type}`), count: countOf(type) }))}
          className="w-full sm:w-auto"
        />
        <div className="ml-auto flex items-center gap-2.5">
          {createButton}
          <ActionMenu
            items={[
              { key: 'history', label: t('automation.history.open_all'), icon: History, onSelect: () => setHistoryTarget({}) },
              { key: 'test', label: t('automation.test_console.open_button'), icon: FlaskConical, href: `${pathname}/test` },
              { key: 'import', label: t('automation.import_json'), icon: Upload, onSelect: () => importInputRef.current?.click(), hidden: !canWrite },
            ]}
          />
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
        </div>
      </div>

      <AutomationConfirmationsBanner
        confirmations={api.confirmations}
        actingConfId={api.actingConfId}
        locale={langToBcp47(lang)}
        showServerName={!serverId && !groupId}
        canExecute={canExecute}
        onDecision={api.decideConfirmation}
      />

      {api.loading ? (
        <LoadingSpinner className="py-12" />
      ) : visible.length === 0 ? (
        filter === 'all'
          ? <EmptyState title={t('automation.empty_title')} description={t(groupId ? 'automation.group_empty_desc' : 'automation.empty_desc')} actions={createButton} />
          : <p className="py-12 text-center text-sm font-medium text-gray-600 dark:text-gray-300">{t('automation.filter.empty')}</p>
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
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

      {editing && (
        <AutomationProfileModal
          profile={editing.automation}
          serverId={serverId}
          groupId={groupId}
          servers={api.servers}
          backupProfiles={api.backupProfiles}
          initialTemplate={initialTemplate}
          onSave={async (data) => { if (await api.save(data, editing.automation?.id)) closeEditor() }}
          onClose={closeEditor}
        />
      )}
      {historyTarget && (
        <AutomationExecutionHistoryDrawer serverId={serverId} groupId={groupId} profileId={historyTarget.profileId} profileName={historyTarget.name} onClose={() => setHistoryTarget(null)} />
      )}

      <ConfirmActionModal
        open={Boolean(deleteTarget)}
        tone="danger"
        title={t('automation.delete_title')}
        description={deleteTarget ? t('automation.delete_desc', { name: deleteTarget.name }) : ''}
        confirmLabel={t('common.delete')}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={async () => { if (deleteTarget && (await api.remove(deleteTarget.id))) setDeleteTarget(null) }}
      />
      {runNowTarget && (
        <AutomationRunNowModal
          profile={runNowTarget}
          loading={api.runningIds.has(runNowTarget.id)}
          onCancel={() => setRunNowTarget(null)}
          onConfirm={async ({ bypassConditions }) => {
            await api.runNow(runNowTarget.id, bypassConditions)
            setRunNowTarget(null)
          }}
        />
      )}
    </div>
  )
}
