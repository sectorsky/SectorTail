'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: MFA recovery code status and regeneration panel for personal security management.
 * JA: 個人セキュリティ管理における MFA リカバリーコードの残数確認・再発行パネル。
 */

import { useCallback, useEffect, useState } from 'react'
import { RefreshCw, ShieldCheck } from 'lucide-react'
import toast from 'react-hot-toast'

import RecoveryCodesModal from '@/components/security/RecoveryCodesModal'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { securityApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

export default function RecoveryCodesSection() {
  const { t } = useI18n()
  const { user, refreshUser } = useAuth()
  const [remaining, setRemaining] = useState<number>(
    typeof user?.mfa_recovery_codes_remaining === 'number'
      ? user.mfa_recovery_codes_remaining
      : 0,
  )
  const [regenOpen, setRegenOpen] = useState(false)
  const [password, setPassword] = useState('')
  const [totpCode, setTotpCode] = useState('')
  const [busy, setBusy] = useState(false)
  const [issuedCodes, setIssuedCodes] = useState<string[] | null>(null)

  const fetchStatus = useCallback(async () => {
    try {
      const res = await securityApi.recoveryCodesStatus()
      if (typeof res.data?.remaining === 'number') {
        setRemaining(res.data.remaining)
      }
    } catch {
      /* noop */
    }
  }, [])

  useEffect(() => {
    if (user?.mfa_enabled) {
      void fetchStatus()
    }
  }, [user?.mfa_enabled, fetchStatus])

  if (!user?.mfa_enabled) return null

  const submitRegenerate = async (e: React.FormEvent) => {
    e.preventDefault()
    if (busy || !password) return
    setBusy(true)
    try {
      const res = await securityApi.regenerateRecoveryCodes(password, totpCode.trim() || undefined)
      const codes = Array.isArray(res.data?.recovery_codes) ? res.data.recovery_codes : []
      if (typeof res.data?.remaining === 'number') {
        setRemaining(res.data.remaining)
      }
      setIssuedCodes(codes)
      setRegenOpen(false)
      setPassword('')
      setTotpCode('')
      toast.success(t('mfa.recovery_regenerated'))
      void refreshUser()
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('mfa.recovery_regenerate_error'), t))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mt-4 space-y-3 rounded-2xl border border-pastel-blue/30 bg-pastel-blue/10 p-4 dark:border-dream-border dark:bg-dream-surface">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ShieldCheck size={16} className="text-pastel-blue" />
          <span className="text-sm font-black text-gray-800 dark:text-white">
            {t('mfa.recovery_title')}
          </span>
        </div>
        <span
          className={`rounded-full px-2.5 py-0.5 text-xs font-black ${
            remaining > 2
              ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300'
              : 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300'
          }`}
        >
          {t('mfa.recovery_remaining', { count: remaining })}
        </span>
      </div>

      <p className="text-xs leading-relaxed text-gray-500 dark:text-gray-400">
        {t('mfa.recovery_desc')}
      </p>

      {!regenOpen ? (
        <button
          type="button"
          onClick={() => {
            setRegenOpen(true)
            setPassword('')
            setTotpCode('')
          }}
          className="inline-flex items-center gap-1.5 rounded-2xl border-2 border-pastel-blue/40 bg-white/80 px-3.5 py-2 text-xs font-bold text-gray-700 transition-colors hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200"
        >
          <RefreshCw size={13} />
          {t('mfa.recovery_regenerate_btn')}
        </button>
      ) : (
        <form onSubmit={submitRegenerate} className="space-y-3 pt-1">
          <p className="text-[11px] font-bold text-amber-600 dark:text-amber-300">
            {t('mfa.recovery_regenerate_warn')}
          </p>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            autoComplete="current-password"
            placeholder={t('mfa.disable_password_label')}
            className="w-full rounded-2xl border-2 border-pastel-blue/40 bg-white/90 px-4 py-2 text-sm font-semibold text-gray-800 focus:border-pastel-blue focus:outline-none dark:border-dream-border dark:bg-dream-bg dark:text-white"
          />
          <input
            type="text"
            value={totpCode}
            onChange={(e) => setTotpCode(e.target.value)}
            required
            autoComplete="one-time-code"
            placeholder={t('mfa.recovery_verify_placeholder')}
            className="w-full rounded-2xl border-2 border-pastel-blue/40 bg-white/90 px-4 py-2 font-mono text-sm font-semibold text-gray-800 focus:border-pastel-blue focus:outline-none dark:border-dream-border dark:bg-dream-bg dark:text-white"
          />
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={busy || !password || !totpCode}
              className="btn-puffy rounded-2xl px-4 py-2 text-xs font-black text-gray-700 disabled:opacity-50 dark:text-gray-900"
            >
              {busy ? t('common.saving') : t('mfa.recovery_regenerate_confirm')}
            </button>
            <button
              type="button"
              onClick={() => {
                setRegenOpen(false)
                setPassword('')
                setTotpCode('')
              }}
              className="rounded-2xl px-3 py-2 text-xs font-bold text-gray-500 hover:bg-pastel-blue/15 dark:text-gray-300"
            >
              {t('common.cancel')}
            </button>
          </div>
        </form>
      )}

      <RecoveryCodesModal
        open={Boolean(issuedCodes)}
        codes={issuedCodes || []}
        onClose={() => setIssuedCodes(null)}
      />
    </div>
  )
}
