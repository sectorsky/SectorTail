'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server instance overview page (/servers/[id]) orchestrating status, controls, quick links, backups, and metrics.
 * JA: サーバーの稼働状態、起動/停止制御、クイック導線、バックアップ、メトリクスを統括するサーバー詳細画面。
 */
import { useParams } from 'next/navigation'
import Link from 'next/link'
import { AnimatePresence } from 'framer-motion'
import { ArrowLeft } from 'lucide-react'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import RestoreModal from '@/components/backup/RestoreModal'
import AppLayout from '@/components/layout/AppLayout'
import ReportButton from '@/components/metrics/ReportButton'
import ServerBackupQuickPanel from '@/components/server/ServerBackupQuickPanel'
import ServerMetricsPanel from '@/components/server/ServerMetricsPanel'
import ServerQuickLinks from '@/components/server/ServerQuickLinks'
import AdvancedTelemetryAccordion from '@/components/server/detail/AdvancedTelemetryAccordion'
import ServerCrashCard from '@/components/server/detail/ServerCrashCard'
import ServerDetailHeader from '@/components/server/detail/ServerDetailHeader'
import ServerDetailNotices from '@/components/server/detail/ServerDetailNotices'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useServerDetail } from '@/hooks/useServerDetail'
import { serverApi } from '@/lib/api'
import { PERM } from '@/lib/permissions'

/**
 * EN: Renders server detail view with modular header, setup notices, backups, telemetry, and modal force-kill confirm.
 * JA: 分割されたヘッダー・導入案内・バックアップ・詳細アコーディオン・強制終了確認モーダルを描画。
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
  const canStop = hasServerPermission(PERM.LIFECYCLE_STOP, serverId)
  const canRestart = hasServerPermission(PERM.LIFECYCLE_RESTART, serverId)
  const canForceKill = hasServerPermission(PERM.LIFECYCLE_FORCE_STOP, serverId)

  return (
    <AppLayout requiredPermission="server.read" title={detail.server.display_name || detail.server.name} maxWidth="standard">
      <div className="space-y-6">
        <div>
          <Link href="/servers" aria-label={t('common.back_to_server_list_hint')} title={t('common.back_to_server_list_hint')}>
            <span className="inline-flex cursor-pointer select-none items-center gap-1.5 rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2 text-sm font-bold text-gray-600 shadow-btn transition-all duration-150 hover:-translate-y-0.5 hover:bg-pastel-blue/10 active:translate-y-0 active:shadow-sm dark:border-dream-border dark:bg-dream-surface dark:text-gray-300">
              <ArrowLeft size={15} className="text-blue-400" aria-hidden="true" />
              {t('common.back_to_server_list')}
            </span>
          </Link>
        </div>

        <ServerDetailHeader
          server={detail.server}
          liveStatus={detail.liveStatus}
          nowTick={detail.nowTick}
          timezone={detail.timezone}
          locale={detail.locale}
          actionLoading={detail.actionLoading}
          runningTasksCount={detail.runningTasks.length}
          canStart={canStart}
          canStop={canStop}
          canRestart={canRestart}
          canForceKill={canForceKill}
          onAction={detail.serverAction}
          onRequestForceKill={() => detail.setForceKillConfirmOpen(true)}
          t={t}
        />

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

        <ServerQuickLinks
          serverId={serverId}
          t={t}
          dynmapUrl={detail.server.dynmap_url}
          serverType={detail.server.server_type}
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

      <ConfirmActionModal
        open={detail.forceKillConfirmOpen}
        title={t('server.action.force_kill')}
        description={t('server_detail.force_kill_confirm')}
        confirmLabel={t('server.action.force_kill')}
        tone="danger"
        loading={detail.actionLoading === 'force_kill'}
        onConfirm={() => void detail.confirmForceKill()}
        onCancel={() => {
          if (detail.actionLoading !== 'force_kill') detail.setForceKillConfirmOpen(false)
        }}
      />
    </AppLayout>
  )
}
