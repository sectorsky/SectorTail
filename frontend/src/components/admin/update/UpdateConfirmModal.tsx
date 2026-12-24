'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Last check before an update or a return to the previous version. It cannot start while Minecraft servers would
 *     be left running, because replacing the application underneath them risks damaging their worlds.
 * JA: 更新や、前のバージョンへ戻す前の最終確認。Minecraft サーバーを動かしたままではワールドが壊れるおそれがあるため、
 *     止めない選択のままでは始められない。
 */
import { useEffect, useState } from 'react'
import { AlertTriangle, ArrowRight } from 'lucide-react'
import Dialog from '@/components/ui/Dialog'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import type { ConfirmModalRequest } from '@/hooks/useSystemUpdateExecution'

interface UpdateConfirmModalProps {
  request: ConfirmModalRequest | null
  runningServersCount: number
  submitting: boolean
  onCancel: () => void
  onConfirm: (options: { stopRunningServers: boolean; restoreDb: boolean }) => void
}

const TEXT_KEYS = { online: 'online', manual_zip: 'zip', rollback: 'rollback' } as const

export default function UpdateConfirmModal({ request, runningServersCount, submitting, onCancel, onConfirm }: UpdateConfirmModalProps) {
  const { t } = useI18n()
  const [stopRunningServers, setStopRunningServers] = useState(true)
  const [restoreDb, setRestoreDb] = useState(true)
  // EN: Keeps the text in place while the dialog fades out. JA: 閉じるアニメーションの間も文言を表示しておく。
  const [shown, setShown] = useState(request)

  useEffect(() => {
    if (!request) return
    setShown(request)
    setStopRunningServers(true)
    setRestoreDb(true)
  }, [request])

  const isRollback = shown?.kind === 'rollback'
  const blocked = runningServersCount > 0 && !stopRunningServers
  const textKey = TEXT_KEYS[shown?.kind ?? 'online']

  return (
    <Dialog
      open={request !== null}
      onClose={() => { if (!submitting) onCancel() }}
      closeOnBackdrop={!submitting}
      title={t(`update.confirm.${textKey}_title`)}
      description={t(`update.confirm.${textKey}_desc`)}
      footer={
        <>
          <button type="button" onClick={onCancel} disabled={submitting} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.cancel')}</button>
          <button type="button" onClick={() => onConfirm({ stopRunningServers, restoreDb })} disabled={submitting || blocked} className="btn-puffy min-h-12 flex-1 px-5 text-base disabled:opacity-50">
            {t(submitting ? 'update.confirm.starting_btn' : isRollback ? 'update.confirm.execute_rollback_btn' : 'update.confirm.execute_update_btn')}
          </button>
        </>
      }
    >
      {shown && (
        <div className="space-y-5">
          <div className="rounded-2xl bg-pastel-blue/20 px-4 py-3 text-center dark:bg-dream-bg/60">
            <p className="flex items-center justify-center gap-3 text-lg font-black text-gray-800 dark:text-white">
              v{shown.currentVersion} <ArrowRight size={18} aria-hidden="true" /> v{shown.targetVersion}
            </p>
            {shown.filename && <p className="break-all text-sm text-gray-600 dark:text-gray-300">{shown.filename}</p>}
          </div>
          {isRollback && (
            <Switch checked={restoreDb} onChange={setRestoreDb} disabled={submitting} label={t('update.rollback.restore_db_label')} description={t('update.rollback.restore_db_hint')} />
          )}
          {runningServersCount > 0 && (
            <Switch
              checked={stopRunningServers}
              onChange={setStopRunningServers}
              disabled={submitting}
              label={t('update.confirm.stop_servers_label', { count: runningServersCount })}
              description={t('update.confirm.stop_servers_hint')}
            />
          )}
          {blocked && (
            <p role="alert" className="flex items-start gap-2 rounded-2xl bg-red-50 px-4 py-3 text-sm font-bold text-red-700 dark:bg-red-950/40 dark:text-red-200">
              <AlertTriangle size={18} aria-hidden="true" className="mt-0.5 shrink-0" /> {t('update.confirm.must_stop_warning')}
            </p>
          )}
        </div>
      )}
    </Dialog>
  )
}
