'use client'

/**
 * EN: System update administration page (/admin/update) providing online updates, offline ZIP uploads, and rollback recovery.
 * JA: オンライン更新、オフラインZIP手動更新、およびロールバック復旧を提供する管理者専用システム更新画面 (/admin/update)。
 */
import toast from 'react-hot-toast'
import AppLayout from '@/components/layout/AppLayout'
import ManualZipUpdateCard from '@/components/admin/update/ManualZipUpdateCard'
import OnlineUpdateCard from '@/components/admin/update/OnlineUpdateCard'
import RollbackRecoveryCard from '@/components/admin/update/RollbackRecoveryCard'
import UpdateConfirmModal from '@/components/admin/update/UpdateConfirmModal'
import UpdateRestartOverlay from '@/components/admin/update/UpdateRestartOverlay'
import { useI18n } from '@/contexts/I18nContext'
import { useSystemUpdateCheck } from '@/hooks/useSystemUpdateCheck'
import { useSystemUpdateExecution } from '@/hooks/useSystemUpdateExecution'
import { appInfo } from '@/lib/appInfo'
import { extractErrorMessage } from '@/lib/utils'
import type { SystemUpdateZipInspectResponse } from '@/types'

/**
 * EN: System update administration page component.
 * JA: システム更新管理ページコンポーネント。
 */
export default function SystemUpdatePage() {
  const { t } = useI18n()
  const { isAdmin, info, loading: checking, refresh } = useSystemUpdateCheck()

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
    onRefreshCheck: () => refresh(true, { silent: true }),
  })

  const currentVersion = info?.current_version || appInfo.version
  const runningServersCount = info?.running_servers_count ?? 0

  const handleManualCheck = async () => {
    try {
      const updated = await refresh(true)
      if (updated) {
        if (updated.is_offline) {
          toast(t('update.online.toast_offline'))
        } else if (updated.has_update) {
          toast.success(
            t('update.online.toast_update_found', { version: updated.latest_version }),
          )
        } else {
          toast.success(t('update.online.toast_up_to_date'))
        }
      }
    } catch (err) {
      toast.error(extractErrorMessage(err, t('update.error.check_failed'), t))
    }
  }

  const handleRequestOnlineUpdate = () => {
    if (!info || !info.has_update) return
    openConfirmModal({
      kind: 'online',
      currentVersion: info.current_version,
      targetVersion: info.latest_version,
    })
  }

  const handleRequestApplyZip = (inspected: SystemUpdateZipInspectResponse) => {
    openConfirmModal({
      kind: 'manual_zip',
      currentVersion: inspected.current_version,
      targetVersion: inspected.target_version,
      filename: inspected.filename,
      uploadToken: inspected.upload_token,
    })
  }

  const handleRequestRollback = () => {
    if (!info?.can_rollback || !info.last_backup_version) return
    openConfirmModal({
      kind: 'rollback',
      currentVersion: info.current_version,
      targetVersion: info.last_backup_version,
    })
  }

  return (
    <AppLayout title={t('update.page_title')} adminOnly>
      <div className="max-w-4xl space-y-6">
        <p className="text-sm font-semibold text-gray-500 dark:text-gray-400">
          {t('update.page_description')}
        </p>

        <OnlineUpdateCard
          info={info}
          checking={checking}
          isBusy={isBusy}
          onCheckNow={() => void handleManualCheck()}
          onRequestOnlineUpdate={handleRequestOnlineUpdate}
        />

        <ManualZipUpdateCard
          currentVersion={currentVersion}
          isBusy={isBusy}
          onRequestApplyZip={handleRequestApplyZip}
        />

        <RollbackRecoveryCard
          info={info}
          isBusy={isBusy}
          onRequestRollback={handleRequestRollback}
        />
      </div>

      <UpdateConfirmModal
        request={confirmRequest}
        runningServersCount={runningServersCount}
        submitting={phase === 'starting'}
        onCancel={closeConfirmModal}
        onConfirm={(opts) => void executeConfirmed(opts)}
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
