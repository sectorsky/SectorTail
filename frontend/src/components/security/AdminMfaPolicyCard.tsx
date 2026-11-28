'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Administrator card summarizing MFA enrollment rates and managing per-user MFA policy settings.
 * JA: 全ユーザーの MFA 登録適合状況サマリーとユーザー別 MFA 運用ポリシーを管理する管理者向けカード。
 */
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Search, ShieldAlert, ShieldCheck, ShieldOff } from 'lucide-react'
import toast from 'react-hot-toast'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { userApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import LoadingSpinner from '@/components/LoadingSpinner'
import type { User } from '@/types'

const INPUT_CLS =
  'px-2.5 py-1.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
  'bg-white dark:bg-dream-bg text-xs font-bold text-gray-700 dark:text-white focus:outline-none disabled:opacity-50'

/**
 * EN: Displays MFA policy compliance metrics and allows authorized admins to change per-user policy modes.
 * JA: 全社的な MFA 適用率とユーザー単位の運用区分（必須/任意/不要）変更を提供するカード。
 */
export default function AdminMfaPolicyCard() {
  const { t } = useI18n()
  const { user: currentUser, hasPermission } = useAuth()
  const [users, setUsers] = useState<User[]>([])
  const [loading, setLoading] = useState(true)
  const [query, setQuery] = useState('')
  const [busyUserId, setBusyUserId] = useState<string | null>(null)

  const canChangePolicy = currentUser?.role === 'admin' || hasPermission('mfa.policy.change')

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await userApi.list({ sort_by: 'username', sort_dir: 'asc' })
      setUsers(Array.isArray(res.data) ? (res.data as User[]) : [])
    } catch (e: unknown) {
      toast.error(extractErrorMessage(e, t('mfa.load_error'), t))
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => {
    void load()
  }, [load])

  const stats = useMemo(() => {
    const total = users.length
    const enabledCount = users.filter(u => Boolean(u.mfa_enabled)).length
    const requiredUsers = users.filter(u => u.mfa_policy === 'required')
    const requiredCompliant = requiredUsers.filter(u => Boolean(u.mfa_enabled)).length
    const rate = total > 0 ? Math.round((enabledCount / total) * 100) : 0
    return {
      total,
      enabledCount,
      requiredCount: requiredUsers.length,
      requiredCompliant,
      rate,
    }
  }, [users])

  const filteredUsers = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q) return users
    return users.filter(
      u => u.username.toLowerCase().includes(q) || (u.display_name || '').toLowerCase().includes(q),
    )
  }, [users, query])

  const handlePolicyChange = async (targetUser: User, nextPolicy: 'required' | 'optional' | 'disabled') => {
    if (!canChangePolicy || busyUserId) return
    setBusyUserId(targetUser.id)
    try {
      await userApi.setMfaPolicy(targetUser.id, nextPolicy)
      toast.success(t('mfa.policy_change_success'))
      setUsers(prev => prev.map(u => (u.id === targetUser.id ? { ...u, mfa_policy: nextPolicy } : u)))
    } catch (e: unknown) {
      toast.error(extractErrorMessage(e, t('mfa.policy_change_error'), t))
    } finally {
      setBusyUserId(null)
    }
  }

  return (
    <div className="card-puffy p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <ShieldCheck size={18} className="text-pastel-pink" />
          <div>
            <h3 className="font-black text-gray-800 dark:text-white">{t('security.mfa_overview_title')}</h3>
            <p className="text-xs text-gray-500 dark:text-gray-400">{t('security.mfa_overview_desc')}</p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs font-black">
          <span className="rounded-full bg-pastel-blue/20 px-3 py-1 text-blue-700 dark:bg-dream-bg/60 dark:text-dream-neon-blue">
            {t('security.mfa_enabled_ratio', {
              enabled: stats.enabledCount,
              total: stats.total,
              rate: stats.rate,
            })}
          </span>
          {stats.requiredCount > 0 && (
            <span className="px-3 py-1 rounded-full bg-amber-100 dark:bg-amber-900/30 text-amber-700 dark:text-dream-neon-yellow">
              {t('security.mfa_required_compliance', {
                done: stats.requiredCompliant,
                total: stats.requiredCount,
              })}
            </span>
          )}
        </div>
      </div>

      <div className="relative max-w-xs xl:max-w-none">
        <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
        <input
          type="text"
          value={query}
          onChange={e => setQuery(e.target.value)}
          placeholder={t('security.mfa_search_user')}
          className="w-full rounded-xl border border-pastel-blue/40 bg-white py-2 pl-8 pr-3 text-xs font-semibold text-gray-700 focus:outline-none dark:border-dream-border dark:bg-dream-bg dark:text-white"
        />
      </div>

      {loading ? (
        <LoadingSpinner size="md" className="py-6" />
      ) : filteredUsers.length === 0 ? (
        <p className="text-xs text-gray-400 text-center py-6">{t('users.no_users')}</p>
      ) : (
        <div className="max-h-[320px] space-y-2 overflow-y-auto pr-1 xl:max-h-[560px]">
          {filteredUsers.map(u => {
            const currentPolicy = u.mfa_policy || 'optional'
            const enabled = Boolean(u.mfa_enabled)
            const needsSetup = currentPolicy === 'required' && !enabled
            return (
              <div
                key={u.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-pastel-blue/10 p-3 dark:bg-dream-bg/60"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-bold text-gray-800 dark:text-white truncate">
                      {u.display_name || u.username}
                    </span>
                    <span className="text-xs text-gray-400 truncate">@{u.username}</span>
                    <span
                      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-black ${
                        enabled
                          ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300'
                          : needsSetup
                            ? 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-dream-neon-yellow'
                            : 'bg-gray-100 text-gray-500 dark:bg-dream-bg dark:text-gray-400'
                      }`}
                    >
                      {enabled ? <ShieldCheck size={10} /> : needsSetup ? <ShieldAlert size={10} /> : <ShieldOff size={10} />}
                      {enabled ? t('mfa.enabled_badge') : t('mfa.disabled_badge')}
                    </span>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <select
                    aria-label={`${u.username} ${t('mfa.policy')}`}
                    value={currentPolicy}
                    disabled={!canChangePolicy || busyUserId === u.id}
                    onChange={e =>
                      void handlePolicyChange(u, e.target.value as 'required' | 'optional' | 'disabled')
                    }
                    className={INPUT_CLS}
                  >
                    <option value="required">{t('mfa.policy_required')}</option>
                    <option value="optional">{t('mfa.policy_optional')}</option>
                    <option value="disabled">{t('mfa.policy_disabled')}</option>
                  </select>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
