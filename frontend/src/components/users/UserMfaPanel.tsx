'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Two-step sign-in of another user: whether it is required, and a reset for someone who lost their phone. Both have
 *     their own button and do not wait for the surrounding dialog to be saved.
 * JA: ほかのユーザーの 2 段階認証。必須にするかどうかと、スマホをなくした人のための解除を扱う。どちらも専用の
 *     ボタンで反映し、外側のダイアログの保存を待たない。
 */
import { useCallback, useEffect, useState } from 'react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { userApi } from '@/lib/api'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage } from '@/lib/utils'
import type { User } from '@/types'

type MfaPolicy = 'required' | 'optional' | 'disabled'
interface MfaState {
  mfa_enabled: boolean
  mfa_policy: MfaPolicy
}

export default function UserMfaPanel({ user }: { user: User }) {
  const { t } = useI18n()
  const { hasPermission } = useAuth()
  const canChangePolicy = hasPermission('mfa.policy.change')
  const [state, setState] = useState<MfaState | null>(null)
  const [choice, setChoice] = useState<MfaPolicy | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [confirming, setConfirming] = useState(false)

  const load = useCallback(async () => {
    try {
      setState((await userApi.getMfa(user.id)).data)
    } catch (err) {
      toast.error(extractErrorMessage(err, t('mfa.load_error'), t))
    } finally {
      setLoading(false)
    }
  }, [t, user.id])
  useEffect(() => { void load() }, [load])

  const changePolicy = async () => {
    if (!choice) return
    setBusy(true)
    try {
      setState((await userApi.setMfaPolicy(user.id, choice)).data)
      setChoice(null)
      toast.success(t('mfa.policy_change_success'))
    } catch (err) {
      if (!isReauthCancelled(err)) toast.error(extractErrorMessage(err, t('mfa.policy_change_error'), t))
    } finally {
      setBusy(false)
    }
  }
  const reset = async () => {
    setBusy(true)
    try {
      await userApi.forceResetMfa(user.id)
      toast.success(t('mfa.force_reset_success'))
      setConfirming(false)
      await load()
    } catch (err) {
      if (!isReauthCancelled(err)) toast.error(extractErrorMessage(err, t('mfa.force_reset_error'), t))
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <LoadingSpinner size="sm" className="py-4" />
  if (!state) return null

  return (
    <div className="space-y-4">
      <p className="text-sm font-bold text-gray-800 dark:text-white">{t(state.mfa_enabled ? 'mfa.user_enabled' : 'mfa.user_disabled')}</p>
      <Field label={t('mfa.policy')} hint={t('mfa.applies_at_once')}>
        <select value={choice ?? state.mfa_policy} onChange={(event) => setChoice(event.target.value as MfaPolicy)} disabled={!canChangePolicy || busy} className={INPUT_CLASS}>
          {(['required', 'optional', 'disabled'] as const).map((policy) => <option key={policy} value={policy}>{t(`mfa.policy_${policy}`)}</option>)}
        </select>
      </Field>
      {choice && choice !== state.mfa_policy && (
        <button type="button" onClick={() => void changePolicy()} disabled={busy} className="btn-puffy min-h-11 px-5 text-sm disabled:opacity-50">{t('mfa.policy_save_btn')}</button>
      )}
      {hasPermission('mfa.force_reset') && (
        <div className="space-y-2">
          <button type="button" onClick={() => setConfirming(true)} disabled={busy || !state.mfa_enabled} className="btn-plain min-h-11 px-4 text-sm text-red-700 disabled:opacity-50 dark:text-red-300">{t('mfa.force_reset_btn')}</button>
          <p className="text-sm text-gray-600 dark:text-gray-300">{t('mfa.force_reset_hint')}</p>
        </div>
      )}
      <ConfirmActionModal
        open={confirming}
        title={t('mfa.force_reset_btn')}
        description={t('mfa.force_reset_confirm')}
        confirmLabel={t('mfa.force_reset_action')}
        tone="danger"
        loading={busy}
        zIndexClass="z-[60]"
        onConfirm={() => void reset()}
        onCancel={() => setConfirming(false)}
      />
    </div>
  )
}
