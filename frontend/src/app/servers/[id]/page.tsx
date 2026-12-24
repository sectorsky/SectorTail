'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server overview page (/servers/[id]): what needs attention, how the server is, how friends join, and what is
 *     looked after automatically. Figures and graphs follow in the details section.
 * JA: サーバーの「概要」画面 (/servers/[id])。対応が必要なこと、いまの状態、友達の呼び方、任せていることを順に示し、
 *     数値とグラフは「くわしい状態」にまとめる。
 */
import { useParams } from 'next/navigation'
import { AnimatePresence } from 'framer-motion'
import LoadingSpinner from '@/components/LoadingSpinner'
import RestoreModal from '@/components/backup/RestoreModal'
import AppLayout from '@/components/layout/AppLayout'
import JvmWorldPanel from '@/components/metrics/JvmWorldPanel'
import ReportButton from '@/components/metrics/ReportButton'
import ServerBackupQuickPanel from '@/components/server/ServerBackupQuickPanel'
import ServerMetricsPanel from '@/components/server/ServerMetricsPanel'
import ServerCrashCard from '@/components/server/detail/ServerCrashCard'
import ServerDetailNotices from '@/components/server/detail/ServerDetailNotices'
import ServerSummaryCard from '@/components/server/detail/ServerSummaryCard'
import InviteFriendsCard from '@/components/server/overview/InviteFriendsCard'
import ServerCareCard from '@/components/server/overview/ServerCareCard'
import ServerNowCard from '@/components/server/overview/ServerNowCard'
import AdvancedSection from '@/components/ui/AdvancedSection'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { useServerDetail } from '@/hooks/useServerDetail'
import { serverApi } from '@/lib/api'
import { formatEpochInTz } from '@/lib/datetimeTz'
import { PERM } from '@/lib/permissions'

/**
 * EN: Notices about crashes and unfinished setup always come first.
 * JA: クラッシュと、終わっていない準備の案内は必ず先頭に置く。
 */
export default function ServerDetailPage() {
  const { t } = useI18n()
  const params = useParams()
  const serverId = params.id as string
  const { hasServerPermission } = useAuth()

  const detail = useServerDetail(serverId)
  const { formatDateTZ } = useAppSettings()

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
  // EN: This companion only advertises another server, so nobody connects to it. JA: ほかのサーバーを知らせるだけの補助なので、参加先にはならない。
  const acceptsPlayers = detail.server.server_type !== 'mc_xbox_broadcast'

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

        <div className="grid items-start gap-6 xl:grid-cols-12">
          <div className="min-w-0 space-y-6 xl:col-span-7">
            <ServerNowCard server={detail.server} live={detail.liveStatus} latest={detail.metrics.at(-1)} nowTick={detail.nowTick} t={t} />
            {acceptsPlayers && <InviteFriendsCard server={detail.server} />}
          </div>
          <div className="min-w-0 space-y-6 xl:col-span-5">
            <ServerCareCard
              server={detail.server}
              lastBackup={detail.backups[0] ? formatDateTZ(detail.backups[0].created_at) : ''}
              onServerChanged={() => void detail.loadServer(true)}
            />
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

        <AdvancedSection
          title={t('overview.details')}
          contents={[t('overview.details_load'), t('overview.details_graph'), t('overview.details_info'), t('overview.details_motd')]}
        >
          <ServerSummaryCard
            server={detail.server}
            liveStatus={detail.liveStatus}
            nowTick={detail.nowTick}
            timezone={detail.timezone}
            locale={detail.locale}
            t={t}
          />
          <ServerMetricsPanel
            metrics={detail.metrics}
            loading={detail.metricsLoading}
            errorKey={detail.metricsErrorKey}
            actions={!detail.metricsErrorKey ? <ReportButton serverId={serverId} timezone={detail.timezone} /> : undefined}
          />
          {!detail.metricsLoading && !detail.metricsErrorKey && detail.metrics.length > 0 && (
            <JvmWorldPanel data={detail.metrics} caps={detail.metricsCaps} formatTime={(epoch) => formatEpochInTz(epoch, detail.timezone, detail.locale, false)} />
          )}
        </AdvancedSection>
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
