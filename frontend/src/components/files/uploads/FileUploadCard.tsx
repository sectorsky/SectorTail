'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One upload into the server, with the information and actions that fit its present state.
 * JA: サーバーへのアップロード 1 件。いまの状態に合う情報と操作を表示する。
 */
import { useState } from 'react'
import { AlertTriangle, CheckCircle2, FolderInput, HardDrive, Loader2, X } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LargeUploadNotice, { isSameDevice } from '@/components/upload/LargeUploadNotice'
import UploadStatus from '@/components/upload/UploadStatus'
import { useUpload } from '@/components/upload/useUpload'
import { useI18n } from '@/contexts/I18nContext'
import { fileUploads, type FileUpload } from '@/lib/upload/fileUploads'
import { extractErrorMessage, formatBytes } from '@/lib/utils'
import UploadQuestion from './UploadQuestion'

/** EN: Above this, ending an upload asks first, because sending it again takes long. JA: これを超えて受信済みなら、送り直しに時間がかかるため、やめる前に確認する。 */
const CONFIRM_DISCARD_BYTES = 500 * 1024 ** 2
const PLAIN_CLASS = 'btn-plain min-h-11 px-4 text-sm disabled:opacity-50'
const MAIN_CLASS = 'btn-puffy min-h-11 px-4 text-sm disabled:opacity-50'

