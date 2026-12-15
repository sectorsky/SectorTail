'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Administrator SSO provider registry card for /admin/security.
 * JA: 管理者向け SSO ログインプロバイダ管理カード (/admin/security)。
 */

import { useCallback, useEffect, useState } from 'react'
import { Copy, Edit3, Globe, Plus, Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import AdminSsoProviderModal from '@/components/security/AdminSsoProviderModal'
import { useI18n } from '@/contexts/I18nContext'
import { ssoApi, type SsoAdminProvider } from '@/lib/api/sso'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage } from '@/lib/utils'

/**
 * EN: Lists configured login SSO providers with callback URL copy and step-up protected CRUD triggers.
 * JA: コールバック URL コピー機能および再認証付き CRUD 操作を備えた SSO プロバイダ管理カードを描画する。
 */
export default function AdminSsoProvidersCard() {
  const { t } = useI18n()
  const [providers, setProviders] = useState<SsoAdminProvider[]>([])
  const [loading, setLoading] = useState(true)
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<SsoAdminProvider | null>(null)
  const [pendingDelete, setPendingDelete] = useState<SsoAdminProvider | null>(null)
  const [busy, setBusy] = useState(false)

  const callbackUrl =
    typeof window !== 'undefined' ? `${window.location.origin}/auth/sso/callback` : '/auth/sso/callback'

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await ssoApi.listAdminProviders()
      setProviders(Array.isArray(res.data) ? res.data : [])
    } catch (err: unknown) {
      toast.error(extractErrorMessage(err, t('admin.sso.load_error'), t))
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => {
    void load()
  }, [load])

  const copyCallback = async () => {
    try {
      await navigator.clipboard.writeText(callbackUrl)
      toast.success(t('common.copied'))
    } catch {
      // EN: Ignore clipboard permission rejections in restricted browser contexts.
      // JA: 非セキュア環境等でクリップボード権限が拒否された場合は無視する。
    }
  }

  const handleDelete = async () => {
    if (!pendingDelete || busy) return
    setBusy(true)
    try {
      await ssoApi.deleteProvider(pendingDelete.id)
      toast.success(t('admin.sso.delete_success'))
      setPendingDelete(null)
      await load()
    } catch (err: unknown) {
      if (isReauthCancelled(err)) return
      toast.error(extractErrorMessage(err, t('admin.sso.delete_error'), t))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="card-puffy p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Globe size={18} className="text-pastel-pink dark:text-dream-neon-pink" />
          <div>
            <h3 className="font-black text-gray-800 dark:text-white">{t('admin.sso.title')}</h3>
            <p className="text-xs text-gray-500 dark:text-gray-400">{t('admin.sso.desc')}</p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => {
            setEditing(null)
            setModalOpen(true)
          }}
          className="btn-puffy btn-puffy-green px-3.5 py-2 text-xs font-black text-gray-700 dark:text-gray-900 inline-flex items-center gap-1.5"
        >
          <Plus size={14} />
          <span>{t('admin.sso.add_btn')}</span>
        </button>
      </div>

      <div className="rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-pastel-blue/10 dark:bg-dream-bg/50 px-3.5 py-2 flex flex-wrap items-center justify-between gap-2 text-xs">
        <span className="font-bold text-gray-600 dark:text-gray-300">
          {t('admin.sso.callback_url_label')}: <code className="font-mono text-blue-700 dark:text-dream-neon-blue">{callbackUrl}</code>
        </span>
        <button
          type="button"
          onClick={copyCallback}
          className="inline-flex items-center gap-1 font-bold text-blue-600 dark:text-dream-neon-blue hover:underline"
        >
          <Copy size={13} />
          <span>{t('admin.sso.copy_btn')}</span>
        </button>
      </div>

      {loading ? (
        <LoadingSpinner size="sm" className="py-6" />
      ) : providers.length === 0 ? (
        <p className="text-xs font-semibold text-gray-400 py-2">{t('admin.sso.empty')}</p>
      ) : (
        <div className="space-y-2.5">
          {providers.map((p) => (
            <div
              key={p.id}
              className="rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-white/60 dark:bg-dream-bg/50 px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-3"
            >
              <div className="min-w-0 space-y-0.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-black text-sm text-gray-800 dark:text-white">{p.display_name}</span>
                  <span className="rounded-full bg-pastel-blue/20 dark:bg-dream-surface px-2 py-0.5 text-[11px] font-bold text-blue-700 dark:text-dream-neon-blue">
                    {p.preset.toUpperCase()}
                  </span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[11px] font-bold ${
                      p.enabled
                        ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-dream-neon-green'
                        : 'bg-pastel-pink/20 text-rose-700 dark:bg-rose-900/30 dark:text-dream-neon-pink'
                    }`}
                  >
                    {p.enabled ? t('admin.sso.status_enabled') : t('admin.sso.status_disabled')}
                  </span>
                  {p.jit_enabled && (
                    <span className="rounded-full bg-amber-100 dark:bg-amber-900/30 px-2 py-0.5 text-[11px] font-bold text-amber-700 dark:text-dream-neon-yellow">
                      JIT: {p.jit_default_role}
                    </span>
                  )}
                </div>
                <p className="text-[11px] font-mono text-gray-500 dark:text-gray-400 truncate">
                  {p.slug} — {p.issuer_url || p.authorization_endpoint}
                </p>
              </div>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => {
                    setEditing(p)
                    setModalOpen(true)
                  }}
                  className="rounded-xl border border-pastel-blue/35 dark:border-dream-border px-2.5 py-1.5 text-xs font-bold text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/10"
                  aria-label={t('common.edit')}
                >
                  <Edit3 size={14} />
                </button>
                <button
                  type="button"
                  onClick={() => setPendingDelete(p)}
                  className="btn-puffy btn-puffy-danger px-2.5 py-1.5 text-xs font-bold text-white"
                  aria-label={t('common.delete')}
                >
                  <Trash2 size={14} />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {modalOpen && (
        <AdminSsoProviderModal
          initial={editing}
          onClose={() => {
            setModalOpen(false)
            setEditing(null)
          }}
          onSaved={() => {
            setModalOpen(false)
            setEditing(null)
            void load()
          }}
        />
      )}

      <ConfirmActionModal
        open={Boolean(pendingDelete)}
        title={t('admin.sso.delete_confirm_title')}
        description={t('admin.sso.delete_confirm_desc', { name: pendingDelete?.display_name || '' })}
        confirmLabel={t('common.delete')}
        tone="danger"
        loading={busy}
        onCancel={() => setPendingDelete(null)}
        onConfirm={handleDelete}
      />
    </div>
  )
}
