'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: The reader's passkeys, which replace the password with a fingerprint, face, or security key.
 * JA: 自分のパスキー。パスワードの代わりに、指紋・顔・セキュリティキーでログインできるようにする。
 */
import { useCallback, useEffect, useId, useState, type FormEvent } from 'react'
import { Fingerprint, Pencil, Plus, Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import ActionMenu from '@/components/ui/ActionMenu'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { passkeysApi, type PasskeyItem } from '@/lib/api/passkeys'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage } from '@/lib/utils'
import { createPasskeyCredential, isWebAuthnSupported } from '@/lib/webauthnClient'

const ALGORITHMS: Record<number, string> = { [-7]: 'ES256', [-8]: 'EdDSA', [-257]: 'RS256' }

export default function PasskeyManagerCard() {
  const { t } = useI18n()
  const { user, refreshUser } = useAuth()
  const { formatDateTZ } = useAppSettings()
  const formId = useId()
  const [items, setItems] = useState<PasskeyItem[] | null>(null)
  const [supported, setSupported] = useState(true)
  const [editor, setEditor] = useState<{ item: PasskeyItem | null; name: string } | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<PasskeyItem | null>(null)
  const [busy, setBusy] = useState(false)
  const mustChangePassword = Boolean(user?.must_change_password)

  const load = useCallback(async () => {
    try {
      const { data } = await passkeysApi.listMine()
      setItems(Array.isArray(data) ? data : [])
    } catch (err) {
      setItems((current) => current ?? [])
      toast.error(extractErrorMessage(err, t('security.passkeys.load_error'), t))
    }
  }, [t])
  useEffect(() => {
    setSupported(isWebAuthnSupported())
    void load()
  }, [load])

  const run = async (action: () => Promise<unknown>, success: string, failure: string) => {
    setBusy(true)
    try {
      await action()
      toast.success(t(success))
      setEditor(null)
      setDeleteTarget(null)
      await load()
      void refreshUser()
    } catch (err) {
      const { name, message } = (err ?? {}) as { name?: string; message?: string }
      if (name === 'NotAllowedError' || message === 'WEBAUTHN_CANCELLED') toast(t('auth.passkey.cancelled'))
      else if (!isReauthCancelled(err)) toast.error(extractErrorMessage(err, t(failure), t))
    } finally {
      setBusy(false)
    }
  }
  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (!editor) return
    const { item } = editor
    const name = editor.name.trim()
    if (item) {
      void run(() => passkeysApi.rename(item.id, name), 'security.passkeys.rename_success', 'security.passkeys.rename_error')
      return
    }
    void run(async () => {
      const { data } = await passkeysApi.registerOptions()
      await passkeysApi.registerVerify(data.challenge_id, name, await createPasskeyCredential(data.options))
    }, 'security.passkeys.register_success', 'security.passkeys.register_error')
  }

  return (
    <SectionCard
      title={t('security.passkeys.title')}
      icon={Fingerprint}
      description={t('security.passkeys.desc')}
      actions={(
        <button type="button" onClick={() => setEditor({ item: null, name: '' })} disabled={!supported || mustChangePassword} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
          <Plus size={17} aria-hidden="true" /> {t('security.passkeys.register_btn')}
        </button>
      )}
    >
      {(mustChangePassword || !supported) && (
        <p className="rounded-2xl bg-amber-50 px-4 py-3 text-sm font-bold text-amber-900 dark:bg-amber-900/20 dark:text-amber-100">{t(mustChangePassword ? 'security.passkeys.password_change_required' : 'security.passkeys.unsupported_context')}</p>
      )}
      {!items ? <LoadingSpinner size="sm" className="py-4" /> : items.length === 0 ? (
        <p className="text-sm font-semibold text-gray-700 dark:text-gray-200">{t('security.passkeys.empty')}</p>
      ) : (
        <ul className="space-y-2.5">
          {items.map((item) => (
            <li key={item.id} className="flex items-center justify-between gap-3 rounded-2xl bg-pastel-blue/15 py-3 pl-4 pr-2 dark:bg-dream-bg/60">
              <div className="min-w-0">
                <p className="break-words text-sm font-bold text-gray-800 dark:text-white">{item.label}</p>
                <p className="text-sm text-gray-600 dark:text-gray-300">
                  {t('security.passkeys.meta_dates', { created: formatDateTZ(item.created_at), lastUsed: item.last_used_at ? formatDateTZ(item.last_used_at) : t('security.passkeys.never_used') })}
                  {' / '}{ALGORITHMS[item.cose_alg] ?? `COSE ${item.cose_alg}`}
                </p>
              </div>
              <ActionMenu
                label={t('users.more_actions', { name: item.label })}
                items={[
                  { key: 'rename', label: t('security.passkeys.rename_btn'), icon: Pencil, onSelect: () => setEditor({ item, name: item.label }), disabled: busy },
                  { key: 'delete', label: t('common.delete'), icon: Trash2, danger: true, onSelect: () => setDeleteTarget(item), disabled: busy },
                ]}
              />
            </li>
          ))}
        </ul>
      )}

      <Dialog
        open={editor !== null}
        onClose={() => setEditor(null)}
        size="sm"
        title={t(editor?.item ? 'security.passkeys.rename_btn' : 'security.passkeys.register_btn')}
        description={editor && !editor.item ? t('security.passkeys.register_desc') : undefined}
        footer={(
          <>
            <button type="button" onClick={() => setEditor(null)} disabled={busy} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.cancel')}</button>
            <button type="submit" form={formId} disabled={busy || Boolean(editor?.item && !editor.name.trim())} className="btn-puffy min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t(editor?.item ? 'common.save' : 'security.passkeys.continue_btn')}</button>
          </>
        )}
      >
        <form id={formId} onSubmit={submit}>
          <Field label={t('security.passkeys.label')} hint={t('security.passkeys.label_hint')}>
            <input autoFocus maxLength={128} value={editor?.name ?? ''} onChange={(event) => setEditor((current) => current && { ...current, name: event.target.value })} className={INPUT_CLASS} />
          </Field>
        </form>
      </Dialog>
      <ConfirmActionModal
        open={Boolean(deleteTarget)}
        title={t('security.passkeys.delete_confirm_title')}
        description={t('security.passkeys.delete_confirm_desc', { name: deleteTarget?.label || '' })}
        confirmLabel={t('common.delete')}
        tone="danger"
        loading={busy}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => { if (deleteTarget) void run(() => passkeysApi.remove(deleteTarget.id), 'security.passkeys.delete_success', 'security.passkeys.delete_error') }}
      />
    </SectionCard>
  )
}
