'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shared MFA QR code, copyable manual secret key, and collapsible otpauth URI box.
 * JA: ログイン時セットアップと個人セキュリティ画面で共有する MFA QR・秘密鍵コピー・URI 折りたたみボックス。
 */

import { useState } from 'react'
import { Check, ChevronDown, Copy } from 'lucide-react'
import toast from 'react-hot-toast'
import QrCode from '@/components/security/QrCode'

interface MfaQrSecretBoxProps {
  uri: string
  secret: string
  t: (key: string, params?: Record<string, string | number>) => string
  showScanHint?: boolean
}

/**
 * EN: Copy text to clipboard with textarea fallback when navigator.clipboard is unavailable on HTTP origins.
 * JA: HTTP 環境等で Clipboard API が利用できない場合に備えたテキストエリア経由のクリップボードコピー補助関数。
 */
export async function copySecretSafe(text: string): Promise<boolean> {
  try {
    if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
      return true
    }
  } catch {
    // EN: Fall back to textarea selection copy when clipboard permissions are denied.
    // JA: クリップボード API 権限が拒否された環境ではフォールバック方式へ切り替える。
  }
  try {
    if (typeof document === 'undefined') return false
    const ta = document.createElement('textarea')
    ta.value = text
    ta.setAttribute('readonly', 'true')
    ta.style.position = 'fixed'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    ta.select()
    const ok = document.execCommand('copy')
    document.body.removeChild(ta)
    return ok
  } catch {
    return false
  }
}

/**
 * EN: Render authenticator QR code alongside copyable setup key, expandable URI, and security guidance.
 * JA: 認証アプリ用 QR コード、ワンクリックコピー対応セットアップキー、折りたたみ URI、および保存注意書きを描画する。
 */
export default function MfaQrSecretBox({
  uri,
  secret,
  t,
  showScanHint = false,
}: MfaQrSecretBoxProps) {
  const [copiedSecret, setCopiedSecret] = useState(false)
  const [showOtpUri, setShowOtpUri] = useState(false)

  const handleCopySecret = async () => {
    if (!secret) return
    const ok = await copySecretSafe(secret)
    if (ok) {
      setCopiedSecret(true)
      toast.success(t('mfa.secret_copied'))
      window.setTimeout(() => setCopiedSecret(false), 1800)
    } else {
      toast.error(t('common.error'))
    }
  }

  return (
    <div className="space-y-3 rounded-2xl border border-pastel-blue/30 bg-pastel-blue/10 p-4 dark:border-dream-border dark:bg-dream-bg/60">
      <div className="space-y-1.5">
        <p className="text-xs font-bold text-gray-600 dark:text-gray-300">
          {t('mfa.setup_qr_label')}
        </p>
        <div className="flex justify-center py-1">
          <div className="rounded-2xl border border-pastel-blue/20 bg-white p-2 shadow-sm">
            <QrCode value={uri} size={172} />
          </div>
        </div>
      </div>

      <div className="space-y-1.5">
        <p className="text-xs font-bold text-gray-600 dark:text-gray-300">
          {t('mfa.setup_secret_label')}
        </p>
        <div className="flex items-center justify-between gap-2 rounded-xl border border-pastel-blue/30 bg-white/90 px-3 py-2 shadow-xs dark:border-dream-border dark:bg-dream-surface/90">
          <p className="break-all select-all font-mono text-xs sm:text-sm font-black tracking-widest text-gray-800 dark:text-white">
            {secret}
          </p>
          <button
            type="button"
            onClick={() => void handleCopySecret()}
            aria-label={t('mfa.copy_secret')}
            className="inline-flex flex-shrink-0 items-center gap-1 rounded-lg border border-pastel-blue/40 bg-white/80 px-2.5 py-1 text-[11px] font-bold text-gray-600 transition-colors hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200 dark:hover:bg-dream-border/40"
          >
            {copiedSecret ? <Check size={12} className="text-emerald-500" /> : <Copy size={12} />}
            <span>{copiedSecret ? t('common.copied') : t('mfa.copy_secret')}</span>
          </button>
        </div>
      </div>

      <div>
        <button
          type="button"
          onClick={() => setShowOtpUri((prev) => !prev)}
          className="inline-flex items-center gap-1 text-[11px] font-bold text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-200"
        >
          <span>{t('mfa.show_otpauth_uri')}</span>
          <ChevronDown size={12} className={`transition-transform ${showOtpUri ? 'rotate-180' : ''}`} />
        </button>
        {showOtpUri && (
          <p className="mt-1.5 break-all select-all rounded-lg border border-pastel-blue/20 bg-white/70 p-2 font-mono text-[10px] text-gray-500 dark:border-dream-border dark:bg-dream-surface/70 dark:text-gray-400">
            {uri}
          </p>
        )}
      </div>

      {showScanHint && (
        <p className="text-[11px] text-gray-500 dark:text-gray-400">{t('mfa.setup_scan_hint')}</p>
      )}
      <p className="text-[11px] font-bold text-amber-600 dark:text-dream-neon-yellow">{t('mfa.save_hint')}</p>
    </div>
  )
}
