'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Where notifications are sent besides the app: email, a generic webhook, and the look of Discord messages.
 * JA: アプリ以外のお知らせの送り先。メール、汎用の Webhook、Discord に送る文面を設定する。
 */
import { useState, type ReactNode } from 'react'
import toast from 'react-hot-toast'
import { Send } from 'lucide-react'
import AlertDiscordChannelSection from '@/components/alerts/AlertDiscordChannelSection'
import AdvancedSection from '@/components/ui/AdvancedSection'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { alertApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

type Channel = 'email' | 'webhook' | 'discord'

const SMTP_PRESETS = [
  { id: 'gmail', label: 'Gmail', host: 'smtp.gmail.com' },
  { id: 'outlook', label: 'Outlook / Microsoft 365', host: 'smtp.office365.com' },
  { id: 'sendgrid', label: 'SendGrid', host: 'smtp.sendgrid.net' },
  { id: 'custom', label: null, host: '' },
] as const
const SMTP_PORT = '587'

interface Props {
  settings: Record<string, string>
  onChange: (next: Record<string, string>) => void
  onSave: () => Promise<void>
}

export default function AlertChannelSettingsCard({ settings, onChange, onSave }: Props) {
  const { t } = useI18n()
  const [testing, setTesting] = useState<Channel | null>(null)
  const [saving, setSaving] = useState(false)
  const busy = saving || testing !== null
  const patch = (next: Record<string, string>) => onChange({ ...settings, ...next })

  const handleSave = async () => {
    setSaving(true)
    try {
      await onSave()
    } finally {
      setSaving(false)
    }
  }

  const handleTest = async (channel: Channel) => {
    const name = t(`alerts.channel_${channel}`)
    setTesting(channel)
    try {
      const { data } = await alertApi.testChannel(channel)
      if (data?.ok) toast.success(t('alerts.test_success', { channel: name }))
      else if (data?.status === 'not_configured') toast.error(t('alerts.test_not_configured', { channel: name }))
      else toast.error(t('alerts.test_failed', { reason: data?.status || 'error' }))
    } catch (err) {
      toast.error(extractErrorMessage(err, t('alerts.test_failed', { reason: '' }), t))
    } finally {
      setTesting(null)
    }
  }

  const input = (key: string, type: 'text' | 'password' | 'number' = 'text', extra?: { hint?: string; placeholder?: string; min?: number; max?: number; fallback?: string }): ReactNode => (
    <Field label={t(`alerts.set_${key}`)} hint={extra?.hint}>
      <input
        type={type}
        min={extra?.min}
        max={extra?.max}
        value={settings[key] ?? extra?.fallback ?? ''}
        placeholder={extra?.placeholder}
        autoComplete="new-password"
        onChange={(event) => patch({ [key]: event.target.value })}
        className={INPUT_CLASS}
      />
    </Field>
  )

  const testButton = (channel: Channel) => (
    <button type="button" disabled={busy} onClick={() => void handleTest(channel)} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
      <Send size={16} aria-hidden="true" /> {testing === channel ? t('alerts.testing') : t('alerts.test_btn')}
    </button>
  )

  return (
    <SectionCard title={t('alerts.channel_settings_title')} description={t('alerts.settings_hint')}>
      <div className="space-y-3">
        <AdvancedSection title={t('alerts.channel_email')} contents={[settings.alert_smtp_host || t('alerts.not_configured')]}>
          <div>
            <p className="mb-2 text-sm font-bold text-gray-700 dark:text-gray-100">{t('alerts.smtp_presets_title')}</p>
            <div className="flex flex-wrap gap-2">
              {SMTP_PRESETS.map((preset) => (
                <button key={preset.id} type="button" onClick={() => patch({ alert_smtp_host: preset.host, alert_smtp_port: SMTP_PORT, alert_smtp_tls: 'true' })} className="btn-plain min-h-10 px-3.5 text-sm">
                  {preset.label ?? t('alerts.smtp_presets_custom')}
                </button>
              ))}
            </div>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            {input('alert_smtp_host')}
            {input('alert_smtp_port', 'text', { hint: t('alerts.tip_smtp_port') })}
            {input('alert_smtp_user')}
            {input('alert_smtp_password', 'password')}
            {input('alert_smtp_from')}
            {input('alert_smtp_to', 'text', { hint: t('alerts.tip_smtp_to') })}
          </div>
          <Switch
            checked={(settings.alert_smtp_tls ?? 'true') === 'true'}
            onChange={(checked) => patch({ alert_smtp_tls: String(checked) })}
            label={t('alerts.set_alert_smtp_tls')}
            description={t('alerts.tip_smtp_tls')}
          />
          {testButton('email')}
        </AdvancedSection>

        <AdvancedSection title={t('alerts.discord_section_title')} contents={[settings.alert_discord_template_json ? t('alerts.discord_custom') : t('alerts.discord_standard')]}>
          <AlertDiscordChannelSection settings={settings} onChange={onChange} disabled={busy} />
          {testButton('discord')}
        </AdvancedSection>

        <AdvancedSection title={t('alerts.channel_webhook')} contents={[settings.alert_webhook_url ? t('alerts.configured') : t('alerts.not_configured')]}>
          {input('alert_webhook_url', 'password', { hint: t('alerts.tip_webhook_url') })}
          {testButton('webhook')}
        </AdvancedSection>

        <AdvancedSection title={t('alerts.check_interval_title')} contents={[t('alerts.check_interval_value', { seconds: settings.alert_eval_interval_seconds || 30 })]}>
          {input('alert_eval_interval_seconds', 'number', { min: 10, max: 3600, fallback: '30', hint: t('alerts.check_interval_hint') })}
        </AdvancedSection>
      </div>
      <div className="mt-4 flex justify-end">
        <button type="button" disabled={busy} onClick={() => void handleSave()} className="btn-puffy min-h-11 min-w-32 px-6 text-sm disabled:opacity-50">
          {saving ? t('common.saving') : t('alerts.save_channels')}
        </button>
      </div>
    </SectionCard>
  )
}
