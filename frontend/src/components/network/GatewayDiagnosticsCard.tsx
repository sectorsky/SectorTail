'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Says whether port forwarding works on this connection before listing any technical detail.
 * JA: この回線でポート開放を使えるかを先に示し、技術的な内訳はその後に置くカード。
 */
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { AlertTriangle, CheckCircle2, RefreshCw, Router, Save } from 'lucide-react'
import toast from 'react-hot-toast'
import LoadingSpinner from '@/components/LoadingSpinner'
import AdvancedSection from '@/components/ui/AdvancedSection'
import Field, { NumberInput } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import PrivateAddress from '@/components/ui/PrivateAddress'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { networkApi, type GatewayDiagnostics, type NetworkSettings } from '@/lib/api/network'
import { isReauthCancelled } from '@/lib/reauth'
import { cn, extractErrorMessage } from '@/lib/utils'

type Verdict = 'automatic' | 'manual' | 'unreachable' | 'docker'

export function judgePortForwarding(diagnostics: GatewayDiagnostics): Verdict {
  if (diagnostics.cgnat_suspected) return 'unreachable'
  if (diagnostics.upnp_available || diagnostics.natpmp_available) return 'automatic'
  return diagnostics.docker_bridge_suspected ? 'docker' : 'manual'
}

export default function GatewayDiagnosticsCard() {
  const { t } = useI18n()
  const [diagnostics, setDiagnostics] = useState<GatewayDiagnostics | null>(null)
  const [settings, setSettings] = useState<NetworkSettings | null>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [found, stored] = await Promise.all([networkApi.getDiagnostics(), networkApi.getSettings()])
      setDiagnostics(found.data)
      setSettings(stored.data)
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setLoading(false)
    }
  }, [t])
  useEffect(() => { void load() }, [load])

  const save = async (event: FormEvent) => {
    event.preventDefault()
    if (!settings) return
    setSaving(true)
    try {
      setSettings((await networkApi.updateSettings(settings)).data)
      toast.success(t('network.upnp.settings_saved'))
    } catch (err) {
      if (!isReauthCancelled(err)) toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setSaving(false)
    }
  }

  const verdict = diagnostics && judgePortForwarding(diagnostics)
  const good = verdict === 'automatic'
  const found = (available: boolean) => t(available ? 'network.diag.available' : 'network.diag.unavailable')
  const facts = diagnostics && [
    [t('network.diag.upnp_status'), found(diagnostics.upnp_available)],
    [t('network.diag.natpmp_status'), found(diagnostics.natpmp_available)],
    [t('network.diag.gateway'), diagnostics.gateway_ip],
    [t('network.diag.lan'), diagnostics.local_lan_ip],
    [t('network.diag.external_ip'), diagnostics.external_ip],
  ]

  return (
    <SectionCard
      title={t('network.diag.title')}
      icon={Router}
      actions={(
        <button type="button" onClick={() => void load()} disabled={loading} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
          <RefreshCw size={16} aria-hidden="true" className={loading ? 'animate-spin' : undefined} /> {t('network.diag.recheck_btn')}
        </button>
      )}
    >
      {loading && !diagnostics && <LoadingSpinner size="sm" message={t('network.diag.checking')} className="py-4" />}
      {verdict && diagnostics && (
        <div className="space-y-2.5">
          <p className="flex items-start gap-2.5 text-base font-extrabold text-gray-800 dark:text-white">
            {good
              ? <CheckCircle2 size={21} aria-hidden="true" className="mt-0.5 shrink-0 text-emerald-600 dark:text-dream-neon-green" />
              : <AlertTriangle size={21} aria-hidden="true" className="mt-0.5 shrink-0 text-amber-600 dark:text-amber-300" />}
            {t(`network.diag.verdict_${verdict}`)}
          </p>
          {good && <p className="text-sm text-gray-600 dark:text-gray-300">{t('network.diag.verdict_automatic_desc')}</p>}
          {diagnostics.guidance_keys.map((key) => (
            <p key={key} className={cn('text-sm text-gray-700 dark:text-gray-200')}>{t(key)}</p>
          ))}
        </div>
      )}
      {facts && settings && (
        <AdvancedSection contents={[t('network.diag.facts'), t('network.upnp.panel_toggle'), t('network.public_ip.toggle'), t('network.upnp.lease_seconds')]}>
          <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
            {facts.map(([label, value]) => (
              <div key={label} className="flex justify-between gap-3 border-b border-pastel-blue/30 pb-2 text-sm dark:border-dream-border">
                <dt className="font-bold text-gray-700 dark:text-gray-200">{label}</dt>
                <dd className="break-all text-right font-semibold text-gray-800 dark:text-white">{value ? <PrivateAddress text={value} /> : t('common.unknown')}</dd>
              </div>
            ))}
          </dl>
          <form onSubmit={(event) => void save(event)} className="space-y-4">
            <Switch
              checked={settings.panel_upnp_enabled}
              onChange={(checked) => setSettings({ ...settings, panel_upnp_enabled: checked })}
              label={t('network.upnp.panel_toggle')}
              description={t('network.upnp.panel_toggle_tip')}
            />
            <Switch
              checked={settings.public_ip_lookup_enabled}
              onChange={(checked) => setSettings({ ...settings, public_ip_lookup_enabled: checked })}
              label={t('network.public_ip.toggle')}
              description={t('network.public_ip.toggle_tip')}
            />
            <Field label={t('network.upnp.lease_seconds')} hint={t('network.upnp.lease_seconds_tip')} className="max-w-md">
              <NumberInput value={settings.lease_seconds} min={300} max={86400} fallback={3600} onCommit={(value) => setSettings((current) => current && { ...current, lease_seconds: value })} />
            </Field>
            <button type="submit" disabled={saving} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-5 text-sm disabled:opacity-50">
              <Save size={16} aria-hidden="true" /> {t('common.save')}
            </button>
          </form>
        </AdvancedSection>
      )}
    </SectionCard>
  )
}
