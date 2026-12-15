'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Personal Passkeys / WebAuthn credential enrollment, rename, and deletion card for /security.
 * JA: 個人アカウントセキュリティ画面 (/security) 用のパスキー登録・名称変更・削除カード。
 */

import { useCallback, useEffect, useState } from 'react'
import { Check, Edit3, Fingerprint, KeyRound, Plus, ShieldAlert, Trash2, X } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { passkeysApi, type PasskeyItem } from '@/lib/api/passkeys'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage } from '@/lib/utils'
import { createPasskeyCredential, isWebAuthnSupported } from '@/lib/webauthnClient'

function algLabel(coseAlg: number): string {
  if (coseAlg === -7) return 'ES256'
  if (coseAlg === -8) return 'EdDSA'
  if (coseAlg === -257) return 'RS256'
  return `COSE ${coseAlg}`
}

/**
 * EN: Renders personal passkey registration form, active credential list, and step-up guarded deletion.
 * JA: 個人のパスキー新規登録フォーム、登録済みパスキー一覧、名称編集、および再認証付き削除を描画する。
 */
export default function PasskeyManagerCard() {
  const { t } = useI18n()
  const { user, refreshUser } = useAuth()
  const [items, setItems] = useState<PasskeyItem[]>([])
  const [loading, setLoading] = useState(true)
  const [supported, setSupported] = useState(false)
  const [label, setLabel] = useState('')
  const [busy, setBusy] = useState(false)
  const [editingId, setEditingId] = useState<string | null>(null)
  const [editingLabel, setEditingLabel] = useState('')
  const [pendingDelete, setPendingDelete] = useState<PasskeyItem | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await passkeysApi.listMine()
      setItems(Array.isArray(res.data) ? res.data : [])
    } catch (err: unknown) {
      toast.error(extractErrorMessage(err, t('security.passkeys.load_error'), t))
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => {
    setSupported(isWebAuthnSupported())
    void load()
  }, [load])

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault()
    if (busy || !supported || user?.must_change_password) return
    setBusy(true)
    try {
      const optsRes = await passkeysApi.registerOptions()
      const cred = await createPasskeyCredential(optsRes.data.options)
      await passkeysApi.registerVerify(optsRes.data.challenge_id, label.trim(), cred)
      toast.success(t('security.passkeys.register_success'))
      setLabel('')
      await load()
      void refreshUser()
    } catch (err: any) {
      if (err?.name === 'NotAllowedError' || err?.message === 'WEBAUTHN_CANCELLED') {
        toast(t('auth.passkey.cancelled'))
      } else {
        toast.error(extractErrorMessage(err, t('security.passkeys.register_error'), t))
      }
    } finally {
      setBusy(false)
    }
  }

  const handleRename = async (item: PasskeyItem) => {
    const trimmed = editingLabel.trim()
    if (!trimmed || busy) return
    setBusy(true)
    try {
      await passkeysApi.rename(item.id, trimmed)
      toast.success(t('security.passkeys.rename_success'))
      setEditingId(null)
      await load()
    } catch (err: unknown) {
      toast.error(extractErrorMessage(err, t('security.passkeys.rename_error'), t))
    } finally {
      setBusy(false)
    }
  }

  const handleDelete = async () => {
    if (!pendingDelete || busy) return
    setBusy(true)
    try {
      await passkeysApi.remove(pendingDelete.id)
      toast.success(t('security.passkeys.delete_success'))
      setPendingDelete(null)
      await load()
      void refreshUser()
    } catch (err: unknown) {
      if (isReauthCancelled(err)) return
      toast.error(extractErrorMessage(err, t('security.passkeys.delete_error'), t))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="card-puffy p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Fingerprint size={18} className="text-blue-500 dark:text-dream-neon-blue" />
          <div>
            <h3 className="font-black text-gray-800 dark:text-white">{t('security.passkeys.title')}</h3>
            <p className="text-xs text-gray-500 dark:text-gray-400">{t('security.passkeys.desc')}</p>
          </div>
        </div>
        <span className="rounded-full bg-pastel-blue/20 px-3 py-1 text-xs font-black text-blue-700 dark:bg-dream-bg/60 dark:text-dream-neon-blue">
          {t('security.passkeys.count_badge', { count: items.length })}
        </span>
      </div>

      {user?.must_change_password && (
        <div className="rounded-2xl border border-amber-300/60 bg-amber-50/80 dark:border-amber-700/50 dark:bg-amber-900/20 px-3.5 py-2.5 text-xs font-bold text-amber-700 dark:text-dream-neon-yellow flex items-center gap-2">
          <ShieldAlert size={16} className="shrink-0" />
          <span>{t('security.passkeys.password_change_required')}</span>
        </div>
      )}

      {!supported && (
        <div className="rounded-2xl border border-pastel-blue/40 bg-pastel-blue/10 dark:border-dream-border dark:bg-dream-bg/50 px-3.5 py-2.5 text-xs font-bold text-gray-600 dark:text-gray-300">
          {t('security.passkeys.unsupported_context')}
        </div>
      )}

      <form onSubmit={handleRegister} className="flex flex-col sm:flex-row gap-2">
        <input
          type="text"
          value={label}
          onChange={(e) => setLabel(e.target.value)}
          maxLength={128}
          placeholder={t('security.passkeys.label_placeholder')}
          disabled={!supported || busy || Boolean(user?.must_change_password)}
          className="flex-1 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border bg-white/80 dark:bg-dream-bg px-3.5 py-2 text-sm font-semibold text-gray-800 dark:text-white focus:outline-none focus:border-pastel-blue dark:focus:border-dream-neon-blue disabled:opacity-50"
        />
        <button
          type="submit"
          disabled={!supported || busy || Boolean(user?.must_change_password)}
          className="btn-puffy btn-puffy-green px-4 py-2 text-sm font-black text-gray-700 dark:text-gray-900 inline-flex items-center justify-center gap-1.5 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <Plus size={16} />
          <span>{busy ? t('common.saving') : t('security.passkeys.register_btn')}</span>
        </button>
      </form>

      {loading ? (
        <LoadingSpinner size="sm" className="py-6" />
      ) : items.length === 0 ? (
        <p className="text-xs font-semibold text-gray-400 dark:text-gray-400 py-2">
          {t('security.passkeys.empty')}
        </p>
      ) : (
        <div className="space-y-2">
          {items.map((item) => (
            <div
              key={item.id}
              className="rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-white/60 dark:bg-dream-bg/50 px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-3"
            >
              <div className="min-w-0 flex-1 space-y-0.5">
                {editingId === item.id ? (
                  <div className="flex items-center gap-1.5">
                    <input
                      type="text"
                      value={editingLabel}
                      onChange={(e) => setEditingLabel(e.target.value)}
                      maxLength={128}
                      className="flex-1 rounded-xl border border-pastel-blue/50 dark:border-dream-border bg-white dark:bg-dream-surface px-2.5 py-1 text-xs font-bold text-gray-800 dark:text-white"
                    />
                    <button
                      type="button"
                      onClick={() => handleRename(item)}
                      disabled={busy || !editingLabel.trim()}
                      className="btn-puffy btn-puffy-green p-1.5 text-gray-800 disabled:opacity-50"
                      aria-label={t('common.save')}
                    >
                      <Check size={14} />
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditingId(null)}
                      className="p-1.5 rounded-xl text-gray-400 hover:text-gray-600 dark:hover:text-gray-200"
                      aria-label={t('common.cancel')}
                    >
                      <X size={14} />
                    </button>
                  </div>
                ) : (
                  <div className="flex flex-wrap items-center gap-2">
                    <KeyRound size={14} className="text-blue-500 dark:text-dream-neon-blue shrink-0" />
                    <span className="font-black text-sm text-gray-800 dark:text-white truncate">{item.label}</span>
                    <span className="rounded-full bg-pastel-blue/20 dark:bg-dream-surface px-2 py-0.5 text-[11px] font-bold text-blue-700 dark:text-dream-neon-blue">
                      {algLabel(item.cose_alg)}
                    </span>
                  </div>
                )}
                <p className="text-[11px] text-gray-500 dark:text-gray-400">
                  {t('security.passkeys.meta_dates', {
                    created: new Date(item.created_at).toLocaleDateString(),
                    lastUsed: item.last_used_at ? new Date(item.last_used_at).toLocaleString() : t('security.passkeys.never_used'),
                  })}
                </p>
              </div>
              {editingId !== item.id && (
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => {
                      setEditingId(item.id)
                      setEditingLabel(item.label)
                    }}
                    disabled={busy}
                    className="rounded-xl border border-pastel-blue/35 dark:border-dream-border px-2.5 py-1.5 text-xs font-bold text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/10 disabled:opacity-50"
                    aria-label={t('common.edit')}
                  >
                    <Edit3 size={14} />
                  </button>
                  <button
                    type="button"
                    onClick={() => setPendingDelete(item)}
                    disabled={busy}
                    className="btn-puffy btn-puffy-danger px-2.5 py-1.5 text-xs font-bold text-white disabled:opacity-50"
                    aria-label={t('common.delete')}
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      <ConfirmActionModal
        open={Boolean(pendingDelete)}
        title={t('security.passkeys.delete_confirm_title')}
        description={t('security.passkeys.delete_confirm_desc', { name: pendingDelete?.label || '' })}
        confirmLabel={t('common.delete')}
        tone="danger"
        loading={busy}
        onCancel={() => setPendingDelete(null)}
        onConfirm={handleDelete}
      />
    </div>
  )
}
