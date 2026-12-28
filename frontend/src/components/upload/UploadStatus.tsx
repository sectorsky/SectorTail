'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Progress of the files being sent, with the one action that fits the situation: pause, continue, or decide about
 *     files that could not be sent.
 * JA: 送信中のファイルの進み具合。状況に合う操作（一時停止・続ける・送れなかったファイルの扱い）を添える。
 */
import { Loader2, Pause, Play } from 'lucide-react'
import { useState } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import type { UploadJob, UploadState } from '@/lib/upload/uploadJob'
import { formatBytes } from '@/lib/utils'
import { describeUpload, formatRemaining, uploadPercent } from './uploadProgress'

const LISTED_UNSENT = 100
const ACTION_CLASS = 'inline-flex min-h-11 items-center gap-2 px-4 text-sm'

interface Props {
  job: UploadJob<any>
  state: UploadState
  /** EN: What leaving out the unreadable files leads to. JA: 読めないファイルを除いた後に起きること。 */
  skipLabel: string
}

export default function UploadStatus({ job, state, skipLabel }: Props) {
  const { t } = useI18n()
  const { phase, pausedBy, waiting, bytesPerSecond } = state
  const percent = uploadPercent(state)
  const remaining = state.bytes - state.receivedBytes

  return (
    <section aria-label={t('import.upload_status')} className="surface-inset space-y-3 rounded-3xl p-4">
      <div className="flex items-baseline justify-between gap-3">
        <p role="status" className="flex items-center gap-2 text-sm font-extrabold text-gray-800 dark:text-white">
          {(phase === 'preparing' || phase === 'sending') && <Loader2 size={15} aria-hidden="true" className="animate-spin text-blue-600 dark:text-dream-neon-blue" />}
          {describeUpload(state, t)}
        </p>
        {phase !== 'preparing' && <span className="text-xl font-extrabold tabular-nums text-gray-800 dark:text-white">{percent}%</span>}
      </div>
      {phase !== 'preparing' && (
        <>
          <div role="progressbar" aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100} aria-label={t('import.upload_status')} className="surface-groove h-3 overflow-hidden rounded-full">
            <div className="progress-bar transition-[width] duration-300" style={{ width: `${percent}%` }} />
          </div>
          <div className="flex flex-wrap justify-between gap-x-4 gap-y-1 text-sm font-medium tabular-nums text-gray-600 dark:text-gray-300">
            <span>{t('import.files_done', { done: state.receivedFiles.toLocaleString(), total: state.files.toLocaleString() })}</span>
            <span>{t('import.bytes_done', { done: formatBytes(state.receivedBytes), total: formatBytes(state.bytes) })}</span>
          </div>
        </>
      )}
      {phase === 'sending' && !waiting && bytesPerSecond != null && bytesPerSecond > 0 && (
        <p className="text-sm font-medium tabular-nums text-gray-600 dark:text-gray-300">
          {t('import.speed_remaining', { speed: formatBytes(Math.round(bytesPerSecond)), time: formatRemaining(remaining / bytesPerSecond, t) })}
        </p>
      )}
      {phase === 'paused' && pausedBy !== 'paused' && <p className="text-sm text-gray-700 dark:text-gray-200">{t(`import.stopped_${pausedBy}`)}</p>}

      {phase === 'sending' && (
        <div className="flex flex-wrap items-center gap-3">
          {waiting ? (
            <button type="button" onClick={job.retryConnectionNow} className={`btn-plain ${ACTION_CLASS}`}>{t('import.retry_now')}</button>
          ) : (
            <button type="button" onClick={job.pause} className={`btn-plain ${ACTION_CLASS}`}><Pause size={15} aria-hidden="true" />{t('import.pause')}</button>
          )}
          <p className="min-w-0 flex-1 text-xs text-gray-600 dark:text-gray-300">{t('import.keep_open')}</p>
        </div>
      )}
      {phase === 'paused' && (
        <button type="button" onClick={() => { void job.resume() }} className={`btn-puffy ${ACTION_CLASS}`}><Play size={15} aria-hidden="true" />{t('import.resume')}</button>
      )}
      {phase === 'unsent' && <UnsentFiles job={job} paths={state.unsent} skipLabel={skipLabel} />}
    </section>
  )
}

function UnsentFiles({ job, paths, skipLabel }: { job: UploadJob<any>; paths: string[]; skipLabel: string }) {
  const { t } = useI18n()
  const [busy, setBusy] = useState(false)
  const run = async (action: () => Promise<void>) => {
    setBusy(true)
    await action()
    setBusy(false)
  }
  const hidden = paths.length - LISTED_UNSENT

  return (
    <div className="space-y-3">
      <p className="text-sm text-gray-700 dark:text-gray-200">{t('import.unsent_desc', { count: paths.length.toLocaleString() })}</p>
      <ul className="custom-scrollbar max-h-40 space-y-1 overflow-y-auto rounded-2xl border border-line bg-white p-3 text-xs text-gray-700 dark:bg-dream-surface dark:text-gray-200">
        {paths.slice(0, LISTED_UNSENT).map((path) => <li key={path} className="break-all">{path}</li>)}
        {hidden > 0 && <li className="font-bold">{t('import.unsent_more', { count: hidden.toLocaleString() })}</li>}
      </ul>
      <div className="flex flex-wrap gap-3">
        <button type="button" disabled={busy} onClick={() => { void run(job.retryUnsent) }} className={`btn-puffy disabled:opacity-50 ${ACTION_CLASS}`}>{t('import.unsent_retry')}</button>
        <button type="button" disabled={busy} onClick={() => { void run(job.skipUnsent) }} className={`btn-plain disabled:opacity-50 ${ACTION_CLASS}`}>{skipLabel}</button>
      </div>
    </div>
  )
}