export default function FileUploadCard({ upload }: { upload: FileUpload }) {
  const { t } = useI18n()
  const state = useUpload(upload)
  const [confirming, setConfirming] = useState(false)
  const [leaving, setLeaving] = useState(false)
  const { phase, server, review, error } = state
  const target = upload.path || t('files.upload_top_folder')

  const discard = async () => {
    setLeaving(true)
    try {
      await upload.discard()
      fileUploads.forget(upload)
    } catch (err) {
      toast.error(extractErrorMessage(err, t('files.upload_cancel_error'), t))
      setLeaving(false)
      setConfirming(false)
    }
  }
  const askToDiscard = () => {
    if (state.receivedBytes > CONFIRM_DISCARD_BYTES) setConfirming(true)
    else void discard()
  }
  const cancelButton = <button type="button" disabled={leaving} onClick={askToDiscard} className={PLAIN_CLASS}>{t('files.upload_cancel')}</button>

  return (
    <section aria-label={t('files.upload_section', { path: target })} className="card-puffy space-y-4 p-4 sm:p-5">
      <p className="flex min-w-0 items-center gap-2 text-sm font-bold text-gray-700 dark:text-gray-100">
        <FolderInput size={17} aria-hidden="true" className="shrink-0 text-blue-600 dark:text-dream-neon-blue" />
        <span className="min-w-0 break-all">{t('files.upload_target', { path: target })}</span>
      </p>

      {phase === 'scanning' && (
        <div className="flex flex-wrap items-center gap-3">
          <p role="status" className="flex min-w-0 flex-1 items-center gap-2 text-sm font-extrabold tabular-nums text-gray-800 dark:text-white">
            <Loader2 size={16} aria-hidden="true" className="shrink-0 animate-spin text-blue-600 dark:text-dream-neon-blue" />
            {t('import.phase_scanning')} {t('import.amount', { count: state.files.toLocaleString(), size: formatBytes(state.bytes) })}
          </p>
          {cancelButton}
        </div>
      )}
      {phase === 'confirm' && (
        <LargeUploadNotice
          state={{ ...state, session: { storage: server?.storage ?? state.session?.storage } }}
          title={t('files.upload_large_title', { count: state.files.toLocaleString() })}
          onStart={() => { void upload.start() }}
          onCancel={askToDiscard}
          alternative={(
            <div className="surface-inset flex gap-3 rounded-2xl p-4">
              <HardDrive size={24} aria-hidden="true" className="shrink-0 text-blue-600 dark:text-dream-neon-blue" />
              <div className="space-y-1 text-sm text-gray-700 dark:text-gray-200">
                <p className="font-extrabold text-gray-800 dark:text-white">{t('files.upload_large_copy')}</p>
                <p>{t(isSameDevice() ? 'files.upload_large_copy_same_desc' : 'files.upload_large_copy_desc', { server: upload.serverName, path: target })}</p>
              </div>
            </div>
          )}
        />
      )}
      {(phase === 'question' || (phase === 'held' && review)) && review && (
        <UploadQuestion review={review} files={state.files} busy={leaving} onDecide={(policy) => { void upload.decide(policy) }} onCancel={askToDiscard} />
      )}
      {['preparing', 'sending', 'paused', 'unsent'].includes(phase) && (
        <>
          <UploadStatus job={upload} state={state} skipLabel={t('files.upload_skip_unsent')} />
          {cancelButton}
        </>
      )}
      {phase === 'different' && (
        <div className="space-y-3">
          <p role="alert" className="text-sm text-gray-700 dark:text-gray-200">{t('import.different_desc', { name: state.sourceName })}</p>
          <button type="button" onClick={() => fileUploads.forget(upload)} className={MAIN_CLASS}>{t('import.different_choose')}</button>
        </div>
      )}
      {phase === 'placing' && (
        <p role="status" className="flex items-center gap-2 text-sm font-extrabold text-gray-800 dark:text-white">
          <Loader2 size={16} aria-hidden="true" className="animate-spin text-blue-600 dark:text-dream-neon-blue" /> {t('files.upload_placing')}
        </p>
      )}
      {phase === 'held' && !review && (
        <div className="space-y-3">
          {server?.attention && <p role="alert" className="text-sm font-bold text-gray-800 dark:text-white">{t(server.attention.i18n_key, server.attention.params)}</p>}
          <div className="flex flex-wrap gap-3">
            {server?.attention?.code === 'UPLOAD_SERVER_RUNNING' ? (
              <>
                {server.can_stop && <button type="button" onClick={() => { void upload.place('stop') }} className={MAIN_CLASS}>{t('files.upload_stop_and_place')}</button>}
                <button type="button" onClick={() => { void upload.place('now') }} className={PLAIN_CLASS}>{t('files.upload_place_now')}</button>
              </>
            ) : <button type="button" onClick={() => { void upload.place() }} className={MAIN_CLASS}>{t('import.commit_again')}</button>}
            {cancelButton}
          </div>
        </div>
      )}
      {phase === 'sent' && server?.result && (
        <p role="status" className="flex items-start gap-2 text-sm font-bold text-gray-800 dark:text-white">
          <CheckCircle2 size={18} aria-hidden="true" className="mt-0.5 shrink-0 text-green-600 dark:text-dream-neon-green" />
          <span className="min-w-0 flex-1">
            {t('files.upload_done', { count: server.result.files.toLocaleString() })}
            {server.result.left_out > 0 && ` ${t('files.upload_done_left_out', { count: server.result.left_out.toLocaleString() })}`}
          </span>
          <button type="button" aria-label={t('common.close')} onClick={() => fileUploads.forget(upload)} className="-m-2 flex h-11 w-11 shrink-0 items-center justify-center rounded-xl"><X size={16} aria-hidden="true" /></button>
        </p>
      )}
      {error && (
        <div className="space-y-3">
          <p role="alert" className="flex items-start gap-2 text-sm font-bold text-red-600 dark:text-red-300"><AlertTriangle size={17} aria-hidden="true" className="mt-0.5 shrink-0" /> {t(error.i18nKey, error.params)}</p>
          {phase === 'failed' && (
            <div className="flex flex-wrap gap-3">
              {state.session && error.code !== 'IMPORT_INVALID_STATE' && error.code !== 'IMPORT_NOT_FOUND' && <button type="button" onClick={() => { void upload.start() }} className={MAIN_CLASS}>{t('common.retry')}</button>}
              <button type="button" onClick={() => { void discard() }} className={PLAIN_CLASS}>{t('common.close')}</button>
            </div>
          )}
        </div>
      )}
      <ConfirmActionModal
        open={confirming}
        tone="danger"
        title={t('files.upload_cancel_title')}
        description={t('files.upload_cancel_desc', { size: formatBytes(state.receivedBytes) })}
        confirmLabel={t('files.upload_cancel')}
        loading={leaving}
        onCancel={() => setConfirming(false)}
        onConfirm={() => { void discard() }}
      />
    </section>
  )
}
