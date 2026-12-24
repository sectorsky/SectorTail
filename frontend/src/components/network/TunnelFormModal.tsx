'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Adds or edits a tunnel. Choosing what to open fills in the name, port, and protocol, so most people only pick a
 *     service and paste its key.
 * JA: トンネルを追加・編集する。公開するものを選ぶと名前・ポート・プロトコルが入るため、多くの場合は
 *     サービスを選んでキーを貼り付けるだけで済む。
 */
import { useId, useState, type FormEvent } from 'react'
import { Download, RefreshCw } from 'lucide-react'
import AdvancedSection from '@/components/ui/AdvancedSection'
import ChoiceCard from '@/components/ui/ChoiceCard'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS, NumberInput } from '@/components/ui/Field'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import type { TunnelBinaryStatus, TunnelEndpoint, TunnelEndpointPayload, TunnelProvider } from '@/lib/api/network'
import { usesBedrockProtocol } from '@/lib/serverTypes'
import type { MinecraftServer } from '@/types'

const PROVIDERS: { key: TunnelProvider; name: string }[] = [
  { key: 'playit', name: 'playit.gg' },
  { key: 'cloudflared', name: 'Cloudflare Tunnel' },
  { key: 'frpc', name: 'FRP (frpc)' },
]
const PANEL_TARGET = 'panel'
const PANEL_PORT = 11443

type Protocol = TunnelEndpointPayload['protocol']

interface TunnelFormModalProps {
  initial: TunnelEndpoint | null
  servers: MinecraftServer[]
  /** EN: Server chosen on the screen that led here. JA: この画面へ来る前に開いていたサーバー。 */
  preferredServerId?: string
  programs: TunnelBinaryStatus[]
  installing: TunnelProvider | null
  saving: boolean
  onInstall: (provider: TunnelProvider) => void
  onSave: (payload: TunnelEndpointPayload) => void
  onClose: () => void
}

