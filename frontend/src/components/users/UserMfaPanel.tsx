'use client'
/**
 * [今回追加] ユーザー管理画面用の MFA 管理パネル。
 *
 * 他ユーザーに対する MFA 運用区分 (必須 / 任意 / 不要) の変更と、
 * MFA 登録状態の管理 (強制解除) を行う (3.2 / 3.3 / 6.2 / 7)。
 *
 * 権限:
 *   ・運用区分の変更  → mfa.policy.change 権限が必要。
 *   ・MFA の強制解除  → mfa.force_reset 権限が必要。
 *   ・いずれも対象は「自分より権限レベルが低いユーザーのみ」
 *     (バックエンド routers/users.py が強制。同一レベル・自分自身は 403)。
 *
 * 一般ユーザー本人による MFA の有効化 / 無効化は
 * パスワード変更画面 (PasswordChangeModal) からのみ行う (6.1)。
 * 文言はすべて i18n キー (ja_JP / en_US) 経由でハードコーディングなし。
 */
import { useCallback, useEffect, useState } from 'react'
import { KeyRound, ShieldCheck, ShieldOff } from 'lucide-react'
import toast from 'react-hot-toast'

import { userApi } from '@/lib/api'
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

  const forceReset = async () => {
    if (busy) return
    if (!window.confirm(t('mfa.force_reset_confirm'))) return
    setBusy(true)
    try {
      await userApi.forceResetMfa(user.id)
      toast.success(t('mfa.force_reset_success'))
      await load()
    } catch (e: any) {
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

        {/* 強制解除 (mfa.force_reset 権限保持者のみ操作可) */}
        {canForceReset && (
          <div className="border-t border-pastel-blue/20 pt-3 dark:border-dream-border">
            <button
              type="button"
              onClick={forceReset}
              disabled={busy || (!state.mfa_enabled && !state.mfa_enabled)}
              className="flex items-center gap-2 rounded-2xl border-2 border-red-200 px-4 py-2 text-sm font-bold text-red-500 hover:bg-red-50 disabled:opacity-50 dark:border-red-900/40 dark:hover:bg-red-900/20"
            >
              <ShieldOff size={14} /> {t('mfa.force_reset_btn')}
            </button>
            <p className="mt-1 text-[11px] text-gray-400">{t('mfa.force_reset_hint')}</p>
          </div>
        )}
      </div>
    </div>
  )
}
