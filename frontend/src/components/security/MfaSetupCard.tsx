'use client'
/**
 * [今回追加] MFA (TOTP) 設定カード。
 *
 * セキュリティ設定ページ (/admin/security) で使用する。
 * ・未設定: 「MFA を設定する」→ シークレット / otpauth URI 表示 → コード検証で有効化。
 * ・有効:   パスワード本人確認付きで無効化できる。
 * [今回改修]
 *   ・管理者の初回ログイン必須登録は廃止され、ユーザーごとの運用区分
 *     (mfa_policy: required / optional / disabled) に基づいて表示を制御する。
 *   ・運用区分「必須」のユーザーは自分では無効化 / セルフ再セットアップできない
 *     (ログイン時の強制フローのみ。バックエンドでも拒否される)。
 *   ・一般ユーザー本人による MFA 設定はパスワード変更画面からのみ行う (6.1)。
 * ・全ての文言は i18n キー (mfa.*) 経由 (ja_JP / en_US 対応)。
 */
import { useState } from 'react'
import { KeyRound, ShieldCheck, ShieldOff } from 'lucide-react'
import toast from 'react-hot-toast'

import { securityApi } from '@/lib/api'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'
// [今回追加] ② MFA セットアップ用 QR コード表示コンポーネント
import QrCode from '@/components/security/QrCode'

