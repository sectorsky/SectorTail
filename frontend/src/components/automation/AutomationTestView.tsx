'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Side-effect-free automation simulator, shared by the global and per-server test pages.
 * JA: 副作用のないオートメーション検証画面。全体とサーバー別のテストページで共用する。
 */

import { ChevronLeft } from 'lucide-react'
import Link from 'next/link'
import { useSearchParams } from 'next/navigation'
import { useCallback } from 'react'
import toast from 'react-hot-toast'

import AutomationDryRunSimulator from '@/components/automation/AutomationDryRunSimulator'
import AutomationDryRunTracePanel from '@/components/automation/AutomationDryRunTracePanel'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { useAutomationDryRun } from '@/hooks/useAutomationDryRun'
import { extractErrorMessage } from '@/lib/utils'

export default function AutomationTestView({ serverId, groupId, backHref }: { serverId?: string; groupId?: string; backHref: string }) {
  const { t } = useI18n()
  const searchParams = useSearchParams()
  const onLoadError = useCallback(() => { toast.error(t('automation.load_error')) }, [t])
  const onRunError = useCallback(
    (err: unknown) => { toast.error(extractErrorMessage(err, t('automation.test_console.run_failed'), t)) },
    [t],
  )
  const sim = useAutomationDryRun({ serverId, groupId, initialProfileId: searchParams.get('profileId'), onLoadError, onRunError })

  return (
    <div className="space-y-6">
      <header className="space-y-2">
        <Link href={backHref} className="inline-flex min-h-11 items-center gap-1.5 text-sm font-bold text-blue-600 hover:underline dark:text-dream-neon-blue">
          <ChevronLeft size={18} aria-hidden="true" /> {t('automation.test_console.back_to_automation')}
        </Link>
        <h2 className="text-xl font-extrabold text-gray-800 dark:text-white">
          {t('automation.test_console.page_title')}
          {!serverId && !groupId && t('automation.scope_global')}
        </h2>
        <p className="text-sm text-gray-600 dark:text-gray-300">{t('automation.test_console.page_title_tip')}</p>
      </header>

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
