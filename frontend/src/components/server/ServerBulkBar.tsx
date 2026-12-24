'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Bar shown while several servers are being selected, to start, stop, or restart them together.
 * JA: 複数のサーバーを選んで、まとめて起動・停止・再起動するあいだ表示する操作バー。
 */
import { useState } from 'react'
import { CheckSquare, Play, RotateCcw, Square, X } from 'lucide-react'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import { useI18n } from '@/contexts/I18nContext'
import type { MinecraftServer } from '@/types'

export type BulkAction = 'start' | 'stop' | 'restart'

const ACTIONS = [
  { key: 'start', icon: Play, tone: 'btn-puffy btn-puffy-green' },
  { key: 'stop', icon: Square, tone: 'btn-puffy btn-puffy-pink' },
  { key: 'restart', icon: RotateCcw, tone: 'btn-plain' },
] as const
const BUTTON = 'inline-flex min-h-11 items-center gap-2 px-4 py-2 text-sm disabled:opacity-50'

interface ServerBulkBarProps {
  visibleServers: MinecraftServer[]
  selectedIds: Set<string>
  allowed: Record<BulkAction, boolean>
  busy: boolean
  onSelectAllVisible: () => void
  onClearSelection: () => void
  onRun: (action: BulkAction) => Promise<void>
  onClose: () => void
}

export default function ServerBulkBar({ visibleServers, selectedIds, allowed, busy, onSelectAllVisible, onClearSelection, onRun, onClose }: ServerBulkBarProps) {
  const { t } = useI18n()
  const [pending, setPending] = useState<BulkAction | null>(null)
  const count = selectedIds.size
  const allSelected = visibleServers.length > 0 && visibleServers.every((server) => selectedIds.has(server.id))

  return (
    <section aria-label={t('servers.bulk_title')} className="card-puffy flex flex-wrap items-center gap-2.5 p-4">
      <p aria-live="polite" className="w-full text-base font-extrabold text-gray-800 dark:text-white sm:w-auto sm:flex-1">
        {count > 0 ? t('servers.selected_count', { count }) : t('servers.bulk_hint')}
      </p>
      <button type="button" onClick={allSelected ? onClearSelection : onSelectAllVisible} disabled={visibleServers.length === 0} className={`btn-plain ${BUTTON}`}>
        {allSelected ? <CheckSquare size={16} aria-hidden="true" /> : <Square size={16} aria-hidden="true" />}
        {allSelected ? t('servers.deselect_all') : t('servers.select_all')}
      </button>
      {ACTIONS.filter((action) => count > 0 && allowed[action.key]).map(({ key, icon: Icon, tone }) => (
        <button key={key} type="button" disabled={busy} onClick={() => setPending(key)} className={`${tone} ${BUTTON}`}>
          <Icon size={16} aria-hidden="true" />
          {t(`servers.bulk_${key}`)}
        </button>
      ))}
      <button type="button" onClick={onClose} className={`btn-plain ${BUTTON}`}>
        <X size={16} aria-hidden="true" />
        {t('servers.bulk_close')}
      </button>

      <ConfirmActionModal
        open={Boolean(pending)}
        tone={pending === 'start' ? 'info' : 'warning'}
        title={pending ? t(`servers.bulk_${pending}`) : ''}
        description={pending ? t('servers.bulk_confirm', { action: t(`server.action.${pending}`), count }) : ''}
        confirmLabel={pending ? t(`server.action.${pending}`) : ''}
        loading={busy}
        onCancel={() => setPending(null)}
        onConfirm={async () => {
          if (!pending) return
          setPending(null)
          await onRun(pending)
        }}
      />
    </section>
  )
}
