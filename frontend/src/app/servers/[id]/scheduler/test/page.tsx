'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Standalone per-server scheduler dry-run simulator page (/servers/[id]/scheduler/test) isolated from production runs.
 * JA: 本番スケジューラーから機能分離されたサーバー単位のドライラン・シミュレーター画面 (/servers/[id]/scheduler/test)。
 */

import { Suspense, useCallback } from 'react'
import Link from 'next/link'
import { useParams, useSearchParams } from 'next/navigation'
import { ChevronLeft, FlaskConical } from 'lucide-react'
import toast from 'react-hot-toast'

import BackButton from '@/components/BackButton'
import LoadingSpinner from '@/components/LoadingSpinner'
import Tooltip from '@/components/Tooltip'
import AppLayout from '@/components/layout/AppLayout'
import SchedulerDryRunSimulator from '@/components/scheduler/SchedulerDryRunSimulator'
import SchedulerDryRunTracePanel from '@/components/scheduler/SchedulerDryRunTracePanel'
import { useI18n } from '@/contexts/I18nContext'
import { useSchedulerDryRun } from '@/hooks/useSchedulerDryRun'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'
import { extractErrorMessage } from '@/lib/utils'

function ServerSchedulerTestContent({ serverId }: { serverId: string }) {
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
    serverId,
    initialProfileId,
    onLoadError: handleLoadError,
    onRunError: handleRunError,
  })

  return (
    <div className="space-y-6">
      <BackButton serverId={serverId} />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <FlaskConical size={22} className="text-violet-500 dark:text-violet-300" />
          <h2 className="font-black text-gray-800 dark:text-white">{t('scheduler.test_console.page_title')}</h2>
          <Tooltip text={t('scheduler.test_console.page_title_tip')} ariaLabel={t('scheduler.test_console.page_title')} />
        </div>
        <Link
          href={`/servers/${serverId}/scheduler`}
          className="inline-flex items-center gap-1.5 rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2 text-xs font-bold text-gray-700 shadow-btn transition hover:-translate-y-0.5 hover:bg-pastel-blue/10 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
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
 * EN: Per-server scheduler standalone dry-run test page component.
 * JA: サーバー個別スケジューラー独立ドライランテストページコンポーネント。
 */
export default function ServerSchedulerTestPage() {
  const params = useParams()
  const serverId = params.id as string
  const { title: pageTitle } = useServerPageTitle(serverId, 'scheduler.test_console.page_title')

  return (
    <AppLayout requiredPermission="server.scheduler.read" title={pageTitle} maxWidth="standard">
      <Suspense fallback={<LoadingSpinner className="py-12" />}>
        <ServerSchedulerTestContent serverId={serverId} />
      </Suspense>
    </AppLayout>
  )
}
