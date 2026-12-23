'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Side-effect-free automation simulator, shared by the global and per-server test pages.
 * JA: 副作用のないオートメーション検証画面。全体とサーバー別のテストページで共用する。
 */

import { ChevronLeft, FlaskConical } from 'lucide-react'
import Link from 'next/link'
import { useSearchParams } from 'next/navigation'
import { useCallback } from 'react'
import toast from 'react-hot-toast'

import AutomationDryRunSimulator from '@/components/automation/AutomationDryRunSimulator'
import AutomationDryRunTracePanel from '@/components/automation/AutomationDryRunTracePanel'
import LoadingSpinner from '@/components/LoadingSpinner'
import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import { useAutomationDryRun } from '@/hooks/useAutomationDryRun'
import { extractErrorMessage } from '@/lib/utils'

export default function AutomationTestView({ serverId, backHref }: { serverId?: string; backHref: string }) {
  const { t } = useI18n()
  const searchParams = useSearchParams()
  const onLoadError = useCallback(() => { toast.error(t('automation.load_error')) }, [t])
  const onRunError = useCallback(
    (err: unknown) => { toast.error(extractErrorMessage(err, t('automation.test_console.run_failed'), t)) },
    [t],
  )
  const sim = useAutomationDryRun({ serverId, initialProfileId: searchParams.get('profileId'), onLoadError, onRunError })

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <FlaskConical size={22} className="text-violet-500 dark:text-violet-300" />
          <h2 className="font-black text-gray-800 dark:text-white">
            {t('automation.test_console.page_title')}
            {!serverId && <span className="ml-1.5 text-sm text-gray-400">{t('automation.scope_global')}</span>}
          </h2>
          <Tooltip text={t('automation.test_console.page_title_tip')} ariaLabel={t('automation.test_console.page_title')} />
        </div>
        <Link
          href={backHref}
          className="inline-flex items-center gap-1.5 rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2 text-xs font-bold text-gray-700 shadow-btn transition hover:-translate-y-0.5 hover:bg-pastel-blue/10 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200 dark:hover:bg-dream-bg"
        >
          <ChevronLeft size={14} className="text-blue-400" />
          {t('automation.test_console.back_to_automation')}
        </Link>
      </div>

      {sim.loading ? (
        <LoadingSpinner className="py-12" />
      ) : (
        <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-12">
          <div className="min-w-0 xl:sticky xl:top-20 xl:col-span-5">
            <AutomationDryRunSimulator sim={sim} />
          </div>
          <div className="min-w-0 xl:col-span-7">
            <AutomationDryRunTracePanel trace={sim.traceResult} />
          </div>
        </div>
      )}
    </div>
  )
}
