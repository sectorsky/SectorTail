'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Alert rule administration page configuring threshold rules, silencing, dry-run evaluation, and notification channels.
 * JA: しきい値ルール、一時サイレンス、無副作用ドライラン評価、および通知チャンネルを設定・管理するアラートルール運用ページ。
 */

import { useCallback, useEffect, useState } from 'react'
import toast from 'react-hot-toast'
import { Plus } from 'lucide-react'

import AlertChannelSettingsCard from '@/components/alerts/AlertChannelSettingsCard'
import AlertRuleCard from '@/components/alerts/AlertRuleCard'
import AlertRuleDryRunModal from '@/components/alerts/AlertRuleDryRunModal'
import AlertRuleModal from '@/components/alerts/AlertRuleModal'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import AppLayout from '@/components/layout/AppLayout'
import NoticeTabs from '@/components/layout/NoticeTabs'
import EmptyState from '@/components/ui/EmptyState'
import PageIntro from '@/components/ui/PageIntro'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import type { AlertRuleFormData, AlertRuleItem } from '@/lib/alertRules'
import { alertApi, serverApi, settingsApi } from '@/lib/api'
import { PERM } from '@/lib/permissions'
import { extractErrorMessage } from '@/lib/utils'

export default function AlertsPage() {
  const { t } = useI18n()
  const { user, hasPermission } = useAuth()
  const isAdmin = user?.role === 'admin'
  const canWrite = isAdmin || hasPermission(PERM.ALERT_RULE_WRITE)
  const canSettings = isAdmin || hasPermission(PERM.MENU_SETTINGS_WRITE)

  const [rules, setRules] = useState<AlertRuleItem[]>([])
  const [servers, setServers] = useState<{ id: string; name: string; display_name?: string }[]>([])
  const [channels, setChannels] = useState<Record<string, boolean>>({ web: true })
  const [view, setView] = useState<'loading' | 'ready' | 'empty' | 'error'>('loading')
  const [error, setError] = useState('')
  const [editing, setEditing] = useState<AlertRuleItem | null>(null)
  const [modalOpen, setModalOpen] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<AlertRuleItem | null>(null)
  const [dryRunTarget, setDryRunTarget] = useState<AlertRuleItem | null>(null)
  const [channelSettings, setChannelSettings] = useState<Record<string, string>>({})

  const load = useCallback(async () => {
    setView('loading')
    try {
      const [r, c, s] = await Promise.all([
        alertApi.listRules(),
        alertApi.capabilities(),
        serverApi.list(),
      ])
      setRules(r.data)
      setChannels(c.data.channels || { web: true })
      setServers(s.data)
      setView(r.data.length === 0 ? 'empty' : 'ready')
    } catch (e) {
      setView('error')
      setError(extractErrorMessage(e, t('alerts.error_load'), t))
    }
  }, [t])

  useEffect(() => { void load() }, [load])

  useEffect(() => {
    if (!canSettings) return
    settingsApi.get().then((r) => {
      const keys = [
        'alert_eval_interval_seconds',
        'alert_smtp_host', 'alert_smtp_port', 'alert_smtp_user', 'alert_smtp_password',
        'alert_smtp_from', 'alert_smtp_to', 'alert_smtp_tls', 'alert_webhook_url',
        'alert_discord_template_json',
      ]
      const out: Record<string, string> = {}
      keys.forEach((k) => { out[k] = r.data[k] ?? '' })
      setChannelSettings(out)
    }).catch(() => {})
  }, [canSettings])

  const saveRule = async (data: AlertRuleFormData) => {
    try {
      if (editing?.id) await alertApi.updateRule(editing.id, data)
      else await alertApi.createRule(data)
      toast.success(t('alerts.rule_saved'))
      setModalOpen(false)
      setEditing(null)
      void load()
    } catch (e) {
      toast.error(extractErrorMessage(e, t('alerts.save_error'), t))
    }
  }

  const confirmRemoveRule = async () => {
    if (!deleteTarget) return
    try {
      await alertApi.deleteRule(deleteTarget.id)
      toast.success(t('alerts.rule_deleted'))
      setDeleteTarget(null)
      void load()
    } catch (e) {
      toast.error(extractErrorMessage(e, t('alerts.save_error'), t))
    }
  }

  const toggleRule = async (rule: AlertRuleItem) => {
    try {
      await alertApi.toggleRule(rule.id)
      void load()
    } catch (e) {
      toast.error(extractErrorMessage(e, t('alerts.save_error'), t))
    }
  }

  const handleSilence = async (rule: AlertRuleItem, minutes: number | null) => {
    try {
      await alertApi.silenceRule(rule.id, minutes === null ? { clear: true } : { minutes })
      toast.success(minutes === null ? t('alerts.unsilenced_toast') : t('alerts.silenced_toast'))
      void load()
    } catch (e) {
      toast.error(extractErrorMessage(e, t('alerts.save_error'), t))
    }
  }

  const saveChannelSettings = async () => {
    try {
      await settingsApi.update(channelSettings)
      toast.success(t('alerts.settings_saved'))
      void load()
    } catch (e) {
      toast.error(extractErrorMessage(e, t('alerts.save_error'), t))
    }
  }

  const openEditor = (rule: AlertRuleItem | null) => { setEditing(rule); setModalOpen(true) }
  const createButton = canWrite && (
    <button type="button" onClick={() => openEditor(null)} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-5 text-sm">
      <Plus size={17} aria-hidden="true" /> {t('alerts.create_rule')}
    </button>
  )

  return (
    <AppLayout requiredPermission="menu.alerts.read" title={t('alerts.title_rules')} maxWidth="narrow">
      <div className="space-y-5">
        <NoticeTabs active="rules" />
        <PageIntro description={t('alerts.rules_description')} actions={view !== 'empty' && createButton} />

        {view === 'loading' && rules.length === 0 && <LoadingSpinner className="py-12" />}
        {view === 'error' && <p role="alert" className="card-puffy px-6 py-8 text-center text-sm font-bold text-red-600 dark:text-red-300">{error}</p>}
        {view === 'empty' && <EmptyState pose="point" title={t('alerts.empty_rules')} description={t('alerts.empty_rules_desc')} actions={createButton} />}
        {(view === 'ready' || view === 'loading') && rules.length > 0 && (
          <div className="space-y-3">
            {rules.map((rule) => (
              <AlertRuleCard
                key={rule.id}
                rule={rule}
                servers={servers}
                canWrite={canWrite}
                onDryRun={() => setDryRunTarget(rule)}
                onSilence={(minutes) => void handleSilence(rule, minutes)}
                onToggle={() => void toggleRule(rule)}
                onEdit={() => openEditor(rule)}
                onDelete={() => setDeleteTarget(rule)}
              />
            ))}
          </div>
        )}

        {canSettings && <AlertChannelSettingsCard settings={channelSettings} onChange={setChannelSettings} onSave={saveChannelSettings} />}
      </div>

      {modalOpen && (
        <AlertRuleModal
          servers={servers}
          availableChannels={channels}
          initial={editing ?? undefined}
          isAdmin={isAdmin}
          onClose={() => { setModalOpen(false); setEditing(null) }}
          onSubmit={saveRule}
        />
      )}

      <AlertRuleDryRunModal
        open={dryRunTarget !== null}
        ruleId={dryRunTarget?.id}
        ruleName={dryRunTarget ? dryRunTarget.name || t(`alerts.metric_${dryRunTarget.metric}`) : undefined}
        onClose={() => setDryRunTarget(null)}
      />

      <ConfirmActionModal
        open={Boolean(deleteTarget)}
        tone="danger"
        title={t('alerts.confirm_delete_title')}
        description={deleteTarget ? t('alerts.confirm_delete', { name: deleteTarget.name || deleteTarget.metric }) : ''}
        confirmLabel={t('alerts.delete_rule')}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={confirmRemoveRule}
      />
    </AppLayout>
  )
}
