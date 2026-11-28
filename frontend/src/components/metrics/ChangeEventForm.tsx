'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Form and management list for registering, backdating, and deleting server change event markers.
 * JA: 過去日時の遡及登録および登録済みマーカーの削除に対応したシステム変更イベント管理パネル。
 */

import { useCallback, useEffect, useState } from 'react'
import { Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import { metricsApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { extractErrorMessage } from '@/lib/utils'

const TYPES = [
  'config.mc_version', 'config.mod', 'config.settings',
  'config.jvm_args', 'maintenance', 'note',
] as const

interface RegisteredEvent {
  id: string
  event_type: string
  label: string
  occurred_at: string
  source?: string
}

export default function ChangeEventForm({
  serverId,
  onCreated,
}: {
  serverId: string
  onCreated?: () => void
}) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const [eventType, setEventType] = useState<(typeof TYPES)[number]>('config.settings')
  const [label, setLabel] = useState('')
  const [occurredAtLocal, setOccurredAtLocal] = useState('')
  const [detailNote, setDetailNote] = useState('')
  const [state, setState] = useState<'idle' | 'saving' | 'done' | 'error' | 'forbidden'>('idle')
  const [events, setEvents] = useState<RegisteredEvent[]>([])
  const [deleteTarget, setDeleteTarget] = useState<RegisteredEvent | null>(null)
  const [deleting, setDeleting] = useState(false)

  const loadEvents = useCallback(() => {
    metricsApi
      .getEvents(serverId, { hours: 24 * 366, limit: 30 })
      .then((r) => {
        const list = (r.data?.events || []).filter(
          (e: RegisteredEvent) => e?.id && !String(e.id).startsWith('audit-'),
        )
        setEvents(list)
      })
      .catch(() => setEvents([]))
  }, [serverId])

  useEffect(() => {
    loadEvents()
  }, [loadEvents])

  async function submit() {
    setState('saving')
    try {
      const payload: { event_type: string; label?: string; detail?: Record<string, any>; occurred_at?: string } = {
        event_type: eventType,
        label,
      }
      if (occurredAtLocal.trim()) {
        const dt = new Date(occurredAtLocal)
        if (!Number.isNaN(dt.getTime())) payload.occurred_at = dt.toISOString()
      }
      if (detailNote.trim()) {
        payload.detail = { note: detailNote.trim() }
      }
      await metricsApi.createEvent(serverId, payload)
      setState('done')
      setLabel('')
      setOccurredAtLocal('')
      setDetailNote('')
      loadEvents()
      onCreated?.()
    } catch (e: any) {
      setState(e?.response?.status === 403 ? 'forbidden' : 'error')
    }
  }

  async function confirmDelete() {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await metricsApi.deleteEvent(serverId, deleteTarget.id)
      toast.success(t('analytics.event_deleted'))
      setDeleteTarget(null)
      loadEvents()
      onCreated?.()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    } finally {
      setDeleting(false)
    }
  }

  return (
    <div className="card-puffy min-w-0 p-4 space-y-3">
      <h3 className="font-bold text-sm text-gray-700 dark:text-white">{t('analytics.events_add_title')}</h3>
      <div className="grid grid-cols-1 gap-2 text-xs sm:grid-cols-2">
        <select
          value={eventType}
          onChange={(e) => setEventType(e.target.value as (typeof TYPES)[number])}
          aria-label={t('analytics.event_type')}
          className="px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-bold"
        >
          {TYPES.map((k) => <option key={k} value={k}>{t(`analytics.ev_${k.replace(/\./g, '_')}`)}</option>)}
        </select>
        <input
          value={label}
          onChange={(e) => setLabel(e.target.value)}
          placeholder={t('analytics.event_label')}
          maxLength={256}
          className="px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-bold"
        />
        <input
          type="datetime-local"
          value={occurredAtLocal}
          onChange={(e) => setOccurredAtLocal(e.target.value)}
          aria-label={t('analytics.event_occurred_at')}
          title={t('analytics.event_occurred_at_hint')}
          className="px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-bold"
        />
        <input
          value={detailNote}
          onChange={(e) => setDetailNote(e.target.value)}
          placeholder={t('analytics.event_detail_placeholder')}
          maxLength={500}
          className="px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-bold"
        />
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={() => void submit()}
          disabled={state === 'saving'}
          className="px-4 py-1.5 rounded-xl bg-pastel-blue text-gray-700 font-bold text-xs shadow-btn disabled:opacity-50"
        >
          {t('analytics.event_submit')}
        </button>
        <span className="text-[11px] text-gray-400 dark:text-gray-400">{t('analytics.event_occurred_at_hint')}</span>
      </div>
      {state === 'done' && <p role="status" className="text-xs text-green-600 dark:text-dream-neon-green font-semibold">{t('analytics.event_added')}</p>}
      {state === 'error' && <p role="status" className="text-xs text-red-500 dark:text-dream-neon-pink font-semibold">{t('analytics.event_add_failed')}</p>}
      {state === 'forbidden' && <p role="status" className="text-xs text-red-500 dark:text-dream-neon-pink font-semibold">{t('analytics.error_permission')}</p>}

      {events.length > 0 && (
        <div className="pt-2 border-t border-pastel-blue/20 dark:border-dream-border/50 space-y-1.5 max-h-48 overflow-y-auto">
          {events.map((ev) => (
            <div key={ev.id} className="flex items-center justify-between gap-2 rounded-xl bg-pastel-blue/10 dark:bg-dream-surface/60 px-3 py-1.5 text-xs">
              <div className="min-w-0 flex-1">
                <span className="font-bold text-gray-700 dark:text-white mr-2">{ev.label || t(`analytics.ev_${ev.event_type.replace(/\./g, '_')}`)}</span>
                <span className="text-[11px] text-gray-400">{formatDateTZ(ev.occurred_at)}</span>
              </div>
              <button
                type="button"
                onClick={() => setDeleteTarget(ev)}
                title={t('common.delete')}
                aria-label={t('common.delete')}
                className="p-1 rounded-lg text-gray-400 hover:text-red-500 hover:bg-red-50 dark:hover:bg-red-900/20"
              >
                <Trash2 size={13} />
              </button>
            </div>
          ))}
        </div>
      )}

      <ConfirmActionModal
        open={Boolean(deleteTarget)}
        tone="danger"
        title={t('common.delete')}
        description={deleteTarget ? t('analytics.event_delete_confirm', { label: deleteTarget.label || deleteTarget.event_type }) : ''}
        confirmLabel={t('common.delete')}
        loading={deleting}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => { void confirmDelete() }}
      />
    </div>
  )
}
