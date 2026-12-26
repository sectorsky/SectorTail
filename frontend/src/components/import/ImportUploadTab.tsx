'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Archive and folder upload. The settings of the new server can be filled in while the files are being sent.
 * JA: 圧縮ファイルとフォルダのアップロード。ファイルを送っている間に、新しいサーバーの設定を入力できる。
 */
import { useState } from 'react'
import { motion } from 'framer-motion'
import { AlertTriangle, HardDriveDownload, Loader2 } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { startFolderUpload } from '@/lib/import/folderUpload'
import { formatBytes } from '@/lib/utils'
import FolderUploadStatus from './FolderUploadStatus'
import ImportServerFields, { type ImportServerValues } from './ImportServerFields'
import { CompletedMessage, IMPORT_ERROR_CLASS, SessionNotes, SessionProgress, SessionQuestion } from './ImportSessionDetails'
import ImportSourceStep from './ImportSourceStep'
import { TERMINAL_IMPORT_STATES, type useImportUpload } from './useImportUpload'

const optionalPort = (value: string) => (value ? Number(value) : undefined)

/**
 * EN: Translate edited fields into the names used by the import session. Choosing another type clears the version on
 *     screen only, so the detected version is kept until a new one is picked.
 * JA: 編集した項目を、インポートセッションで使う名前に置き換える。種別を変えたときのバージョンの消去は画面だけに
 *     とどめ、新しいバージョンが選ばれるまでは自動判定の結果を残す。
 */
export function toSessionPatch(patch: Partial<ImportServerValues>, bedrock: boolean): Record<string, unknown> {
  const { name, port, port_secondary, mc_version, java_version, ...rest } = patch
  return {
    ...rest,
    ...(name !== undefined && { target_server_name: name }),
    ...(port !== undefined && { assigned_port: optionalPort(port) }),
    ...(port_secondary !== undefined && { port_secondary: optionalPort(port_secondary) }),
    ...(mc_version !== undefined && patch.server_type === undefined && { mc_version }),
    ...(java_version !== undefined && { java_version: bedrock ? '' : java_version }),
  }
}

interface Props {
  state: ReturnType<typeof useImportUpload>
  onUseLocal: () => void
  onClose: () => void
}

