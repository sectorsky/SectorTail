'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Updates SectorTail itself, or returns it to the version before the last update.
 * JA: SectorTail 本体を更新する画面。前回の更新の前のバージョンに戻すこともできる。
 */
import { useCallback } from 'react'
import toast from 'react-hot-toast'
import AppLayout from '@/components/layout/AppLayout'
import ManualZipUpdateCard from '@/components/admin/update/ManualZipUpdateCard'
import RecoveryCommands from '@/components/admin/update/RecoveryCommands'
import OnlineUpdateCard from '@/components/admin/update/OnlineUpdateCard'
import RollbackRecoveryCard from '@/components/admin/update/RollbackRecoveryCard'
import UpdateConfirmModal from '@/components/admin/update/UpdateConfirmModal'
import UpdateRestartOverlay from '@/components/admin/update/UpdateRestartOverlay'
import AdvancedSection from '@/components/ui/AdvancedSection'
import PageIntro from '@/components/ui/PageIntro'
import { useI18n } from '@/contexts/I18nContext'
import { useSystemUpdateCheck } from '@/hooks/useSystemUpdateCheck'
import { useSystemUpdateExecution } from '@/hooks/useSystemUpdateExecution'
import { appInfo } from '@/lib/appInfo'
import { extractErrorMessage } from '@/lib/utils'
import type { SystemUpdateZipInspectResponse } from '@/types'

export default function SystemUpdatePage() {
  const { t } = useI18n()
  const { isAdmin, info, loading: checking, refresh } = useSystemUpdateCheck()

  const handleRefreshCheck = useCallback(() => refresh(true, { silent: true }), [refresh])

  const {
    phase,
    job,
    confirmRequest,
    restartElapsedSec,
    isBusy,
    openConfirmModal,
    closeConfirmModal,
    executeConfirmed,
    dismissFailedOverlay,
    triggerManualReload,
  } = useSystemUpdateExecution({
    isAdmin,
    onRefreshCheck: handleRefreshCheck,
  })

  const currentVersion = info?.current_version || appInfo.version
  const runningServersCount = info?.running_servers_count ?? 0
  const isContainer = Boolean(info?.is_container)
  const handleManualCheck = async () => {
    try {
      const updated = await refresh(true)
      if (updated) {
        if (updated.is_offline) {
          toast(t('update.online.toast_offline'))
        } else if (updated.has_update) {
          toast.success(t('update.online.toast_update_found', { version: updated.latest_version }))
        } else {
          toast.success(t('update.online.toast_up_to_date'))
        }
      }
    } catch (err) {
      toast.error(extractErrorMessage(err, t('update.error.check_failed'), t))
    }
  }

  const refreshRunningCountQuietly = async () => {
    await refresh(false, { silent: true }).catch(() => null)
  }

  const handleRequestOnlineUpdate = async () => {
    if (!info || !info.has_update || isContainer) return
    await refreshRunningCountQuietly()
    openConfirmModal({
      kind: 'online',
      currentVersion: info.current_version,
      targetVersion: info.latest_version,
    })
  }

  const handleRequestApplyZip = async (inspected: SystemUpdateZipInspectResponse) => {
    if (isContainer) return
    await refreshRunningCountQuietly()
    openConfirmModal({
      kind: 'manual_zip',
      currentVersion: inspected.current_version,
      targetVersion: inspected.target_version,
      filename: inspected.filename,
      uploadToken: inspected.upload_token,
    })
  }

  const handleRequestRollback = async () => {
    if (!info?.can_rollback || !info.last_backup_version || isContainer) return
    await refreshRunningCountQuietly()
    openConfirmModal({
      kind: 'rollback',
      currentVersion: info.current_version,
      targetVersion: info.last_backup_version,
    })
  }

  return (
    <AppLayout title={t('update.page_title')} maxWidth="form" adminOnly>
      <div className="space-y-5">
        <PageIntro description={t('update.page_description')} />
        <OnlineUpdateCard
          info={info}
          checking={checking}
          isBusy={isBusy}
          onCheckNow={() => void handleManualCheck()}
          onRequestOnlineUpdate={() => void handleRequestOnlineUpdate()}
        />
        <RollbackRecoveryCard info={info} isBusy={isBusy} onRequestRollback={() => void handleRequestRollback()} />
        {/* EN: Without internet access the ZIP file is the only way to update, so the section opens by itself.
            JA: インターネットにつながらない環境では ZIP ファイルが唯一の更新方法になるため、自動で開く。 */}
        <AdvancedSection
          title={t('update.other_ways')}
          contents={isContainer ? [t('update.zip.title')] : [t('update.zip.title'), t('update.cli.title')]}
          forceOpen={Boolean(info?.is_offline) && !isContainer}
        >
          <div className="space-y-7">
            <ManualZipUpdateCard
              currentVersion={currentVersion}
              isBusy={isBusy}
              isContainer={isContainer}
              onRequestApplyZip={(inspected) => void handleRequestApplyZip(inspected)}
            />
            {!isContainer && <RecoveryCommands />}
          </div>
        </AdvancedSection>
      </div>

      <UpdateConfirmModal
        request={confirmRequest}
        runningServersCount={runningServersCount}
        submitting={phase === 'starting'}
        onCancel={closeConfirmModal}
        onConfirm={opts => void executeConfirmed(opts)}
      />

      <UpdateRestartOverlay
        phase={phase}
        job={job}
        restartElapsedSec={restartElapsedSec}
        onDismissFailed={dismissFailedOverlay}
        onManualReload={() => void triggerManualReload()}
      />
    </AppLayout>
  )
}
