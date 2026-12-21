'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Alert rule administration page configuring threshold rules, silencing, dry-run evaluation, and notification channels.
 * JA: しきい値ルール、一時サイレンス、無副作用ドライラン評価、および通知チャンネルを設定・管理するアラートルール運用ページ。
 */

import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import toast from 'react-hot-toast'
import { BellRing, History, Plus } from 'lucide-react'
import { AnimatePresence } from 'framer-motion'

import AlertChannelSettingsCard from '@/components/alerts/AlertChannelSettingsCard'
import AlertRuleCard, { type AlertRuleItem } from '@/components/alerts/AlertRuleCard'
import AlertRuleDryRunModal from '@/components/alerts/AlertRuleDryRunModal'
import AlertRuleModal, { type AlertRuleFormData } from '@/components/alerts/AlertRuleModal'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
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

  return (
    <AppLayout requiredPermission="menu.alerts.read" title={t('alerts.title_rules')} maxWidth="standard">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="flex items-center gap-2 text-xl font-black text-gray-800 dark:text-white">
            <BellRing size={22} /> {t('alerts.title_rules')}
          </h1>
          <div className="ml-auto flex gap-2">
            <Link
              href="/alerts/incidents"
              className="flex items-center gap-1 rounded-xl bg-white px-3 py-2 text-sm font-bold text-gray-600 shadow-btn dark:bg-dream-surface dark:text-gray-300"
            >
              <History size={16} /> {t('alerts.title_incidents')}
            </Link>
            {canWrite && (
              <button
                type="button"
                onClick={() => { setEditing(null); setModalOpen(true) }}
                className="btn-puffy flex items-center gap-1 px-3 py-2 text-sm font-black text-gray-800"
              >
                <Plus size={16} /> {t('alerts.create_rule')}
              </button>
            )}
          </div>
        </div>

        <div className={canSettings ? 'grid grid-cols-1 items-start gap-6 xl:grid-cols-12' : ''}>
          <div className={canSettings ? 'min-w-0 space-y-3 xl:col-span-8' : 'space-y-3'}>
            {view === 'loading' && <LoadingSpinner className="py-10" />}
            {view === 'error' && (
              <div className="card-puffy p-6 text-center text-sm font-bold text-red-500 dark:text-red-300" role="alert">{error}</div>
            )}
            {view === 'empty' && (
              <div className="card-puffy p-10 text-center">
                <p className="font-black text-gray-500 dark:text-gray-300">{t('alerts.empty_rules')}</p>
                <p className="mt-1 text-sm text-gray-400">{t('alerts.empty_rules_desc')}</p>
              </div>
            )}
            {view === 'ready' && (
              <div className="space-y-3">
                {rules.map((rule) => (
                  <AlertRuleCard
                    key={rule.id}
                    rule={rule}
                    servers={servers}
                    canWrite={canWrite}
                    onDryRun={() => setDryRunTarget(rule)}
                    onSilence={(mins) => void handleSilence(rule, mins)}
                    onToggle={() => void toggleRule(rule)}
                    onEdit={() => { setEditing(rule); setModalOpen(true) }}
                    onDelete={() => setDeleteTarget(rule)}
                  />
                ))}
              </div>
            )}
          </div>

          {canSettings && (
            <div className="min-w-0 xl:sticky xl:top-20 xl:col-span-4">
              <AlertChannelSettingsCard
                settings={channelSettings}
                onChange={setChannelSettings}
                onSave={saveChannelSettings}
              />
            </div>
          )}
        </div>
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

      <AnimatePresence>
        {dryRunTarget && (
          <AlertRuleDryRunModal
            open={Boolean(dryRunTarget)}
            ruleId={dryRunTarget.id}
            ruleName={dryRunTarget.name || t(`alerts.metric_${dryRunTarget.metric}`)}
            onClose={() => setDryRunTarget(null)}
          />
        )}
      </AnimatePresence>

      <ConfirmActionModal
        open={Boolean(deleteTarget)}
        tone="danger"
        title={t('alerts.delete_rule')}
        description={deleteTarget ? t('alerts.confirm_delete', { name: deleteTarget.name || deleteTarget.metric }) : ''}
        confirmLabel={t('alerts.delete_rule')}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={confirmRemoveRule}
      />
    </AppLayout>
  )
}
