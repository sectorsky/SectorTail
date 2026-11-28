'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Multi-Factor Authentication (MFA / TOTP) configuration card for security settings.
 * JA: セキュリティ設定画面における多要素認証 (MFA / TOTP) の有効化・解除を行う設定カード。
 */

import { useState } from 'react'
import { KeyRound, ShieldCheck, ShieldOff } from 'lucide-react'
import toast from 'react-hot-toast'

import { securityApi } from '@/lib/api'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'
// EN: QR/secret box and recovery code controls for MFA setup.
// JA: MFA セットアップ用 QR・秘密鍵ボックスおよびリカバリーコード管理コンポーネント。
import MfaQrSecretBox from '@/components/security/MfaQrSecretBox'
import RecoveryCodesModal from '@/components/security/RecoveryCodesModal'
import RecoveryCodesSection from '@/components/security/RecoveryCodesSection'

export default function MfaSetupCard() {
  const { t } = useI18n()
  const { user, setUser, refreshUser } = useAuth()
  const [setup, setSetup] = useState<{ secret: string; uri: string } | null>(null)
  const [code, setCode] = useState('')
  const [busy, setBusy] = useState(false)
  const [disableOpen, setDisableOpen] = useState(false)
  const [password, setPassword] = useState('')
  const [disableCode, setDisableCode] = useState('')
  const [issuedRecoveryCodes, setIssuedRecoveryCodes] = useState<string[] | null>(null)
  // EN: Busy state for toggling the login MFA reminder dismissal preference.
  // JA: ログイン時 MFA 案内非表示設定の更新中フラグ。
  const [dismissBusy, setDismissBusy] = useState(false)

  if (!user) return null
  const enabled = !!user.mfa_enabled
  // EN: `required` indicates the enforced policy still requires MFA enrollment.
  // JA: `required` は運用区分が必須かつ未設定の状態を表す。
  const required = !!user.mfa_required
  const policy = user.mfa_policy || 'optional'
  // EN: Current preference for hiding the login MFA enrollment banner.
  // JA: ログイン時 MFA 案内の非表示設定の現在値。
  const dismissed = !!user.mfa_setup_dismissed

  // EN: Toggle the login MFA reminder dismissal preference from Security Settings.
  // JA: セキュリティ設定画面からログイン時 MFA 案内の表示・非表示を切り替える。
  const toggleDismissed = async (next: boolean) => {
    if (dismissBusy) return
    setDismissBusy(true)
    try {
      await securityApi.mfaSetupDismissed(next)
      setUser({ ...user, mfa_setup_dismissed: next })
      toast.success(t(next ? 'mfa.setup_dismissed' : 'mfa.setup_dismissed_off'))
      void refreshUser()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('mfa.setup_dismissed_error'), t))
    } finally {
      setDismissBusy(false)
    }
  }

  const startSetup = async () => {
    if (busy) return
    setBusy(true)
    try {
      const res = await securityApi.mfaSetup()
      setSetup(res.data)
      setCode('')
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('mfa.setup_load_error'), t))
    } finally {
      setBusy(false)
    }
  }

  const confirm = async (e: React.FormEvent) => {
    e.preventDefault()
    if (busy) return
    setBusy(true)
    try {
      const res = await securityApi.mfaConfirm(code)
      toast.success(t('mfa.enable_success'))
      setSetup(null)
      setCode('')
      const codes = Array.isArray(res.data?.recovery_codes) ? res.data.recovery_codes : []
      if (codes.length > 0) {
        setIssuedRecoveryCodes(codes)
      }
      setUser({
        ...user,
        mfa_enabled: true,
        mfa_required: false,
        mfa_recovery_codes_remaining: codes.length || user.mfa_recovery_codes_remaining,
      })
      void refreshUser()
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('mfa.enable_error'), t))
    } finally {
      setBusy(false)
    }
  }

  const disable = async (e: React.FormEvent) => {
    e.preventDefault()
    if (busy) return
    setBusy(true)
    try {
      await securityApi.mfaDisable(password, disableCode)
      toast.success(t('mfa.disable_success'))
      setDisableOpen(false)
      setPassword('')
      setDisableCode('')
      setUser({ ...user, mfa_enabled: false })
      void refreshUser()
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('mfa.disable_error'), t))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="card-puffy p-5">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <KeyRound size={18} className="text-pastel-pink" />
          <h3 className="font-black text-gray-800 dark:text-white">{t('mfa.title')}</h3>
        </div>
        <span
          className={`rounded-full px-2.5 py-0.5 text-[10px] font-black ${
            enabled
              ? 'bg-green-100 text-green-600 dark:bg-green-900/30 dark:text-green-300'
              : required
                ? 'bg-amber-100 text-amber-600 dark:bg-amber-900/30 dark:text-amber-300'
                : 'bg-gray-100 text-gray-500 dark:bg-dream-bg dark:text-gray-400'
          }`}
        >
          {enabled ? t('mfa.enabled_badge') : required ? t('mfa.required_badge') : t('mfa.disabled_badge')}
        </span>
      </div>
      <p className="mb-2 text-xs text-gray-500 dark:text-gray-400">{t('mfa.desc')}</p>
      {/* EN: Display active MFA enforcement policy. JA: MFA 運用区分 (必須 / 任意 / 不要) を表示する。 */}
      <p className="mb-4 text-[11px] font-bold text-gray-400">
        {t('mfa.policy')}: {t(`mfa.policy_${policy}`)}
      </p>

      {/* EN: Allow re-enabling the login MFA setup prompt if dismissed on login.
          JA: ログイン時に非表示にした MFA 案内をここから再設定できる。 */}
      <div className="mb-4 space-y-1.5 rounded-2xl border border-pastel-blue/30 bg-pastel-blue/5 p-3 dark:border-dream-border dark:bg-dream-bg/40">
        <label className="flex cursor-pointer items-center gap-2 text-xs font-bold text-gray-600 hover:text-gray-800 dark:text-gray-200 dark:hover:text-white">
          <input
            type="checkbox"
            checked={dismissed}
            disabled={dismissBusy}
            onChange={(e) => toggleDismissed(e.target.checked)}
            className="h-4 w-4 accent-pastel-blue"
          />
          {t('mfa.setup_dismissed_label')}
        </label>
        <p className="pl-6 text-[11px] text-gray-400 dark:text-gray-400">{t('mfa.setup_dismissed_hint')}</p>
      </div>

      {/* EN: When policy is required and unenrolled, enrollment uses the mandatory login flow.
          JA: 運用区分が「必須」で未設定の場合はログイン時の強制フローから登録する。 */}
      {!enabled && policy === 'required' && (
        <p className="text-xs font-bold text-amber-500">{t('mfa.required_login_notice')}</p>
      )}

      {!enabled && !setup && policy !== 'required' && (
        <button
          onClick={startSetup}
          disabled={busy}
          className="btn-puffy flex items-center gap-2 rounded-2xl px-4 py-2.5 text-sm font-bold text-gray-700 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <ShieldCheck size={16} />
          {busy ? t('mfa.setting_up') : t('mfa.setup_btn')}
        </button>
      )}

      {!enabled && setup && (
        <form onSubmit={confirm} className="grid grid-cols-1 gap-6 md:grid-cols-12 md:items-start">
          <div className="md:col-span-6">
            <MfaQrSecretBox uri={setup.uri} secret={setup.secret} t={t} showScanHint />
          </div>
          <div className="space-y-4 md:col-span-6 md:pt-1">
            <div>
              <label className="mb-1.5 block text-sm font-bold text-gray-600 dark:text-gray-300">
                {t('mfa.confirm_code_label')}
              </label>
              <input
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                value={code}
                onChange={(e) => setCode(e.target.value)}
                required
                placeholder={t('mfa.confirm_code_placeholder')}
                className="w-full rounded-2xl border-2 border-pastel-blue/50 bg-white/80 px-4 py-2.5 text-center text-lg font-semibold tracking-[0.4em] text-gray-800 focus:border-pastel-blue focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white dark:focus:border-dream-neon-blue"
              />
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="submit"
                disabled={busy}
                className="btn-puffy rounded-2xl px-4 py-2.5 text-sm font-bold text-gray-700 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {busy ? t('mfa.confirming') : t('mfa.confirm_btn')}
              </button>
              <button
                type="button"
                onClick={() => { setSetup(null); setCode('') }}
                className="rounded-2xl border border-pastel-blue/30 px-4 py-2.5 text-sm font-bold text-gray-500 hover:bg-pastel-blue/10 dark:border-dream-border dark:text-gray-300 dark:hover:bg-dream-bg"
              >
                {t('common.cancel')}
              </button>
            </div>
          </div>
        </form>
      )}

      {/* EN: Self-disabling MFA is disallowed under the `required` policy. JA: 運用区分が「必須」の場合は自己無効化を許可しない。 */}
      {enabled && policy === 'required' && (
        <p className="text-xs font-bold text-amber-500">{t('mfa.policy_required_cannot_disable')}</p>
      )}

      {enabled && !disableOpen && policy !== 'required' && (
        <button
          onClick={() => { setDisableOpen(true); setPassword(''); setDisableCode('') }}
          className="flex items-center gap-2 rounded-2xl border-2 border-red-200 px-4 py-2.5 text-sm font-bold text-red-500 hover:bg-red-50 dark:border-red-900/40 dark:hover:bg-red-900/20"
        >
          <ShieldOff size={16} />
          {t('mfa.disable_btn')}
        </button>
      )}

      {enabled && disableOpen && (
        <form onSubmit={disable} className="space-y-3 rounded-2xl border border-red-200/70 bg-red-50/40 p-4 dark:border-red-900/40 dark:bg-red-950/15">
          <p className="text-xs font-bold text-gray-600 dark:text-gray-300">{t('mfa.disable_section')}</p>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 md:items-start">
            <div>
              <label className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">{t('mfa.disable_password_label')}</label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                autoComplete="current-password"
                placeholder={t('mfa.disable_password_label')}
                className="w-full rounded-2xl border-2 border-pastel-blue/50 bg-white/90 px-4 py-2.5 font-semibold text-gray-800 focus:border-pastel-blue focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">{t('mfa.disable_code_label')}</label>
              <input
                type="text"
                value={disableCode}
                onChange={(e) => setDisableCode(e.target.value)}
                required
                autoComplete="one-time-code"
                placeholder={t('mfa.disable_code_placeholder')}
                className="w-full rounded-2xl border-2 border-pastel-blue/50 bg-white/90 px-4 py-2.5 font-mono font-semibold text-gray-800 focus:border-pastel-blue focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
              />
              <p className="mt-1 text-[11px] text-gray-400">{t('mfa.disable_code_hint')}</p>
            </div>
          </div>
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={busy}
              className="rounded-2xl bg-red-500 px-4 py-2.5 text-sm font-bold text-white hover:bg-red-600 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {busy ? t('mfa.disabling') : t('mfa.disable_confirm_btn')}
            </button>
            <button
              type="button"
              onClick={() => { setDisableOpen(false); setPassword(''); setDisableCode('') }}
              className="rounded-2xl border border-pastel-blue/30 px-4 py-2.5 text-sm font-bold text-gray-500 hover:bg-pastel-blue/10 dark:border-dream-border dark:text-gray-300 dark:hover:bg-dream-bg"
            >
              {t('common.cancel')}
            </button>
          </div>
        </form>
      )}

      {enabled && <RecoveryCodesSection />}

      <RecoveryCodesModal
        open={Boolean(issuedRecoveryCodes)}
        codes={issuedRecoveryCodes || []}
        onClose={() => setIssuedRecoveryCodes(null)}
      />
    </div>
  )
}
