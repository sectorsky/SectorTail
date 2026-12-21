'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Alert notification channels and evaluation engine interval configuration card with connectivity tests.
 * JA: アラート通知チャネル設定および評価エンジン実行間隔を設定し、疎通テストを行うカードコンポーネント。
 */

import { useState } from 'react'
import toast from 'react-hot-toast'
import { Send } from 'lucide-react'
import Tooltip from '@/components/Tooltip'
import { alertApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'

import AlertDiscordChannelSection from './AlertDiscordChannelSection'

const SMTP_PRESETS = [
  { id: 'gmail', label: 'Gmail', host: 'smtp.gmail.com', port: '587' },
  { id: 'outlook', label: 'Outlook / M365', host: 'smtp.office365.com', port: '587' },
  { id: 'sendgrid', label: 'SendGrid', host: 'smtp.sendgrid.net', port: '587' },
  { id: 'custom', labelKey: 'alerts.smtp_presets_custom', host: '', port: '587' },
] as const

const FIELD_TOOLTIP_KEYS: Partial<Record<string, string>> = {
  alert_smtp_port: 'alerts.tip_smtp_port',
  alert_smtp_to: 'alerts.tip_smtp_to',
  alert_webhook_url: 'alerts.tip_webhook_url',
}

interface Props {
  settings: Record<string, string>
  onChange: (next: Record<string, string>) => void
  onSave: () => Promise<void>
}

export default function AlertChannelSettingsCard({ settings, onChange, onSave }: Props) {
  const { t } = useI18n()
  const [testing, setTesting] = useState<'email' | 'webhook' | 'discord' | null>(null)
  const [saving, setSaving] = useState(false)

  const inputCls =
    'w-full rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm font-semibold text-gray-800 focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white'

  const handleSave = async () => {
    setSaving(true)
    try {
      await onSave()
    } finally {
      setSaving(false)
    }
  }

  const handleTest = async (channel: 'email' | 'webhook' | 'discord') => {
    setTesting(channel)
    try {
      const res = await alertApi.testChannel(channel)
      if (res.data?.ok) {
        toast.success(t('alerts.test_success', { channel: t(`alerts.channel_${channel}`) }))
      } else if (res.data?.status === 'not_configured') {
        toast.error(t('alerts.test_not_configured', { channel: t(`alerts.channel_${channel}`) }))
      } else {
        toast.error(t('alerts.test_failed', { reason: res.data?.status || 'error' }))
      }
    } catch (e) {
      toast.error(extractErrorMessage(e, t('alerts.test_failed', { reason: '' }), t))
    } finally {
      setTesting(null)
    }
  }

  return (
    <div className="card-puffy p-6 xl:max-h-[calc(100vh-6rem)] xl:overflow-y-auto">
      <h2 className="mb-1 font-black text-gray-800 dark:text-white">{t('alerts.channel_settings_title')}</h2>
      <p className="mb-4 text-xs text-gray-400">{t('alerts.settings_hint')}</p>
      <div className="mb-3 rounded-2xl border border-pastel-blue/30 bg-pastel-blue/5 p-2.5 dark:border-dream-border dark:bg-dream-bg/40">
        <p className="mb-1.5 text-[11px] font-black text-gray-600 dark:text-gray-300">
          {t('alerts.smtp_presets_title')}
        </p>
        <div className="flex flex-wrap gap-1.5">
          {SMTP_PRESETS.map((preset) => (
            <button
              key={preset.id}
              type="button"
              onClick={() =>
                onChange({
                  ...settings,
                  alert_smtp_host: preset.host,
                  alert_smtp_port: preset.port,
                  alert_smtp_tls: 'true',
                })
              }
              className="rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 text-[11px] font-bold text-gray-700 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
            >
              {'label' in preset ? preset.label : t(preset.labelKey)}
            </button>
          ))}
        </div>
      </div>
      <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 xl:grid-cols-1">
        <div>
          <label className="mb-1 block text-xs font-black text-gray-500 dark:text-gray-300">
            {t('alerts.set_alert_eval_interval_seconds')}
          </label>
          <input
            type="number"
            min={10}
            max={3600}
            className={inputCls}
            value={settings.alert_eval_interval_seconds ?? '30'}
            onChange={(e) => onChange({ ...settings, alert_eval_interval_seconds: e.target.value })}
          />
        </div>
        {([
          ['alert_smtp_host', 'text'],
          ['alert_smtp_port', 'text'],
          ['alert_smtp_user', 'text'],
          ['alert_smtp_password', 'password'],
          ['alert_smtp_from', 'text'],
          ['alert_smtp_to', 'text'],
          ['alert_webhook_url', 'password'],
        ] as const).map(([key, type]) => (
          <div key={key}>
            <label className="mb-1 flex items-center gap-1.5 text-xs font-black text-gray-500 dark:text-gray-300">
              <span>{t(`alerts.set_${key}`)}</span>
              {FIELD_TOOLTIP_KEYS[key] && <Tooltip text={t(FIELD_TOOLTIP_KEYS[key]!)} />}
            </label>
            <input
              type={type}
              className={inputCls}
              autoComplete="new-password"
              value={settings[key] ?? ''}
              onChange={(e) => onChange({ ...settings, [key]: e.target.value })}
            />
          </div>
        ))}
        <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300 sm:col-span-2 xl:col-span-1">
          <input
            type="checkbox"
            checked={(settings.alert_smtp_tls ?? 'true') === 'true'}
            onChange={(e) => onChange({ ...settings, alert_smtp_tls: e.target.checked ? 'true' : 'false' })}
          />
          <span>{t('alerts.set_alert_smtp_tls')}</span>
          <Tooltip text={t('alerts.tip_smtp_tls')} />
        </label>
      </div>
      <AlertDiscordChannelSection
        settings={settings}
        onChange={onChange}
        disabled={saving || testing !== null}
      />
      <div className="mt-4 flex flex-wrap items-center justify-end gap-2">
        <button
          type="button"
          disabled={testing !== null || saving}
          onClick={() => handleTest('discord')}
          className="flex items-center gap-1.5 rounded-xl border-2 border-pastel-purple/50 bg-white px-3 py-2 text-xs font-bold text-gray-700 hover:bg-pastel-purple/15 disabled:opacity-40 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
        >
          <Send size={13} />
          {testing === 'discord' ? t('common.loading') : t('alerts.test_discord')}
        </button>
        <button
          type="button"
          disabled={testing !== null || saving}
          onClick={() => handleTest('email')}
          className="flex items-center gap-1.5 rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-xs font-bold text-gray-700 hover:bg-pastel-blue/15 disabled:opacity-40 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
        >
          <Send size={13} />
          {testing === 'email' ? t('common.loading') : t('alerts.test_smtp')}
        </button>
        <button
          type="button"
          disabled={testing !== null || saving}
          onClick={() => handleTest('webhook')}
          className="flex items-center gap-1.5 rounded-xl border-2 border-pastel-pink/50 bg-white px-3 py-2 text-xs font-bold text-gray-700 hover:bg-pastel-pink/15 disabled:opacity-40 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
        >
          <Send size={13} />
          {testing === 'webhook' ? t('common.loading') : t('alerts.test_webhook')}
        </button>
        <button
          type="button"
          disabled={saving || testing !== null}
          onClick={handleSave}
          className="btn-puffy px-4 py-2 text-sm font-black text-gray-800 disabled:opacity-40"
        >
          {t('common.save')}
        </button>
      </div>
    </div>
  )
}
