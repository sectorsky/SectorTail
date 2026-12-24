'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shown while SectorTail is starting or cannot be reached. It checks again by itself, so there is nothing the
 *     reader has to do; details for a report are kept in a closed section.
 * JA: SectorTail の起動中や、つながらないときに表示する画面。自動で確認し直すため、利用者がすることはない。
 *     問い合わせに使う情報は、閉じた欄に入れておく。
 */
import { useState } from 'react'
import { Check, ChevronDown, Copy, RefreshCw, WifiOff } from 'lucide-react'
import toast from 'react-hot-toast'
import LanguageSelector from '@/components/LanguageSelector'
import ThemeToggle from '@/components/ThemeToggle'
import { useI18n } from '@/contexts/I18nContext'
import { appInfo } from '@/lib/appInfo'
import { copyTextSafe } from '@/lib/serverDetailFormat'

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

const KNOWN_PHASES = new Set(['starting', 'db_init', 'seeding', 'services_init', 'shutting_down', 'building_frontend', 'rebuilding_frontend', 'restarting', 'rolling_back'])

export default function SystemStatusScreen({ mode, phase = 'starting', diagnostic, retryCount = 0, elapsedSec = 0, checking = false, onRetryNow }: SystemStatusScreenProps) {
  const { t } = useI18n()
  const [copied, setCopied] = useState(false)
  const starting = mode === 'starting'
  const details = [
    `${appInfo.name} v${appInfo.version}`,
    diagnostic && t('system_status.diagnostic_label', { value: diagnostic }),
    t('system_status.elapsed_label', { seconds: elapsedSec }),
    t('system_status.retry_counter', { count: retryCount }),
  ].filter(Boolean) as string[]

  const copy = async () => {
    const report = [
      `${appInfo.name} v${appInfo.version}`,
      `url=${window.location.href}`,
      `mode=${mode}`,
      `phase=${phase}`,
      diagnostic && `diagnostic=${diagnostic}`,
      `elapsedSec=${elapsedSec}`,
      `retryCount=${retryCount}`,
      `timestamp=${new Date().toISOString()}`,
    ].filter(Boolean).join('\n')
    if (!(await copyTextSafe(report))) {
      toast.error(t('ui.copy_failed'))
      return
    }
    setCopied(true)
    window.setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className="relative flex min-h-screen items-center justify-center bg-gradient-light px-4 pb-6 pt-20 dark:bg-gradient-dark">
      <div className="absolute right-4 top-4 z-20 flex items-center gap-2">
        <ThemeToggle />
        <LanguageSelector />
      </div>
      <main className="card-puffy w-full max-w-md space-y-5 p-7 text-center sm:p-9">
        <div className="space-y-4">
          <span className="relative mx-auto block h-20 w-20">
            <img src={appInfo.logo} alt="" className="h-full w-full object-contain" />
            {!starting && (
              <span className="absolute -bottom-1.5 -right-2.5 flex h-9 w-9 items-center justify-center rounded-full bg-amber-100 text-amber-800 ring-4 ring-white dark:bg-amber-900 dark:text-amber-100 dark:ring-dream-surface">
                <WifiOff size={18} aria-hidden="true" />
              </span>
            )}
          </span>
          {starting && (
            <span aria-hidden="true" className="flex justify-center gap-2">
              {[1, 2, 3].map((dot) => <span key={dot} className={`loading-dot loading-dot--${dot} h-2.5 w-2.5 rounded-full bg-gradient-to-br from-pastel-blue to-pastel-pink`} />)}
            </span>
          )}
        </div>
        <div role="status" aria-live="polite" className="space-y-1.5">
          <h1 className="text-2xl font-black text-gray-800 dark:text-white">{t(starting ? 'system_status.starting_title' : 'system_status.offline_title')}</h1>
          <p className="text-sm text-gray-600 dark:text-gray-300">{t(starting ? 'system_status.starting_desc' : 'system_status.offline_desc')}</p>
          {starting && <p className="text-sm font-bold text-gray-800 dark:text-gray-100">{t(`system_status.phase_${KNOWN_PHASES.has(phase) ? phase : 'starting'}`)}</p>}
        </div>
        <button type="button" disabled={checking} onClick={onRetryNow} className="btn-puffy inline-flex min-h-12 items-center justify-center gap-2 px-6 text-base disabled:opacity-60">
          <RefreshCw size={18} aria-hidden="true" className={checking ? 'animate-spin' : undefined} /> {t(starting ? 'system_status.check_now_btn' : 'system_status.retry_now_btn')}
        </button>
        <details className="group rounded-2xl bg-pastel-blue/15 text-left dark:bg-dream-bg/60">
          <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-2 rounded-2xl px-4 text-sm font-bold text-gray-700 dark:text-gray-200">
            {t('system_status.details')} <ChevronDown size={17} aria-hidden="true" className="transition-transform group-open:rotate-180" />
          </summary>
          <div className="space-y-3 px-4 pb-4 text-sm text-gray-700 dark:text-gray-200">
            <ul className="space-y-0.5">{details.map((line) => <li key={line} className="break-words">{line}</li>)}</ul>
            <button type="button" onClick={() => void copy()} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
              {copied ? <Check size={16} aria-hidden="true" /> : <Copy size={16} aria-hidden="true" />} {t(copied ? 'ui.copied' : 'system_status.copy_diagnostics')}
            </button>
          </div>
        </details>
      </main>
    </div>
  )
}
