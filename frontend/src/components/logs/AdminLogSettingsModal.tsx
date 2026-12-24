'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: How much SectorTail records about itself, and how long it keeps it.
 * JA: SectorTail 自身の動作をどこまで記録し、どれだけの間残すかの設定。
 */
import { useId, useState, type FormEvent } from 'react'
import toast from 'react-hot-toast'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS, NumberInput } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import { adminLogsApi, type AdminLogSettings } from '@/lib/api'

const LEVELS = ['DEBUG', 'INFO', 'WARN', 'ERROR', 'FATAL']
const MB = 1024 * 1024
const MIN_BYTES = 1024
const MAX_BYTES = 1024 * MB

interface AdminLogSettingsModalProps {
  initialSettings: AdminLogSettings
  onClose: () => void
  onSaved: (updated: AdminLogSettings) => void
}

export default function AdminLogSettingsModal({ initialSettings, onClose, onSaved }: AdminLogSettingsModalProps) {
  const { t } = useI18n()
  const formId = useId()
  const [level, setLevel] = useState(initialSettings.log_level || 'INFO')
  const [days, setDays] = useState(initialSettings.log_retention_days)
  const [megabytes, setMegabytes] = useState(Math.round((Math.max(0, initialSettings.log_max_bytes) / MB) * 100) / 100)
  const [saving, setSaving] = useState(false)
  // EN: The stored size is kept when the field was not touched, since it may not be a round number of megabytes.
  // JA: MB で割り切れない値が保存されていることがあるため、欄を変えていない場合は元の値を使う。
  const untouched = megabytes === Math.round((Math.max(0, initialSettings.log_max_bytes) / MB) * 100) / 100
  const bytes = untouched ? initialSettings.log_max_bytes : megabytes === 0 ? 0 : Math.min(MAX_BYTES, Math.max(MIN_BYTES, Math.round(megabytes * MB)))

  const save = async (event: FormEvent) => {
    event.preventDefault()
    setSaving(true)
    try {
      const { data } = await adminLogsApi.updateSettings({ log_level: level, log_retention_days: Math.round(days), log_max_bytes: bytes })
      toast.success(t('admin_logs.settings_saved'))
      onSaved(data)
      onClose()
    } catch {
      toast.error(t('admin_logs.settings_save_failed'))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Dialog
      open
      onClose={onClose}
      size="sm"
      closeOnBackdrop={false}
      title={t('admin_logs.settings_title')}
      footer={(
        <>
          <button type="button" onClick={onClose} disabled={saving} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.cancel')}</button>
          <button type="submit" form={formId} disabled={saving} className="btn-puffy min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.save')}</button>
        </>
      )}
    >
      <form id={formId} onSubmit={(event) => void save(event)} className="space-y-5">
        <Field label={t('admin_logs.log_level')} hint={t(level === 'DEBUG' ? 'admin_logs.tip_log_level_debug' : 'admin_logs.log_level_hint')}>
          <select value={level} onChange={(event) => setLevel(event.target.value)} className={INPUT_CLASS}>
            {LEVELS.map((item) => <option key={item} value={item}>{t(`admin_logs.level_${item.toLowerCase()}`)}</option>)}
          </select>
        </Field>
        <Field label={t('admin_logs.retention_days')} hint={t('admin_logs.retention_hint')}>
          <NumberInput value={days} min={0} max={3650} fallback={30} onCommit={setDays} />
        </Field>
        <Field label={t('admin_logs.max_size_mb')} hint={t('admin_logs.max_size_hint')}>
          <NumberInput value={megabytes} min={0} max={1024} fallback={10} onCommit={setMegabytes} />
        </Field>
      </form>
    </Dialog>
  )
}
