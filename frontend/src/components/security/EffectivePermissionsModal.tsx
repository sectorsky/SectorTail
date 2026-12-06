'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Searchable modal inspector displaying resolved effective permissions and grant sources for a user account.
 * JA: ユーザーアカウントの実効権限と継承元ソースを検索・絞り込み確認する権限インスペクタモーダル。
 */

import { useEffect, useMemo, useState } from 'react'
import { motion } from 'framer-motion'
import { CheckCircle2, Search, ShieldCheck, X, XCircle } from 'lucide-react'
import toast from 'react-hot-toast'

import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { userApi } from '@/lib/api'
import { extractErrorMessage, translateKeySafe } from '@/lib/utils'

export type EffectivePermissionsTarget =
  | { mode: 'self' }
  | { mode: 'user'; userId: string; username: string }

interface EffectivePermEntry {
  key: string
  description: string
  is_server_scoped: boolean
  allowed: boolean
  source: string
  grant?: { allow_server_ids?: string[]; deny_server_ids?: string[] } | null
}

interface EffectivePermissionsModalProps {
  target: EffectivePermissionsTarget | null
  onClose: () => void
}

/**
 * EN: Render effective permissions diagnostic table with search and allowed-only filter controls.
 * JA: 検索および許可のみフィルタ機能を備えた実効権限診断モーダルを描画する。
 */
export default function EffectivePermissionsModal({
  target,
  onClose,
}: EffectivePermissionsModalProps) {
  const { t } = useI18n()
  const [entries, setEntries] = useState<EffectivePermEntry[]>([])
  const [loading, setLoading] = useState(false)
  const [query, setQuery] = useState('')
  const [allowedOnly, setAllowedOnly] = useState(false)

  useEffect(() => {
    if (!target) return
    let active = true
    setLoading(true)
    const req =
      target.mode === 'self'
        ? userApi.myEffectivePermissions()
        : userApi.effectivePermissions(target.userId)
    req
      .then((res) => {
        if (!active) return
        const perms = Array.isArray(res.data?.permissions) ? res.data.permissions : []
        setEntries(perms as EffectivePermEntry[])
      })
      .catch((err) => {
        if (active) toast.error(extractErrorMessage(err, t('common.error'), t))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [target, t])

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    return entries.filter((item) => {
      if (allowedOnly && !item.allowed) return false
      if (!q) return true
      const desc = translateKeySafe(t, `perm_desc.${item.key}`, item.description || '')
      return (
        item.key.toLowerCase().includes(q) ||
        desc.toLowerCase().includes(q) ||
        (item.description || '').toLowerCase().includes(q)
      )
    })
  }, [entries, query, allowedOnly, t])

  if (!target) return null

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.9, y: 20 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy relative flex max-h-[88vh] w-full max-w-3xl flex-col p-6"
      >
        <div className="mb-4 flex items-center justify-between gap-2">
          <h2 className="flex items-center gap-2 text-lg font-black text-gray-800 dark:text-white">
            <ShieldCheck size={18} className="text-pastel-blue dark:text-dream-neon-blue" />
            <span>
              {target.mode === 'self'
                ? t('security.effective_permissions_self_title')
                : t('security.effective_permissions_user_title', { user: target.username })}
            </span>
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label={t('common.close')}
            className="rounded-2xl p-2 text-gray-400 transition hover:bg-white/70 dark:hover:bg-dream-surface"
          >
            <X size={18} />
          </button>
        </div>

        <div className="mb-3 flex flex-wrap items-center gap-3">
          <div className="relative min-w-[200px] flex-1">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={t('common.search')}
              className="w-full rounded-2xl border-2 border-pastel-blue/40 bg-white py-2 pl-9 pr-3 text-xs font-semibold text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white"
            />
          </div>
          <label className="flex cursor-pointer items-center gap-2 text-xs font-bold text-gray-600 dark:text-gray-300">
            <input
              type="checkbox"
              checked={allowedOnly}
              onChange={(e) => setAllowedOnly(e.target.checked)}
              className="h-4 w-4 accent-pink-500"
            />
            <span>{t('security.effective_permissions_allowed_only')}</span>
          </label>
        </div>

        <div className="flex-1 space-y-2 overflow-y-auto pr-1">
          {loading ? (
            <LoadingSpinner className="py-12" />
          ) : filtered.length === 0 ? (
            <p className="py-10 text-center text-sm font-bold text-gray-400">{t('common.empty')}</p>
          ) : (
            filtered.map((item) => {
              const loc = t(`perm_desc.${item.key}`)
              const desc = loc !== `perm_desc.${item.key}` ? loc : item.description
              const scopedCount = item.grant?.allow_server_ids?.length || 0
              return (
                <div
                  key={item.key}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-pastel-blue/25 bg-white/80 px-3.5 py-2.5 dark:border-dream-border dark:bg-dream-bg/60"
                >
                  <div className="min-w-0 flex-1">
                    <p className="font-mono text-xs font-black text-gray-800 dark:text-white">{item.key}</p>
                    {desc && <p className="text-[11px] text-gray-500 dark:text-gray-400">{desc}</p>}
                  </div>
                  <div className="flex items-center gap-1.5 text-[11px] font-bold">
                    {item.is_server_scoped && scopedCount > 0 && (
                      <span className="rounded-xl bg-pastel-blue/15 px-2 py-0.5 text-gray-600 dark:bg-dream-surface dark:text-gray-300">
                        {t('security.effective_permissions_scoped_count', { count: scopedCount })}
                      </span>
                    )}
                    <span className="rounded-xl bg-gray-100 px-2 py-0.5 text-gray-600 dark:bg-dream-surface dark:text-gray-300">
                      {item.source}
                    </span>
                    <span
                      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 font-black ${
                        item.allowed
                          ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300'
                          : 'bg-gray-100 text-gray-500 dark:bg-dream-border dark:text-gray-400'
                      }`}
                    >
                      {item.allowed ? <CheckCircle2 size={12} /> : <XCircle size={12} />}
                      {item.allowed ? t('security.perm_allowed') : t('security.perm_denied')}
                    </span>
                  </div>
                </div>
              )
            })
          )}
        </div>
      </motion.div>
    </motion.div>
  )
}
