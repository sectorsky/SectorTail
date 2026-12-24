'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Records a change, such as a mod update, so it shows on the charts and can be compared before and after.
 * JA: Mod の更新などの変更を記録する。グラフに表示され、変更の前後を比べられるようになる。
 */
import { useCallback, useEffect, useState } from 'react'
import { Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { metricsApi } from '@/lib/api'
import { wallTimeToUtcIso } from '@/lib/datetimeTz'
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
  const { formatDateTZ, timezone } = useAppSettings()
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
      const occurredAt = wallTimeToUtcIso(occurredAtLocal, timezone)
      if (occurredAt) payload.occurred_at = occurredAt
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

  const eventName = (event: RegisteredEvent) => [t(`analytics.ev_${event.event_type.replace(/\./g, '_')}`), event.label].filter(Boolean).join(': ')

  return (
    <SectionCard title={t('analytics.events_add_title')} description={t('analytics.events_add_desc')}>
      <form className="space-y-4" onSubmit={(event) => { event.preventDefault(); void submit() }}>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t('analytics.event_type')}>
            <select value={eventType} onChange={(event) => setEventType(event.target.value as (typeof TYPES)[number])} className={INPUT_CLASS}>
              {TYPES.map((key) => <option key={key} value={key}>{t(`analytics.ev_${key.replace(/\./g, '_')}`)}</option>)}
            </select>
          </Field>
          <Field label={t('analytics.event_label')}>
            <input value={label} onChange={(event) => setLabel(event.target.value)} maxLength={256} placeholder={t('analytics.event_label_ph')} className={INPUT_CLASS} />
          </Field>
          <Field label={t('analytics.event_occurred_at')} hint={t('analytics.event_occurred_at_hint')}>
            <input type="datetime-local" value={occurredAtLocal} onChange={(event) => setOccurredAtLocal(event.target.value)} className={INPUT_CLASS} />
          </Field>
          <Field label={t('analytics.event_note')}>
            <input value={detailNote} onChange={(event) => setDetailNote(event.target.value)} maxLength={500} placeholder={t('analytics.optional')} className={INPUT_CLASS} />
          </Field>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <button type="submit" disabled={state === 'saving'} className="btn-puffy min-h-11 px-6 text-sm disabled:opacity-50">{t('analytics.event_submit')}</button>
          {state !== 'idle' && state !== 'saving' && (
            <p role="status" className={state === 'done' ? 'text-sm font-bold text-green-700 dark:text-green-300' : 'text-sm font-bold text-red-600 dark:text-red-300'}>
              {t(state === 'done' ? 'analytics.event_added' : state === 'forbidden' ? 'analytics.error_permission' : 'analytics.event_add_failed')}
            </p>
          )}
        </div>
      </form>
      {events.length > 0 && (
        <ul className="custom-scrollbar max-h-60 divide-y divide-pastel-blue/25 overflow-y-auto rounded-2xl border border-pastel-blue/40 dark:divide-dream-border dark:border-dream-border">
          {events.map((event) => (
            <li key={event.id} className="flex items-center gap-3 py-1 pl-4 pr-1.5">
              <span className="min-w-0 flex-1 py-1">
                <span className="block break-words text-sm font-bold text-gray-800 dark:text-white">{eventName(event)}</span>
                <span className="block text-xs text-gray-600 dark:text-gray-300">{formatDateTZ(event.occurred_at)}</span>
              </span>
              <button type="button" onClick={() => setDeleteTarget(event)} aria-label={t('analytics.event_delete', { label: eventName(event) })} className="inline-flex min-h-10 min-w-10 shrink-0 items-center justify-center rounded-xl text-red-600 hover:bg-red-50 dark:text-red-300 dark:hover:bg-red-900/30">
                <Trash2 size={17} aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      )}
      <ConfirmActionModal
        open={Boolean(deleteTarget)}
        tone="danger"
        title={t('analytics.event_delete_title')}
        description={deleteTarget ? t('analytics.event_delete_confirm', { label: eventName(deleteTarget) }) : ''}
        confirmLabel={t('common.delete')}
        loading={deleting}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => { void confirmDelete() }}
      />
    </SectionCard>
  )
}