export default function ImportUploadTab({ state, onUseLocal, onClose }: Props) {
  const { t } = useI18n()
  const { kind, folder, storage, form, session, busy, patchError, isProxy, status, eulaKnown, eulaChecked } = state
  const [showSnapshot, setShowSnapshot] = useState(false)
  const choosing = kind === 'folder' && ['scanning', 'confirm'].includes(folder.phase)
  const sending = kind === 'folder' ? ['preparing', 'sending', 'paused', 'unsent'].includes(folder.phase) : state.sendingArchive
  const editable = ['created', 'uploading', 'commit_pending', 'interrupted'].includes(status)
  const failed = folder.phase === 'failed' ? folder.error : null
  const problem = failed ?? folder.error ?? state.error
  const jarMissing = session?.config?.attention?.code === 'IMPORT_JAR_AMBIGUOUS' && !session.config.jar_file

  const changeSettings = (patch: Partial<ImportServerValues>) => {
    if (patch.server_type !== undefined) state.userTouchedServerType.current = true
    state.setForm((current) => ({ ...current, ...patch }))
    state.patchField(toSessionPatch(patch, (patch.server_type ?? form.server_type) === 'bedrock'))
  }

  return (
    <div className="space-y-4">
      {(!session || kind === 'archive' || choosing) && <ImportSourceStep state={state} onUseLocal={onUseLocal} />}
      {kind === 'archive' && storage && (
        <p className="surface-inset rounded-2xl px-4 py-3 text-sm font-medium text-gray-600 dark:text-gray-300">
          {t('import.storage_line', { required: formatBytes(storage.required_bytes), free: formatBytes(storage.free_bytes), margin: formatBytes(64 * 1024 * 1024) })}
        </p>
      )}
      {kind === 'folder' && sending && <FolderUploadStatus folder={folder} />}
      {problem && (
        <div role="alert" className={IMPORT_ERROR_CLASS}>
          <AlertTriangle size={14} aria-hidden="true" className="mr-1 inline" /> {t(problem.i18nKey, problem.params)} ({problem.code})
        </div>
      )}
      {failed && (
        <div className="flex flex-wrap gap-3">
          {folder.session && failed.code !== 'IMPORT_INVALID_STATE' && (
            <button type="button" onClick={() => { void startFolderUpload() }} className="btn-puffy min-h-11 px-4 text-sm">{t('common.retry')}</button>
          )}
          <button type="button" onClick={() => { void state.discard() }} className="btn-plain min-h-11 px-4 text-sm">{t('import.choose_again')}</button>
        </div>
      )}

      {session && !choosing && !failed && (
        <div className="space-y-4">
          {!sending && status === 'commit_pending' && !session.config?.attention && (
            <p role="status" className="rounded-2xl bg-pastel-green/30 px-4 py-3 text-sm font-bold text-gray-700 dark:text-gray-100">{t('import.commit_pending')}</p>
          )}
          {(!editable || state.sendingArchive) && status !== 'completed' && status !== 'failed' && <SessionProgress session={session} />}
          <SessionQuestion session={session} onChooseJar={(jar_file) => state.patchField({ jar_file })} />
          {editable && (
            <ImportServerFields
              values={form}
              onChange={changeSettings}
              showSnapshot={showSnapshot}
              setShowSnapshot={setShowSnapshot}
              onVersionsLoading={state.setVersionsLoading}
            />
          )}
          {patchError && <p role="alert" className={IMPORT_ERROR_CLASS}>{t(patchError.i18nKey, patchError.params)} ({patchError.code})</p>}
          <SessionNotes warnings={state.warnings} sanitized={state.sanitized} />
          {status === 'completed' && <CompletedMessage session={session} />}
          {status === 'failed' && session.error && (
            <p role="alert" className={IMPORT_ERROR_CLASS}>{t(session.error.i18n_key, session.error.params)} ({session.error.code})</p>
          )}
          {editable && !eulaKnown && !isProxy && (
            <label className="flex cursor-pointer items-start gap-3 rounded-xl border-2 border-pastel-yellow bg-pastel-yellow/20 p-3 dark:border-amber-700/40 dark:bg-amber-900/20">
              <input type="checkbox" checked={eulaChecked} onChange={(event) => state.setEulaChecked(event.target.checked)} className="mt-0.5 h-5 w-5 rounded" />
              <span className="text-sm font-medium text-gray-700 dark:text-gray-200">{t('import.eula_confirm')}</span>
            </label>
          )}
          {session.commit_requested && sending && (
            <p role="status" className="text-sm font-bold text-gray-700 dark:text-gray-200">{t('import.commit_reserved')}</p>
          )}
          {editable && !session.commit_requested && (
            <motion.button
              type="button"
              whileTap={{ scale: 0.98 }}
              disabled={busy || state.versionsLoading || jarMissing || (!isProxy && !eulaKnown && !eulaChecked)}
              onClick={() => { void state.commit() }}
              className="btn-puffy flex min-h-12 w-full items-center justify-center gap-2 text-base disabled:cursor-not-allowed disabled:opacity-50"
            >
              {busy ? <Loader2 size={17} className="animate-spin" /> : <HardDriveDownload size={17} />}
              {t(sending ? 'import.commit_uploading' : 'import.commit_button')}
            </motion.button>
          )}
          <div className="flex flex-wrap gap-3">
            {!TERMINAL_IMPORT_STATES.includes(status) && (
              <button type="button" onClick={onClose} className="btn-plain min-h-11 flex-1 px-4 text-sm">{t('import.close_background')}</button>
            )}
            {status !== 'completed' && (
              <button type="button" disabled={busy} onClick={() => { void state.discard() }} className="btn-plain min-h-11 flex-1 px-4 text-sm disabled:opacity-50">
                {t(TERMINAL_IMPORT_STATES.includes(status) ? 'import.choose_again' : 'import.discard_session')}
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
