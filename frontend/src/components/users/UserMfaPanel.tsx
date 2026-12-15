'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Administrative MFA management panel controlling policy modes and emergency resets for users.
 * JA: 管理者がユーザーの MFA 運用ポリシー（必須・任意・不要）および強制解除を管理するパネル。
 */

import { useCallback, useEffect, useState } from 'react'
import { KeyRound, ShieldCheck, ShieldOff } from 'lucide-react'
import toast from 'react-hot-toast'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import { userApi } from '@/lib/api'
import { isReauthCancelled } from '@/lib/reauth'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'
import type { User } from '@/types'

interface MfaState {
  user_id: string
  username: string
  display_name: string
  role: string
  permission_level: number
  mfa_enabled: boolean
  mfa_policy: 'required' | 'optional' | 'disabled'
}

const inputCls =
  'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
  'dark:bg-dream-surface dark:text-white font-semibold focus:outline-none disabled:opacity-50'

export default function UserMfaPanel({ user }: { user: User }) {
  const { t } = useI18n()
  const { hasPermission } = useAuth()
  const canPolicy = hasPermission('mfa.policy.change')
  const canForceReset = hasPermission('mfa.force_reset')

  const [state, setState] = useState<MfaState | null>(null)
  const [policy, setPolicy] = useState<'required' | 'optional' | 'disabled'>('optional')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [resetConfirmOpen, setResetConfirmOpen] = useState(false)

  const load = useCallback(async () => {
    try {
      const res = await userApi.getMfa(user.id)
      setState(res.data as MfaState)
      setPolicy((res.data as MfaState).mfa_policy || 'optional')
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('mfa.load_error'), t))
    } finally {
      setLoading(false)
    }
  }, [user.id, t])

  useEffect(() => { load() }, [load])

  const savePolicy = async () => {
    if (busy || !state || policy === state.mfa_policy) return
    setBusy(true)
    try {
      const res = await userApi.setMfaPolicy(user.id, policy)
      setState(res.data as MfaState)
      setPolicy((res.data as MfaState).mfa_policy)
      toast.success(t('mfa.policy_change_success'))
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('mfa.policy_change_error'), t))
    } finally {
      setBusy(false)
    }
  }

  const executeForceReset = async () => {
    if (busy) return
    setBusy(true)
    try {
      await userApi.forceResetMfa(user.id)
      toast.success(t('mfa.force_reset_success'))
      setResetConfirmOpen(false)
      await load()
    } catch (e: any) {
      if (isReauthCancelled(e)) return
      toast.error(extractErrorMessage(e, t('mfa.force_reset_error'), t))
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <p className="text-xs text-gray-400">{t('common.loading')}</p>
  if (!state) return null

  return (
    <div className="space-y-4">
      <div className="space-y-2 rounded-xl border border-pastel-blue/20 p-3 dark:border-dream-border">
        <label className="block text-xs font-bold text-gray-500">{t('mfa.manage_title')}</label>
        <p className="text-[11px] text-gray-400">{t('mfa.manage_desc')}</p>

        {/* 登録状態 */}
        <div className="flex items-center gap-2">
          <span className="text-xs font-bold text-gray-500">{t('mfa.state_label')}</span>
          <span
            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[10px] font-black ${
              state.mfa_enabled
                ? 'bg-green-100 text-green-600 dark:bg-green-900/30 dark:text-green-300'
                : 'bg-gray-100 text-gray-500 dark:bg-dream-bg dark:text-gray-400'
            }`}
          >
            {state.mfa_enabled ? <ShieldCheck size={11} /> : <ShieldOff size={11} />}
            {state.mfa_enabled ? t('mfa.enabled_badge') : t('mfa.disabled_badge')}
          </span>
        </div>

        {/* 運用区分 (mfa.policy.change 権限保持者のみ操作可) */}
        <div>
          <label className="mb-1 block text-xs font-bold text-gray-500">{t('mfa.policy')}</label>
          <select
            value={policy}
            onChange={(e) => setPolicy(e.target.value as MfaState['mfa_policy'])}
            disabled={!canPolicy || busy}
            className={inputCls}
          >
            <option value="required">{t('mfa.policy_required')}</option>
            <option value="optional">{t('mfa.policy_optional')}</option>
            <option value="disabled">{t('mfa.policy_disabled')}</option>
          </select>
          {canPolicy && (
            <button
              type="button"
              onClick={savePolicy}
              disabled={busy || policy === state.mfa_policy}
              className="btn-puffy mt-2 flex items-center gap-2 rounded-2xl px-4 py-2 text-sm font-bold text-gray-700 disabled:opacity-60"
            >
              <KeyRound size={14} /> {t('mfa.policy_save_btn')}
            </button>
          )}
        </div>

        {/* EN: Force reset action limited to accounts with `mfa.force_reset`.
            JA: 強制解除操作（mfa.force_reset 権限保持者のみ操作可）。 */}
        {canForceReset && (
          <div className="border-t border-pastel-blue/20 pt-3 dark:border-dream-border">
            <button
              type="button"
              onClick={() => setResetConfirmOpen(true)}
              disabled={busy || !state.mfa_enabled}
              className="flex items-center gap-2 rounded-2xl border-2 border-red-200 px-4 py-2 text-sm font-bold text-red-500 hover:bg-red-50 disabled:opacity-50 dark:border-red-900/40 dark:hover:bg-red-900/20"
            >
              <ShieldOff size={14} /> {t('mfa.force_reset_btn')}
            </button>
            <p className="mt-1 text-[11px] text-gray-400">{t('mfa.force_reset_hint')}</p>
          </div>
        )}
      </div>

      <ConfirmActionModal
        open={resetConfirmOpen}
        title={t('mfa.force_reset_btn')}
        description={t('mfa.force_reset_confirm')}
        confirmLabel={t('mfa.force_reset_btn')}
        tone="danger"
        loading={busy}
        zIndexClass="z-[60]"
        onConfirm={() => void executeForceReset()}
        onCancel={() => {
          if (!busy) setResetConfirmOpen(false)
        }}
      />
    </div>
  )
}