export default function MfaSetupCard() {
  const { t } = useI18n()
  const { user, setUser, refreshUser } = useAuth()
  const [setup, setSetup] = useState<{ secret: string; uri: string } | null>(null)
  const [code, setCode] = useState('')
  const [busy, setBusy] = useState(false)
  const [disableOpen, setDisableOpen] = useState(false)
  const [password, setPassword] = useState('')
  // [今回追加] 「次回から表示しない」の再設定用 (セキュリティ設定画面)。
  const [dismissBusy, setDismissBusy] = useState(false)

  if (!user) return null
  const enabled = !!user.mfa_enabled
  // [今回改修] required は「運用区分が必須かつ未設定」(旧: 未設定の admin)。
  const required = !!user.mfa_required
  const policy = user.mfa_policy || 'optional'
  // [今回追加] ログイン時の MFA 案内を表示しない選択の現在値。
  const dismissed = !!user.mfa_setup_dismissed

  // [今回追加] 「次回から表示しない」の設定 / 解除 (セキュリティ設定画面)。
  // ログイン画面のチェックで非表示にした案内をここから再度表示できる。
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
      await securityApi.mfaConfirm(code)
      toast.success(t('mfa.enable_success'))
      setSetup(null)
      setCode('')
      // /me を再取得せずとも即座にバッジを更新し、バックグラウンドで正規値を反映する
      setUser({ ...user, mfa_enabled: true, mfa_required: false })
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
      await securityApi.mfaDisable(password)
      toast.success(t('mfa.disable_success'))
      setDisableOpen(false)
      setPassword('')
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
      {/* [今回追加] 運用区分 (必須 / 任意 / 不要) の表示 */}
      <p className="mb-4 text-[11px] font-bold text-gray-400">
        {t('mfa.policy')}: {t(`mfa.policy_${policy}`)}
      </p>

      {/* [今回追加] ログイン時の MFA 案内の再表示制御。
          ログイン画面の「次回から表示しない」をここから解除 (再表示) できる。 */}
      <label className="mb-4 flex cursor-pointer items-center gap-2 rounded-xl border border-pastel-blue/30 px-3 py-2 text-xs font-bold text-gray-500 hover:bg-pastel-blue/10 dark:border-dream-border dark:text-gray-300">
        <input
          type="checkbox"
          checked={dismissed}
          disabled={dismissBusy}
          onChange={(e) => toggleDismissed(e.target.checked)}
          className="h-4 w-4 accent-pastel-blue"
        />
        {t('mfa.setup_dismissed_label')}
      </label>
      <p className="mb-4 -mt-3 text-[11px] text-gray-400">{t('mfa.setup_dismissed_hint')}</p>

      {/* [今回追加] 運用区分「必須」かつ未設定: セルフセットアップは不可。
          ログイン時の強制フローで登録する旨を案内する。 */}
      {!enabled && policy === 'required' && (
        <p className="text-xs font-bold text-amber-500">{t('mfa.required_login_notice')}</p>
      )}

      {!enabled && !setup && policy !== 'required' && (
        <button
          onClick={startSetup}
          disabled={busy}
          className="btn-puffy flex items-center gap-2 rounded-2xl px-4 py-2.5 text-sm font-bold text-gray-700 disabled:opacity-60"
        >
          <ShieldCheck size={16} />
          {busy ? t('mfa.setting_up') : t('mfa.setup_btn')}
        </button>
      )}

      {!enabled && setup && (
        <form onSubmit={confirm} className="space-y-4">
          <div className="space-y-2 rounded-2xl bg-pastel-blue/10 p-4 dark:bg-dream-surface">
            {/* [今回追加] ② セットアップキー (手動入力) に加えて QR コードを表示する */}
            <p className="text-xs font-bold text-gray-500 dark:text-gray-300">{t('mfa.setup_qr_label')}</p>
            <div className="flex justify-center py-1">
              <QrCode value={setup.uri} />
            </div>
            <p className="text-xs font-bold text-gray-500 dark:text-gray-300">{t('mfa.setup_secret_label')}</p>
            <p className="break-all font-mono text-sm font-black tracking-widest text-gray-800 dark:text-white">
              {setup.secret}
            </p>
            <p className="text-xs font-bold text-gray-500 dark:text-gray-300">{t('mfa.setup_uri_label')}</p>
            <p className="break-all font-mono text-[10px] text-gray-400">{setup.uri}</p>
            <p className="text-[11px] text-gray-400">{t('mfa.setup_scan_hint')}</p>
            <p className="text-[11px] font-bold text-amber-500">{t('mfa.save_hint')}</p>
          </div>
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
              className="w-full rounded-2xl border-2 border-pastel-blue/50 bg-white/80 px-4 py-2.5 text-center text-lg font-semibold tracking-[0.4em] focus:border-pastel-blue focus:outline-none dark:border-dream-surface dark:text-white"
            />
          </div>
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={busy}
              className="btn-puffy rounded-2xl px-4 py-2.5 text-sm font-bold text-gray-700 disabled:opacity-60"
            >
              {busy ? t('mfa.confirming') : t('mfa.confirm_btn')}
            </button>
            <button
              type="button"
              onClick={() => { setSetup(null); setCode('') }}
              className="rounded-2xl px-4 py-2.5 text-sm font-bold text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-bg"
            >
              {t('common.cancel')}
            </button>
          </div>
        </form>
      )}

      {/* [今回追加] 運用区分「必須」はセルフ無効化不可 (5.2) */}
      {enabled && policy === 'required' && (
        <p className="text-xs font-bold text-amber-500">{t('mfa.policy_required_cannot_disable')}</p>
      )}

      {enabled && !disableOpen && policy !== 'required' && (
        <button
          onClick={() => { setDisableOpen(true); setPassword('') }}
          className="flex items-center gap-2 rounded-2xl border-2 border-red-200 px-4 py-2.5 text-sm font-bold text-red-500 hover:bg-red-50 dark:border-red-900/40 dark:hover:bg-red-900/20"
        >
          <ShieldOff size={16} />
          {t('mfa.disable_btn')}
        </button>
      )}

      {enabled && disableOpen && (
        <form onSubmit={disable} className="space-y-3">
          <p className="text-xs font-bold text-gray-500 dark:text-gray-300">{t('mfa.disable_section')}</p>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            autoComplete="current-password"
            placeholder={t('mfa.disable_password_label')}
            className="w-full rounded-2xl border-2 border-pastel-blue/50 bg-white/80 px-4 py-2.5 font-semibold focus:border-pastel-blue focus:outline-none dark:border-dream-surface dark:text-white"
          />
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={busy}
              className="rounded-2xl bg-red-500 px-4 py-2.5 text-sm font-bold text-white hover:bg-red-600 disabled:opacity-60"
            >
              {busy ? t('mfa.disabling') : t('mfa.disable_confirm_btn')}
            </button>
            <button
              type="button"
              onClick={() => { setDisableOpen(false); setPassword('') }}
              className="rounded-2xl px-4 py-2.5 text-sm font-bold text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-bg"
            >
              {t('common.cancel')}
            </button>
          </div>
        </form>
      )}
    </div>
  )
}
