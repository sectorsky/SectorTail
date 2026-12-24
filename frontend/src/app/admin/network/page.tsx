'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Lets people join from outside the home: whether port forwarding works here, and the tunnels to use otherwise.
 * JA: 家の外から参加できるようにする画面。ポート開放を使えるかどうかと、代わりに使えるトンネルを扱う。
 */
import { useEffect, useRef, useState } from 'react'
import { Plus, Waypoints } from 'lucide-react'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import GatewayDiagnosticsCard from '@/components/network/GatewayDiagnosticsCard'
import TunnelBinaryManagerCard from '@/components/network/TunnelBinaryManagerCard'
import TunnelEndpointCard from '@/components/network/TunnelEndpointCard'
import TunnelFormModal from '@/components/network/TunnelFormModal'
import PageIntro from '@/components/ui/PageIntro'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { useTunnels } from '@/hooks/useTunnels'
import type { TunnelEndpoint, TunnelEndpointPayload } from '@/lib/api/network'

export default function AdminNetworkPage() {
  const { t } = useI18n()
  const state = useTunnels()
  const { tunnels, servers, loading, busyId } = state
  const [editor, setEditor] = useState<{ tunnel: TunnelEndpoint | null; serverId?: string } | null>(null)
  const [pendingDelete, setPendingDelete] = useState<TunnelEndpoint | null>(null)

  // EN: "Set up a tunnel" on a server's page leads here with that server already chosen.
  // JA: サーバーの画面の「トンネルを設定する」から来た場合は、そのサーバーを選んだ状態で追加画面を開く。
  const requestHandled = useRef(false)
  useEffect(() => {
    if (loading || requestHandled.current) return
    requestHandled.current = true
    const serverId = new URLSearchParams(window.location.search).get('server')
    if (!serverId || !servers.some((server) => server.id === serverId)) return
    window.history.replaceState(window.history.state, '', window.location.pathname)
    setEditor({ tunnel: null, serverId })
  }, [loading, servers])

  const save = async (payload: TunnelEndpointPayload) => {
    if (await state.save(payload, editor?.tunnel?.id)) setEditor(null)
  }
  const confirmDelete = async () => {
    if (pendingDelete && (await state.remove(pendingDelete))) setPendingDelete(null)
  }
  const nameOf = (id: string | null) => {
    const server = servers.find((item) => item.id === id)
    return server?.display_name || server?.name
  }

  return (
    <AppLayout title={t('nav.network')} adminOnly maxWidth="form">
      <div className="space-y-5">
        <PageIntro description={t('network.page_description')} />
        <GatewayDiagnosticsCard />
        <SectionCard
          title={t('network.tunnels.list_title')}
          icon={Waypoints}
          description={t('network.tunnels.list_desc')}
          actions={(
            <button type="button" onClick={() => setEditor({ tunnel: null })} disabled={loading} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-5 text-sm disabled:opacity-50">
              <Plus size={18} aria-hidden="true" /> {t('network.tunnels.add_btn')}
            </button>
          )}
        >
          {loading ? <LoadingSpinner size="sm" className="py-6" /> : tunnels.length === 0 ? (
            <p className="text-sm font-semibold text-gray-700 dark:text-gray-200">{t('network.tunnels.empty')}</p>
          ) : (
            <ul className="space-y-2.5">
              {tunnels.map((tunnel) => (
                <TunnelEndpointCard
                  key={tunnel.id}
                  endpoint={tunnel}
                  serverName={nameOf(tunnel.server_id)}
                  busy={busyId === tunnel.id}
                  onToggleRun={() => void state.toggle(tunnel)}
                  onEdit={() => setEditor({ tunnel })}
                  onDelete={() => setPendingDelete(tunnel)}
                />
              ))}
            </ul>
          )}
        </SectionCard>
        <TunnelBinaryManagerCard programs={state.programs} installing={state.installing} onInstall={(provider) => void state.install(provider)} onRefresh={() => void state.refreshPrograms()} />
      </div>

      {editor && (
        <TunnelFormModal
          key={editor.tunnel?.id ?? 'new'}
          initial={editor.tunnel}
          servers={servers}
          preferredServerId={editor.serverId}
          programs={state.programs}
          installing={state.installing}
          saving={state.saving}
          onInstall={(provider) => void state.install(provider)}
          onSave={(payload) => void save(payload)}
          onClose={() => setEditor(null)}
        />
      )}
      <ConfirmActionModal
        open={Boolean(pendingDelete)}
        title={t('network.tunnels.delete_title')}
        description={t('network.tunnels.delete_desc', { name: pendingDelete?.name || '' })}
        confirmLabel={t('common.delete')}
        tone="danger"
        loading={Boolean(pendingDelete && busyId === pendingDelete.id)}
        onConfirm={() => void confirmDelete()}
        onCancel={() => setPendingDelete(null)}
      />
    </AppLayout>
  )
}
