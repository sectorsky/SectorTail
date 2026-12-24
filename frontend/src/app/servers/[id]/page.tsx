'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server overview page (/servers/[id]) showing what needs attention, current figures, and recent backups.
 * JA: 対応が必要なこと、現在の状態、最近のバックアップを表示するサーバーの「ようす」画面 (/servers/[id])。
 */
import { useParams } from 'next/navigation'
import { AnimatePresence } from 'framer-motion'
import LoadingSpinner from '@/components/LoadingSpinner'
import RestoreModal from '@/components/backup/RestoreModal'
import AppLayout from '@/components/layout/AppLayout'
import ReportButton from '@/components/metrics/ReportButton'
import ServerBackupQuickPanel from '@/components/server/ServerBackupQuickPanel'
import ServerMetricsPanel from '@/components/server/ServerMetricsPanel'
import AdvancedTelemetryAccordion from '@/components/server/detail/AdvancedTelemetryAccordion'
import ServerCrashCard from '@/components/server/detail/ServerCrashCard'
import ServerDetailNotices from '@/components/server/detail/ServerDetailNotices'
import ServerSummaryCard from '@/components/server/detail/ServerSummaryCard'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useServerDetail } from '@/hooks/useServerDetail'
import { serverApi } from '@/lib/api'
import { PERM } from '@/lib/permissions'

/**
 * EN: Renders crash and setup notices first, then the summary, metrics, and backups.
 * JA: クラッシュと準備の案内を先頭に置き、概要・指標・バックアップを続けて描画する。
 */
export default function ServerDetailPage() {
  const { t } = useI18n()
  const params = useParams()
  const serverId = params.id as string
  const { hasServerPermission } = useAuth()

  const detail = useServerDetail(serverId)

  if (detail.loadingServer) {
    return (
      <AppLayout requiredPermission="server.read" title="" maxWidth="standard">
        <LoadingSpinner className="py-16" />
      </AppLayout>
    )
  }

  if (!detail.server) {
    return (
      <AppLayout requiredPermission="server.read" title={t('server_detail.title')} maxWidth="standard">
        <div className="card-puffy p-10 text-center text-gray-400">{t('server_detail.not_found')}</div>
      </AppLayout>
    )
  }

  const canStart = hasServerPermission(PERM.LIFECYCLE_START, serverId)

  return (
    <AppLayout requiredPermission="server.read" title={detail.server.display_name || detail.server.name} maxWidth="standard">
      <div className="space-y-6">
        <ServerCrashCard
          server={detail.server}
          canRead={hasServerPermission(PERM.CONSOLE_READ, serverId)}
          canReadFiles={hasServerPermission(PERM.FILE_READ, serverId)}
          canStart={canStart}
          busy={detail.actionLoading !== null || detail.runningTasks.length > 0}
          timezone={detail.timezone}
          locale={detail.locale}
          onStart={() => void detail.serverAction(() => serverApi.start(serverId), t('server_detail.start_success'), 'start')}
          onGuardReset={() => void detail.loadServer(true)}
        />

        <ServerDetailNotices
          server={detail.server}
          eulaChecked={detail.eulaChecked}
          setEulaChecked={detail.setEulaChecked}
          eulaAccepting={detail.eulaAccepting}
          downloading={detail.downloading}
          onAcceptEula={() => void detail.handleAcceptEula()}
          onDownloadJar={() => void detail.handleDownloadJar()}
          t={t}
        />

        <ServerSummaryCard
          server={detail.server}
          liveStatus={detail.liveStatus}
          nowTick={detail.nowTick}
          timezone={detail.timezone}
          locale={detail.locale}
          t={t}
        />

        <div className="grid grid-cols-1 items-stretch gap-6 xl:grid-cols-12">
          <div className="min-w-0 xl:col-span-7">
            <ServerMetricsPanel
              metrics={detail.metrics}
              t={t}
              loading={detail.metricsLoading}
              errorKey={detail.metricsErrorKey}
              actions={!detail.metricsErrorKey ? <ReportButton serverId={serverId} timezone={detail.timezone} /> : undefined}
            />
          </div>
          <div className="min-w-0 xl:col-span-5">
            <ServerBackupQuickPanel
              backups={detail.backups}
              creatingBackup={detail.creatingBackup}
              loadingBackups={detail.loadingBackups}
              serverId={serverId}
              setCreatingBackup={detail.setCreatingBackup}
              t={t}
              onRestore={detail.openRestoreModal}
            />
          </div>
        </div>

        {!detail.metricsLoading && !detail.metricsErrorKey && detail.metrics.length > 0 && (
          <AdvancedTelemetryAccordion metrics={detail.metrics} caps={detail.metricsCaps} t={t} />
        )}
      </div>

      <AnimatePresence>
        {detail.restoreTarget && (
          <RestoreModal
            serverId={serverId}
            backup={detail.restoreTarget}
            onRestore={detail.handleRestore}
            onClose={() => detail.setRestoreTarget(null)}
          />
        )}
      </AnimatePresence>
    </AppLayout>
  )
}
