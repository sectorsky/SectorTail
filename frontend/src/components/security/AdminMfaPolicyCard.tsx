'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Who uses two-step sign-in, and for whom it is required.
 * JA: 2 段階認証をだれが使っているかと、だれに必須とするかを管理するカード。
 */
import { useCallback, useEffect, useMemo, useState } from 'react'
import { AlertTriangle, CheckCircle2, CircleMinus, Search, ShieldCheck } from 'lucide-react'
import toast from 'react-hot-toast'
import LoadingSpinner from '@/components/LoadingSpinner'
import { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { userApi } from '@/lib/api'
import { isReauthCancelled } from '@/lib/reauth'
import { cn, extractErrorMessage } from '@/lib/utils'
import type { User } from '@/types'

const SEARCH_FROM = 6
type MfaPolicy = 'required' | 'optional' | 'disabled'

export default function AdminMfaPolicyCard() {
  const { t } = useI18n()
  const { user: me, hasPermission } = useAuth()
  const [users, setUsers] = useState<User[] | null>(null)
  const [query, setQuery] = useState('')
  const [busyId, setBusyId] = useState<string | null>(null)
  const canChange = me?.role === 'admin' || hasPermission('mfa.policy.change')

  const load = useCallback(async () => {
    try {
      const { data } = await userApi.list({ sort_by: 'username', sort_dir: 'asc' })
      setUsers(Array.isArray(data) ? data : [])
    } catch (err) {
      setUsers([])
      toast.error(extractErrorMessage(err, t('mfa.load_error'), t))
    }
  }, [t])
  useEffect(() => { void load() }, [load])

  const shown = useMemo(() => {
    const words = query.trim().toLowerCase()
    return (users ?? []).filter((user) => !words || `${user.username} ${user.display_name ?? ''}`.toLowerCase().includes(words))
  }, [query, users])
  const enabled = (users ?? []).filter((user) => user.mfa_enabled).length
  const waiting = (users ?? []).filter((user) => user.mfa_policy === 'required' && !user.mfa_enabled).length

  const change = async (target: User, policy: MfaPolicy) => {
    setBusyId(target.id)
    try {
      await userApi.setMfaPolicy(target.id, policy)
      toast.success(t('mfa.policy_change_success'))
      setUsers((current) => current?.map((user) => (user.id === target.id ? { ...user, mfa_policy: policy } : user)) ?? null)
    } catch (err) {
      if (!isReauthCancelled(err)) toast.error(extractErrorMessage(err, t('mfa.policy_change_error'), t))
    } finally {
      setBusyId(null)
    }
  }

  return (
    <SectionCard title={t('security.mfa_overview_title')} icon={ShieldCheck} description={t('security.mfa_overview_desc')}>
      {!users ? <LoadingSpinner size="sm" className="py-6" /> : (
        <>
          <p className="text-base font-extrabold text-gray-800 dark:text-white">
            {t('security.mfa_enabled_ratio', { enabled, total: users.length })}
            {waiting > 0 && <span className="text-amber-800 dark:text-amber-200"> {t('security.mfa_required_waiting', { count: waiting })}</span>}
          </p>
          {users.length >= SEARCH_FROM && (
            <div className="relative">
              <Search size={17} aria-hidden="true" className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-500 dark:text-gray-300" />
              <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} aria-label={t('users.search_placeholder')} placeholder={t('users.search_placeholder')} className={cn(INPUT_CLASS, 'pl-10')} />
            </div>
          )}
          <ul className="custom-scrollbar max-h-[28rem] space-y-2 overflow-y-auto">
            {shown.map((user) => {
              const policy: MfaPolicy = user.mfa_policy || 'optional'
              const missing = policy === 'required' && !user.mfa_enabled
              const Icon = user.mfa_enabled ? CheckCircle2 : missing ? AlertTriangle : CircleMinus
              return (
                <li key={user.id} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-pastel-blue/15 p-3 pl-4 dark:bg-dream-bg/60">
                  <div className="min-w-0 flex-1 basis-44">
                    <p className="break-all text-sm font-bold text-gray-800 dark:text-white">{user.display_name || user.username} <span className="font-semibold text-gray-600 dark:text-gray-300">@{user.username}</span></p>
                    <p className={cn('flex items-center gap-1.5 text-sm', user.mfa_enabled ? 'text-emerald-700 dark:text-dream-neon-green' : missing ? 'font-bold text-amber-800 dark:text-amber-200' : 'text-gray-600 dark:text-gray-300')}>
                      <Icon size={16} aria-hidden="true" className="shrink-0" /> {t(user.mfa_enabled ? 'mfa.enabled_badge' : missing ? 'mfa.missing_badge' : 'mfa.disabled_badge')}
                    </p>
                  </div>
                  <select
                    aria-label={t('security.mfa_policy_for', { name: user.display_name || user.username })}
                    value={policy}
                    disabled={!canChange || busyId !== null}
                    onChange={(event) => void change(user, event.target.value as MfaPolicy)}
                    className={cn(INPUT_CLASS, 'w-auto')}
                  >
                    {(['required', 'optional', 'disabled'] as const).map((key) => <option key={key} value={key}>{t(`mfa.policy_${key}`)}</option>)}
                  </select>
                </li>
              )
            })}
            {shown.length === 0 && <li className="py-4 text-center text-sm text-gray-600 dark:text-gray-300">{t('users.no_users')}</li>}
          </ul>
        </>
      )}
    </SectionCard>
  )
}
