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
import { alertApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'

interface Props {
  settings: Record<string, string>
  onChange: (next: Record<string, string>) => void
  onSave: () => Promise<void>
}

export default function AlertChannelSettingsCard({ settings, onChange, onSave }: Props) {
  const { t } = useI18n()
  const [testing, setTesting] = useState<'email' | 'webhook' | null>(null)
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

  const handleTest = async (channel: 'email' | 'webhook') => {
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
            <label className="mb-1 block text-xs font-black text-gray-500 dark:text-gray-300">
              {t(`alerts.set_${key}`)}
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
          {t('alerts.set_alert_smtp_tls')}
        </label>
      </div>
      <div className="mt-4 flex flex-wrap items-center justify-end gap-2">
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