export default function TunnelFormModal({ initial, servers, preferredServerId, programs, installing, saving, onInstall, onSave, onClose }: TunnelFormModalProps) {
  const { t } = useI18n()
  const formId = useId()
  const summary = initial?.config_summary ?? {}
  const firstServer = servers.find((server) => server.id === preferredServerId) ?? servers[0]
  const serverProtocol = (server?: MinecraftServer): Protocol => (usesBedrockProtocol(server?.server_type) ? 'udp' : 'tcp')

  const [provider, setProvider] = useState<TunnelProvider>(initial?.provider ?? 'playit')
  const [target, setTarget] = useState(initial ? (initial.target_type === 'panel' ? PANEL_TARGET : initial.server_id ?? '') : firstServer?.id ?? PANEL_TARGET)
  const [name, setName] = useState<string | null>(initial?.name ?? null)
  const [protocol, setProtocol] = useState<Protocol>(initial?.protocol ?? (firstServer ? serverProtocol(firstServer) : 'https'))
  const [localPort, setLocalPort] = useState(initial?.local_port ?? firstServer?.port ?? PANEL_PORT)
  const [autoStart, setAutoStart] = useState(initial?.auto_start ?? false)
  const [secret, setSecret] = useState('')
  const [hostname, setHostname] = useState(String(summary.hostname ?? ''))
  const [relayHost, setRelayHost] = useState(String(summary.server_addr ?? ''))
  const [relayPort, setRelayPort] = useState(Number(summary.server_port ?? 7000))
  const [remotePort, setRemotePort] = useState(Number(summary.remote_port ?? initial?.local_port ?? firstServer?.port ?? 25565))

  const targetServer = servers.find((server) => server.id === target)
  const targetName = target === PANEL_TARGET ? t('network.tunnels.target_panel') : targetServer?.display_name || targetServer?.name || ''
  const providerName = PROVIDERS.find((item) => item.key === provider)?.name ?? provider
  const shownName = name ?? `${targetName} (${providerName})`
  const program = programs.find((item) => item.provider === provider)

  const chooseTarget = (next: string) => {
    setTarget(next)
    const server = servers.find((item) => item.id === next)
    const port = server?.port ?? PANEL_PORT
    setProtocol(server ? serverProtocol(server) : 'https')
    setLocalPort(port)
    setRemotePort(port)
  }

  const submit = (event: FormEvent) => {
    event.preventDefault()
    const key = secret.trim()
    const config: Record<string, unknown> = provider === 'playit'
      ? { ...(key && { secret: key }) }
      : provider === 'cloudflared'
        ? { ...(key && { token: key }), ...(hostname.trim() && { hostname: hostname.trim() }) }
        : { server_addr: relayHost.trim(), server_port: relayPort || 7000, remote_port: remotePort || localPort, ...(key && { auth_token: key }) }
    onSave({
      name: shownName.trim(),
      provider,
      target_type: target === PANEL_TARGET ? 'panel' : 'server',
      server_id: target === PANEL_TARGET ? null : target || null,
      protocol,
      local_port: localPort || 25565,
      enabled: true,
      auto_start: autoStart,
      config,
    })
  }

  return (
    <Dialog
      open
      onClose={onClose}
      closeOnBackdrop={false}
      title={t(initial ? 'network.tunnels.edit_title' : 'network.tunnels.create_title')}
      footer={(
        <>
          <button type="button" onClick={onClose} disabled={saving} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.cancel')}</button>
          <button type="submit" form={formId} disabled={saving} className="btn-puffy min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.save')}</button>
        </>
      )}
    >
      <form id={formId} onSubmit={submit} className="space-y-5">
        <Field label={t('network.tunnels.field_target')}>
          <select value={target} onChange={(event) => chooseTarget(event.target.value)} className={INPUT_CLASS}>
            {servers.map((server) => <option key={server.id} value={server.id}>{server.display_name || server.name}</option>)}
            <option value={PANEL_TARGET}>{t('network.tunnels.target_panel')}</option>
          </select>
        </Field>

        <div role="radiogroup" aria-label={t('network.tunnels.field_provider')} className="space-y-2.5">
          <p className="text-sm font-bold text-gray-700 dark:text-gray-100">{t('network.tunnels.field_provider')}</p>
          {PROVIDERS.filter((item) => !initial || item.key === provider).map((item) => (
            <ChoiceCard
              key={item.key}
              selected={provider === item.key}
              onSelect={() => setProvider(item.key)}
              title={item.name}
              description={t(`network.tunnels.about_${item.key}`)}
              badge={item.key === (target === PANEL_TARGET ? 'cloudflared' : 'playit') ? t('network.tunnels.recommended') : undefined}
            />
          ))}
        </div>

        {program && !program.installed && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-amber-50 px-4 py-3 dark:bg-amber-900/20">
            <p className="min-w-0 flex-1 basis-52 text-sm font-bold text-amber-900 dark:text-amber-100">
              {program.platform_note ? t(program.platform_note) : t('network.tunnels.program_missing', { provider: program.provider })}
            </p>
            {program.installable && (
              <button type="button" disabled={installing !== null} onClick={() => onInstall(provider)} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
                {installing === provider ? <RefreshCw size={16} aria-hidden="true" className="animate-spin" /> : <Download size={16} aria-hidden="true" />}
                {t('network.tunnels.install_binary')}
              </button>
            )}
          </div>
        )}

        {provider === 'frpc' && (
          <div className="grid gap-4 sm:grid-cols-[2fr_1fr_1fr]">
            <Field label={t('network.tunnels.field_frp_addr')}>
              <input required value={relayHost} onChange={(event) => setRelayHost(event.target.value)} className={INPUT_CLASS} />
            </Field>
            <Field label={t('network.tunnels.field_frp_port')}>
              <NumberInput value={relayPort} min={1} max={65535} fallback={7000} onCommit={setRelayPort} />
            </Field>
            <Field label={t('network.tunnels.field_remote_port')}>
              <NumberInput value={remotePort} min={1} max={65535} fallback={localPort} onCommit={setRemotePort} />
            </Field>
          </div>
        )}
        <Field label={t(`network.tunnels.secret_label_${provider}`)} hint={t(`network.tunnels.guide_${provider}`)}>
          <input
            type="password"
            autoComplete="off"
            value={secret}
            onChange={(event) => setSecret(event.target.value)}
            placeholder={initial?.has_secret ? t('network.tunnels.secret_keep_placeholder') : undefined}
            className={INPUT_CLASS}
          />
        </Field>
        {provider === 'cloudflared' && (
          <Field label={t('network.tunnels.field_cf_hostname')}>
            <input value={hostname} onChange={(event) => setHostname(event.target.value)} placeholder="panel.example.com" className={INPUT_CLASS} />
          </Field>
        )}
        <Switch checked={autoStart} onChange={setAutoStart} label={t('network.tunnels.field_auto_start')} description={t('network.tunnels.auto_start_desc')} />

        <AdvancedSection contents={[t('network.tunnels.field_name'), t('network.tunnels.field_protocol'), t('network.tunnels.field_local_port')]}>
          <Field label={t('network.tunnels.field_name')}>
            <input required value={shownName} onChange={(event) => setName(event.target.value)} className={INPUT_CLASS} />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t('network.tunnels.field_protocol')}>
              <select value={protocol} onChange={(event) => setProtocol(event.target.value as Protocol)} className={INPUT_CLASS}>
                <option value="tcp">TCP</option>
                <option value="udp">UDP</option>
                <option value="both">TCP + UDP</option>
                <option value="https">HTTPS</option>
              </select>
            </Field>
            <Field label={t('network.tunnels.field_local_port')}>
              <NumberInput value={localPort} min={1} max={65535} fallback={25565} onCommit={setLocalPort} />
            </Field>
          </div>
        </AdvancedSection>
      </form>
    </Dialog>
  )
}
