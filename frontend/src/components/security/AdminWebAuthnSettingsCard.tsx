'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Addresses at which passkeys work. The values are worked out from the address in use, so most setups leave this alone.
 * JA: パスキーを使えるアドレスの設定。開いているアドレスから自動で決まるため、多くの環境では変更しなくてよい。
 */
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { AlertTriangle, Save } from 'lucide-react'
import toast from 'react-hot-toast'
import LoadingSpinner from '@/components/LoadingSpinner'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { passkeysApi } from '@/lib/api/passkeys'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage } from '@/lib/utils'

type StoredSettings = Awaited<ReturnType<typeof passkeysApi.getAdminSettings>>['data']

export default function AdminWebAuthnSettingsCard() {
  const { t } = useI18n()
  const [stored, setStored] = useState<StoredSettings | null>(null)
  const [form, setForm] = useState({ rp_id: '', rp_name: '', origins: '', require_uv: true })
  const [failed, setFailed] = useState(false)
  const [saving, setSaving] = useState(false)

  const show = (data: StoredSettings) => {
    setStored(data)
    setForm({ rp_id: data.rp_id || '', rp_name: data.rp_name || '', origins: data.origins || '', require_uv: Boolean(data.require_uv) })
  }
  const load = useCallback(async () => {
    try {
      show((await passkeysApi.getAdminSettings()).data)
    } catch (err) {
      setFailed(true)
      toast.error(extractErrorMessage(err, t('admin.webauthn.load_error'), t))
    }
  }, [t])
  useEffect(() => { void load() }, [load])

  const save = async (event: FormEvent) => {
    event.preventDefault()
    setSaving(true)
    try {
      show((await passkeysApi.updateAdminSettings(form)).data)
      toast.success(t('admin.webauthn.save_success'))
    } catch (err) {
      if (!isReauthCancelled(err)) toast.error(extractErrorMessage(err, t('admin.webauthn.save_error'), t))
    } finally {
      setSaving(false)
    }
  }

  if (!stored) return failed ? <p className="text-sm text-gray-600 dark:text-gray-300">{t('admin.webauthn.load_error')}</p> : <LoadingSpinner size="sm" className="py-4" />
  const origins = stored.effective_origins?.join(', ') || ''

  return (
    <form onSubmit={(event) => void save(event)} className="space-y-5">
      <p className="text-sm text-gray-600 dark:text-gray-300">{t('admin.webauthn.desc')}</p>
      <Switch checked={form.require_uv} onChange={(checked) => setForm({ ...form, require_uv: checked })} label={t('admin.webauthn.require_uv_label')} description={t('admin.webauthn.require_uv_tip')} />
      <Field label={t('admin.webauthn.rp_name_label')} hint={t('admin.webauthn.rp_name_tip')}>
        <input value={form.rp_name} onChange={(event) => setForm({ ...form, rp_name: event.target.value })} placeholder="SectorTail" className={INPUT_CLASS} />
      </Field>
      <div className="space-y-2">
        <Field label={t('admin.webauthn.rp_id_label')} hint={t('admin.webauthn.rp_id_tip')}>
          <input value={form.rp_id} onChange={(event) => setForm({ ...form, rp_id: event.target.value })} placeholder={stored.effective_rp_id || 'panel.example.com'} className={INPUT_CLASS} />
        </Field>
        {form.rp_id !== (stored.rp_id || '') && (
          <p role="alert" className="flex items-start gap-2 text-sm font-bold text-amber-800 dark:text-amber-200">
            <AlertTriangle size={17} aria-hidden="true" className="mt-0.5 shrink-0" /> {t('admin.webauthn.rp_id_warning')}
          </p>
        )}
      </div>
      <Field label={t('admin.webauthn.origins_label')} hint={t('admin.webauthn.origins_tip')}>
        <input value={form.origins} onChange={(event) => setForm({ ...form, origins: event.target.value })} placeholder={origins || 'https://panel.example.com'} className={INPUT_CLASS} />
      </Field>
      <p className="break-words text-sm text-gray-600 dark:text-gray-300">{t('admin.webauthn.effective_hint', { rpId: stored.effective_rp_id || '-', origins: origins || '-' })}</p>
      <button type="submit" disabled={saving} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-5 text-sm disabled:opacity-50">
        <Save size={16} aria-hidden="true" /> {t(saving ? 'common.saving' : 'common.save')}
      </button>
    </form>
  )
}
