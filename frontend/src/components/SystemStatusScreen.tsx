'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unified Yumekawa pastel status screen for startup health checks and server-offline / 502 recovery.
 * JA: 起動時ヘルスチェック待機中およびサーバー停止 (502 等) 時に共通利用するパステル調ステータス画面。
 */
import { useState } from 'react'
import { motion } from 'framer-motion'
import { Check, Copy, RefreshCw, ShieldCheck } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { appInfo } from '@/lib/appInfo'
import { YumekawaBadge, YumekawaIcon } from '@/components/icons/YumekawaIcon'
import { PuffySpinnerVisual } from '@/components/LoadingSpinner'
import ThemeToggle from '@/components/ThemeToggle'
import LanguageSelector from '@/components/LanguageSelector'

export type SystemStatusMode = 'starting' | 'offline'

export interface SystemStatusScreenProps {
  mode: SystemStatusMode
  phase?: string
  diagnostic?: string
  retryCount?: number
  elapsedSec?: number
  checking?: boolean
  onRetryNow: () => void
}

const KNOWN_PHASES = new Set([
  'starting',
  'db_init',
  'seeding',
  'services_init',
  'shutting_down',
  'building_frontend',
  'rebuilding_frontend',
  'restarting',
  'rolling_back',
])

async function copyDiagnosticsText(text: string): Promise<boolean> {
  try {
    if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
      return true
    }
  } catch {
    // EN: Fall back to textarea selection on non-HTTPS origins. JA: HTTP 環境向けフォールバックコピー。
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
 * EN: Render the pastel startup waiting or offline recovery overlay with auto-poll, diagnostics copy, and retry controls.
 * JA: 自動復帰ポーリング状況、診断情報コピー、および手動再試行ボタンを備えた起動中/オフライン専用画面を描画。
 */
export default function SystemStatusScreen({
  mode,
  phase = 'starting',
  diagnostic,
  retryCount = 0,
  elapsedSec = 0,
  checking = false,
  onRetryNow,
}: SystemStatusScreenProps) {
  const { t } = useI18n()
  const [copiedDiag, setCopiedDiag] = useState(false)
  const isStarting = mode === 'starting'

  const phaseKey = KNOWN_PHASES.has(phase) ? `system_status.phase_${phase}` : 'system_status.phase_starting'
  const badgeText = isStarting ? t('system_status.starting_badge') : t('system_status.offline_badge')
  const titleText = isStarting ? t('system_status.starting_title') : t('system_status.offline_title')
  const descText = isStarting ? t('system_status.starting_desc') : t('system_status.offline_desc')
  const buttonText = isStarting ? t('system_status.check_now_btn') : t('system_status.retry_now_btn')

  const handleCopyDiag = async () => {
    const payload = [
      `${appInfo.name} v${appInfo.version}`,
      `url=${typeof window !== 'undefined' ? window.location.href : ''}`,
      `mode=${mode}`,
      `phase=${phase}`,
      diagnostic ? `diagnostic=${diagnostic}` : null,
      `elapsedSec=${elapsedSec}`,
      `retryCount=${retryCount}`,
      `timestamp=${new Date().toISOString()}`,
    ]
      .filter(Boolean)
      .join('\n')
    const ok = await copyDiagnosticsText(payload)
    if (ok) {
      setCopiedDiag(true)
      toast.success(t('system_status.diagnostics_copied'))
      window.setTimeout(() => setCopiedDiag(false), 1800)
    } else {
      toast.error(t('common.error'))
    }
  }

  return (
    <div
      role="status"
      aria-live="polite"
      className="relative flex min-h-screen select-none items-center justify-center overflow-hidden bg-gradient-light px-4 pt-16 pb-6 dark:bg-gradient-dark sm:p-6"
    >
      <div className="absolute right-4 top-4 z-20 flex items-center gap-2">
        <ThemeToggle />
        <LanguageSelector />
      </div>

      <div className="absolute top-16 left-12 w-64 h-64 bg-pastel-pink/35 dark:bg-dream-neon-pink/15 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute bottom-16 right-12 w-72 h-72 bg-pastel-blue/35 dark:bg-dream-neon-blue/15 rounded-full blur-3xl pointer-events-none" />

      <motion.div
        initial={{ opacity: 0, scale: 0.95, y: 18 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        transition={{ type: 'spring', damping: 26, stiffness: 300 }}
        className="relative z-10 w-full max-w-lg"
      >
        <div className="card-puffy p-8 sm:p-10 text-center">
          <div className="flex items-center justify-center gap-4 mb-5">
            <YumekawaBadge tone={isStarting ? 'blue' : 'pink'} className="p-3.5 rounded-2xl">
              <YumekawaIcon name={isStarting ? 'rocket' : 'antenna'} tone={isStarting ? 'blue' : 'pink'} size={32} />
            </YumekawaBadge>
            {(isStarting || checking) && <PuffySpinnerVisual sizeClass="w-11 h-11" />}
          </div>

          <span
            className={[
              'inline-flex items-center gap-1.5 px-3.5 py-1 rounded-full text-xs font-black border mb-3',
              isStarting
                ? 'bg-pastel-blue/25 border-pastel-blue/50 text-blue-700 dark:bg-dream-neon-blue/15 dark:border-dream-neon-blue/40 dark:text-dream-neon-blue'
                : 'bg-pastel-pink/25 border-pastel-pink/50 text-pink-700 dark:bg-dream-neon-pink/15 dark:border-dream-neon-pink/40 dark:text-dream-neon-pink',
            ].join(' ')}
          >
            <YumekawaIcon name={isStarting ? 'sparkle' : 'warning'} tone={isStarting ? 'blue' : 'pink'} size={14} />
            {badgeText} ({appInfo.name} v{appInfo.version})
          </span>

          <h1 className="text-2xl sm:text-3xl font-black text-gray-800 dark:text-white mb-2.5">{titleText}</h1>
          <p className="text-sm font-semibold text-gray-600 dark:text-gray-300 leading-relaxed mb-6">{descText}</p>

          <div className="select-text rounded-2xl border border-pastel-blue/40 bg-white/75 dark:border-dream-border dark:bg-dream-surface/75 p-4 text-left space-y-2 mb-5">
            <div className="flex items-center justify-between gap-2 text-xs font-bold text-gray-700 dark:text-gray-200">
              <span className="flex items-center gap-1.5">
                <span>
                  {checking
                    ? t('system_status.checking_now')
                    : isStarting
                      ? t(phaseKey)
                      : t('system_status.auto_polling')}
                </span>
                <span className="inline-flex text-pastel-pink font-black" aria-hidden="true">
                  <span className="loading-dot loading-dot--1">.</span>
                  <span className="loading-dot loading-dot--2">.</span>
                  <span className="loading-dot loading-dot--3">.</span>
                </span>
              </span>
              <button
                type="button"
                onClick={() => void handleCopyDiag()}
                className="inline-flex select-none items-center gap-1 rounded-lg border border-pastel-blue/40 px-2 py-1 text-[11px] font-bold text-gray-500 hover:bg-pastel-blue/15 dark:border-dream-border dark:text-gray-300 dark:hover:bg-dream-bg/60"
              >
                {copiedDiag ? <Check size={12} className="text-emerald-500" /> : <Copy size={12} />}
                <span>{copiedDiag ? t('common.copied') : t('system_status.copy_diagnostics')}</span>
              </button>
            </div>

            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] font-semibold text-gray-500 dark:text-gray-400">
              {diagnostic && (
                <span>
                  {t('system_status.diagnostic_label')}: <code className="font-mono select-all">{diagnostic}</code>
                </span>
              )}
              {elapsedSec > 0 && <span>{t('system_status.elapsed_label', { seconds: elapsedSec })}</span>}
              {retryCount > 0 && <span>{t('system_status.retry_counter', { count: retryCount })}</span>}
            </div>
          </div>

          <div className="flex items-center justify-center gap-1.5 text-xs font-semibold text-gray-500 dark:text-gray-400 mb-6">
            <ShieldCheck size={14} className="text-emerald-500 dark:text-dream-neon-green flex-shrink-0" />
            <span>{t('system_status.session_preserved_hint')}</span>
          </div>

          <motion.button
            type="button"
            disabled={checking}
            whileHover={{ scale: checking ? 1 : 1.02 }}
            whileTap={{ scale: checking ? 1 : 0.98 }}
            onClick={onRetryNow}
            className={[
              'w-full inline-flex items-center justify-center gap-2 py-3.5 text-base font-black text-gray-800 rounded-2xl disabled:opacity-60',
              isStarting ? 'btn-puffy' : 'btn-puffy btn-puffy-pink',
            ].join(' ')}
          >
            {checking ? <PuffySpinnerVisual sizeClass="w-4 h-4" /> : <RefreshCw size={17} />}
            <span>{buttonText}</span>
          </motion.button>
        </div>
      </motion.div>
    </div>
  )
}
