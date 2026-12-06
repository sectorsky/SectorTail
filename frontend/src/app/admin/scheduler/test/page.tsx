'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Standalone global scheduler dry-run simulator page (/admin/scheduler/test) isolated from production runs.
 * JA: 本番スケジューラーから機能分離された全体向けドライラン・テスト／シミュレーター画面 (/admin/scheduler/test)。
 */

import { Suspense, useCallback } from 'react'
import Link from 'next/link'
import { useSearchParams } from 'next/navigation'
import { ChevronLeft, FlaskConical } from 'lucide-react'
import toast from 'react-hot-toast'

import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import Tooltip from '@/components/Tooltip'
import SchedulerDryRunSimulator from '@/components/scheduler/SchedulerDryRunSimulator'
import SchedulerDryRunTracePanel from '@/components/scheduler/SchedulerDryRunTracePanel'
import { useI18n } from '@/contexts/I18nContext'
import { useSchedulerDryRun } from '@/hooks/useSchedulerDryRun'
import { extractErrorMessage } from '@/lib/utils'

function AdminSchedulerTestContent() {
  const { t } = useI18n()
  const searchParams = useSearchParams()
  const initialProfileId = searchParams.get('profileId')

  const handleLoadError = useCallback(() => {
    toast.error(t('scheduler.load_error'))
  }, [t])

  const handleRunError = useCallback(
    (err: unknown) => {
      toast.error(extractErrorMessage(err, t('scheduler.test_console.run_failed'), t))
    },
    [t],
  )

  const sim = useSchedulerDryRun({
    initialProfileId,
    onLoadError: handleLoadError,
    onRunError: handleRunError,
  })

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <FlaskConical size={22} className="text-violet-500 dark:text-violet-300" />
          <h2 className="font-black text-gray-800 dark:text-white">
            {t('scheduler.test_console.page_title')} <span className="text-sm text-gray-400">{t('scheduler.scope_global')}</span>
          </h2>
          <Tooltip text={t('scheduler.test_console.page_title_tip')} ariaLabel={t('scheduler.test_console.page_title')} />
        </div>
        <Link
          href="/admin/scheduler"
          className="inline-flex items-center gap-1.5 rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2 text-xs font-bold text-gray-700 shadow-btn transition hover:-translate-y-0.5 hover:bg-pastel-blue/10 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200 dark:hover:bg-dream-bg"
        >
          <ChevronLeft size={14} className="text-blue-400" />
          {t('scheduler.test_console.back_to_scheduler')}
        </Link>
      </div>

      {sim.loading ? (
        <LoadingSpinner className="py-12" />
      ) : (
        <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-12">
          <div className="min-w-0 xl:sticky xl:top-20 xl:col-span-5">
            <SchedulerDryRunSimulator
              profiles={sim.profiles}
              selectedProfileId={sim.selectedProfileId}
              onSelectProfileId={sim.setSelectedProfileId}
              selectedProfile={sim.selectedProfile}
              bypassConditions={sim.bypassConditions}
              onChangeBypassConditions={sim.setBypassConditions}
              mockServerStatus={sim.mockServerStatus}
              onChangeMockServerStatus={sim.setMockServerStatus}
              mockPlayerCount={sim.mockPlayerCount}
              onChangeMockPlayerCount={sim.setMockPlayerCount}
              mockTps={sim.mockTps}
              onChangeMockTps={sim.setMockTps}
              mockMaintenanceMode={sim.mockMaintenanceMode}
              onChangeMockMaintenanceMode={sim.setMockMaintenanceMode}
              simulatedNow={sim.simulatedNow}
              onChangeSimulatedNow={sim.setSimulatedNow}
              mockEvents={sim.mockEvents}
              onToggleMockEvent={sim.toggleMockEvent}
              onReset={sim.resetOverrides}
              onRun={sim.executeDryRun}
              running={sim.running}
            />
          </div>
          <div className="min-w-0 xl:col-span-7">
            <SchedulerDryRunTracePanel trace={sim.traceResult} />
          </div>
        </div>
      )}
    </div>
  )
}

/**
 * EN: Global scheduler standalone dry-run test page component.
 * JA: 全体スケジューラー独立ドライランテストページコンポーネント。
 */
export default function AdminSchedulerTestPage() {
  const { t } = useI18n()

  return (
    <AppLayout requiredPermission="menu.scheduler.read" title={t('scheduler.test_console.page_title')} maxWidth="standard">
      <Suspense fallback={<LoadingSpinner className="py-12" />}>
        <AdminSchedulerTestContent />
      </Suspense>
    </AppLayout>
  )
}
