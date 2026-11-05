'use client'

/**
 * EN: Form for registering system change events (versions, mods, configuration edits) as chart markers.
 * JA: グラフマーカーとして記録するシステム変更イベント（バージョン、MOD、設定変更）の登録フォーム。
 */

import { useState } from 'react'
import { metricsApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'

const TYPES = [
  'config.mc_version', 'config.mod', 'config.settings',
  'config.jvm_args', 'maintenance', 'note',
] as const

export default function ChangeEventForm({
  serverId,
  onCreated,
}: {
  serverId: string
  onCreated?: () => void
}) {
  const { t } = useI18n()
  const [eventType, setEventType] = useState<(typeof TYPES)[number]>('config.settings')
  const [label, setLabel] = useState('')
  const [state, setState] = useState<'idle' | 'saving' | 'done' | 'error' | 'forbidden'>('idle')

  async function submit() {
    setState('saving')
    try {
      await metricsApi.createEvent(serverId, { event_type: eventType, label })
      setState('done')
      setLabel('')
      onCreated?.()
    } catch (e: any) {
      setState(e?.response?.status === 403 ? 'forbidden' : 'error')
    }
  }

  return (
    <div className="card-puffy p-4 space-y-3">
      <h3 className="font-bold text-sm text-gray-700 dark:text-white">{t('analytics.events_add_title')}</h3>
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <select value={eventType} onChange={e => setEventType(e.target.value as any)}
          aria-label={t('analytics.event_type')}
          className="px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:bg-dream-surface dark:text-white font-bold">
          {TYPES.map(k => <option key={k} value={k}>{t(`analytics.ev_${k.replace(/\./g, '_')}`)}</option>)}
        </select>
        <input value={label} onChange={e => setLabel(e.target.value)}
          placeholder={t('analytics.event_label')} maxLength={256}
          className="px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:bg-dream-surface dark:text-white font-bold min-w-40" />
        <button onClick={submit} disabled={state === 'saving'}
          className="px-4 py-1.5 rounded-xl bg-pastel-blue text-gray-700 font-bold shadow-btn disabled:opacity-50">
          {t('analytics.event_submit')}
        </button>
      </div>
      {state === 'done' && <p role="status" className="text-xs text-green-600 font-semibold">{t('analytics.event_added')}</p>}
      {state === 'error' && <p role="status" className="text-xs text-red-500 font-semibold">{t('analytics.event_add_failed')}</p>}
      {state === 'forbidden' && <p role="status" className="text-xs text-red-500 font-semibold">{t('analytics.error_permission')}</p>}
    </div>
  )
}
