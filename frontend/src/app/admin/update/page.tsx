'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: System update administration page (/admin/update) providing online updates, offline ZIP uploads, and rollback recovery.
 * JA: オンライン更新、オフラインZIP手動更新、およびロールバック復旧を提供する管理者専用システム更新画面 (/admin/update)。
 */
import { useCallback, useState } from 'react'
import { ChevronDown, FileArchive } from 'lucide-react'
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
  const [manualToggleOverride, setManualToggleOverride] = useState<boolean | null>(null)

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
  // EN: Expand manual ZIP uploader automatically in offline non-container environments while keeping online view clean.
  // JA: 非コンテナのオフライン環境では手動 ZIP 更新を自動展開し、それ以外は折りたたんで段階開示する。
  const isManualExpanded = manualToggleOverride ?? (Boolean(info?.is_offline) && !isContainer)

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
    <AppLayout title={t('update.page_title')} maxWidth="standard" adminOnly>
      <div className="mx-auto w-full max-w-6xl space-y-6">
        <p className="text-sm font-semibold text-gray-500 dark:text-gray-400">{t('update.page_description')}</p>

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-12 xl:items-start">
          <div className="min-w-0 xl:col-span-7">
            <OnlineUpdateCard
              info={info}
              checking={checking}
              isBusy={isBusy}
              onCheckNow={() => void handleManualCheck()}
              onRequestOnlineUpdate={() => void handleRequestOnlineUpdate()}
            />
          </div>

          <div className="min-w-0 space-y-6 xl:col-span-5">
            <RollbackRecoveryCard
              info={info}
              isBusy={isBusy}
              onRequestRollback={() => void handleRequestRollback()}
            />

            <div className="space-y-3">
              <button
                type="button"
                onClick={() => setManualToggleOverride(!isManualExpanded)}
                aria-expanded={isManualExpanded}
                className="card-puffy w-full flex items-center justify-between gap-3 px-5 py-3.5 text-left transition-colors hover:bg-pastel-blue/10 dark:hover:bg-dream-surface"
              >
                <span className="flex items-center gap-2 text-sm font-black text-gray-700 dark:text-white">
                  <FileArchive size={16} className="text-pastel-pink flex-shrink-0" />
                  <span>{t('update.manual.collapsible_title')}</span>
                </span>
                <ChevronDown
                  size={16}
                  className={`text-gray-400 transition-transform duration-200 ${isManualExpanded ? 'rotate-180' : ''}`}
                />
              </button>

              {isManualExpanded && (
                <ManualZipUpdateCard
                  currentVersion={currentVersion}
                  isBusy={isBusy}
                  isContainer={isContainer}
                  onRequestApplyZip={inspected => void handleRequestApplyZip(inspected)}
                />
              )}
            </div>
          </div>
        </div>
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
