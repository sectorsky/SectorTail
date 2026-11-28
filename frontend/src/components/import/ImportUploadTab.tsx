'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Archive and folder upload tab content for the server import modal wizard.
 * JA: サーバーインポートモーダル内のアーカイブ／フォルダアップロードタブ実装。
 */
import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { AlertTriangle, CheckCircle2, FolderUp, HardDriveDownload, Loader2, Upload } from 'lucide-react'

import { serverApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { SUPPORTED_JAVA_LTS_VERSIONS, getRecommendedJava } from '@/lib/serverTypes'
import { formatBytes } from '@/lib/utils'
import ServerCategoryAppSelector from '@/components/server/ServerCategoryAppSelector'
import McVersionSelector from '@/components/server/McVersionSelector'
import { TERMINAL_IMPORT_STATES, type useImportUpload } from './useImportUpload'

const INPUT_CLS =
  'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue text-sm'

function CompletedMessage({ session }: { session: any }) {
  const { t } = useI18n()
  const [port, setPort] = useState<number | null>(session.assigned_port)
  useEffect(() => {
    if (!port && session.server_id) {
      serverApi.get(session.server_id).then((res) => {
        if (res.data?.port) setPort(res.data.port)
      }).catch(() => {})
    }
  }, [port, session.server_id])

  return <>{t('notif.import_completed', { name: session.display_name || session.target_server_name, port: port ?? '' })}</>
}

export default function ImportUploadTab({ state }: { state: ReturnType<typeof useImportUpload> }) {
  const { t } = useI18n()
  const {
    kind, setKind, archiveFile, setArchiveFile, folderEntries, setFolderEntries,
    dragOver, setDragOver, processingFiles, sessionId, storage,
    form, setForm, showSnapshot, setShowSnapshot, versionsLoading, setVersionsLoading,
    eulaChecked, setEulaChecked, error, showDetail, setShowDetail, uploading,
    session, busy, patchError, isBedrock, isProxy, status, eulaKnown, warnings, sanitized,
    userTouchedServerType, selectSource, onDrop, onPickFolder, patchField,
    handleCommit, handleDiscard, handleBackgroundClose,
  } = state

  const commitLabel = uploading ? t('import.commit_uploading') : t('import.commit_button')
  const showCommitPending = status === 'commit_pending'

  return (
    <div className="space-y-4">
      <div className="flex gap-2">
        {(['archive', 'folder'] as const).map((k) => (
          <button
            key={k}
            type="button"
            onClick={() => setKind(k)}
            className={`flex-1 flex items-center justify-center gap-2 py-2 rounded-xl border-2 text-sm font-bold transition-colors ${
              kind === k ? 'border-pastel-blue bg-pastel-blue/10 text-gray-700 dark:text-white' : 'border-gray-200 dark:border-dream-border text-gray-400'
            }`}
          >
            {k === 'archive' ? <><Upload size={14} /> {t('import.kind_archive')}</> : <><FolderUp size={14} /> {t('import.kind_folder')}</>}
          </button>
        ))}
      </div>

      <div
        onDragOver={(e) => { e.preventDefault(); setDragOver(true) }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => { void onDrop(e) }}
        className={`rounded-2xl border-2 border-dashed p-6 text-center transition-colors ${dragOver ? 'border-pastel-blue bg-pastel-blue/20' : 'border-gray-300 dark:border-dream-border'}`}
      >
        <p className="text-sm font-bold text-gray-500 dark:text-gray-300 mb-1">
          {kind === 'archive' ? t('import.drop_archive') : t('import.drop_folder')}
        </p>
        <p className="text-xs text-gray-400 mb-3">
          {processingFiles ? (
            <span className="flex items-center justify-center gap-2 text-pastel-blue">
              <Loader2 size={14} className="animate-spin" /> {t('common.loading')}
            </span>
          ) : kind === 'archive' && archiveFile ? archiveFile.name
            : kind === 'folder' && folderEntries.length > 0 ? t('import.folder_selected', { count: folderEntries.length })
            : t('import.drop_or_pick')}
        </p>
        {kind === 'archive' ? (
          <label className={`btn-puffy inline-flex items-center gap-2 px-4 py-2 text-sm font-bold text-gray-700 dark:text-white ${processingFiles ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'}`}>
            <Upload size={14} /> {t('import.pick_file')}
            <input
              type="file"
              className="hidden"
              accept=".zip,.7z,.tar,.tar.gz,.tgz,.tar.bz2,.tar.xz"
              disabled={processingFiles}
              onChange={(e) => { const f = e.target.files?.[0]; if (f) { setArchiveFile(f); setFolderEntries([]); void selectSource(f, []) } }}
            />
          </label>
        ) : (
          <label className={`btn-puffy inline-flex items-center gap-2 px-4 py-2 text-sm font-bold text-gray-700 dark:text-white ${processingFiles ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'}`}>
            <FolderUp size={14} /> {t('import.pick_folder')}
            <input
              type="file"
              className="hidden"
              multiple
              disabled={processingFiles}
              // @ts-expect-error webkitdirectory is a non-standard directory upload attribute
              webkitdirectory=""
              onChange={(e) => { if (e.target.files?.length) void onPickFolder(e.target.files) }}
            />
          </label>
        )}
      </div>

      {storage && (
        <div className={`rounded-xl px-3 py-2.5 text-xs font-semibold ${storage.sufficient ? 'bg-pastel-green/20 text-gray-600 dark:text-gray-300' : 'bg-red-50 dark:bg-red-900/20 text-red-500'}`}>
          {t('import.storage_line', { required: formatBytes(storage.required_bytes), free: formatBytes(storage.free_bytes), margin: formatBytes(64 * 1024 * 1024) })}
        </div>
      )}

      {sessionId && session && (
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.server_name')} *</label>
              <input value={form.name} className={INPUT_CLS} onChange={(e) => { const v = e.target.value; setForm((f) => ({ ...f, name: v })); patchField({ target_server_name: v }) }} />
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.display_name')}</label>
              <input value={form.display_name} className={INPUT_CLS} onChange={(e) => { const v = e.target.value; setForm((f) => ({ ...f, display_name: v })); patchField({ display_name: v }) }} />
            </div>
          </div>

          <ServerCategoryAppSelector
            value={form.server_type}
            onChange={(nextType) => {
              userTouchedServerType.current = true
              const nextJava = String(getRecommendedJava('', nextType))
              setForm((f) => ({ ...f, server_type: nextType, mc_version: '', java_version: nextJava }))
              patchField({ server_type: nextType, java_version: nextType === 'bedrock' ? '' : nextJava })
            }}
          />
          <McVersionSelector
            value={form.mc_version}
            serverType={form.server_type}
            onChange={(v) => {
              const nextJava = String(getRecommendedJava(v, form.server_type))
              setForm((f) => ({ ...f, mc_version: v, java_version: nextJava }))
              patchField({ mc_version: v, java_version: isBedrock ? '' : nextJava })
            }}
            showSnapshot={showSnapshot}
            setShowSnapshot={setShowSnapshot}
            onLoadingChange={setVersionsLoading}
          />

          {!isBedrock && (
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {t('server_settings.java_version')}
              </label>
              <select
                value={form.java_version}
                onChange={(e) => {
                  const v = e.target.value
                  setForm((f) => ({ ...f, java_version: v }))
                  patchField({ java_version: v })
                }}
                className={INPUT_CLS}
              >
                {SUPPORTED_JAVA_LTS_VERSIONS.map((ver) => {
                  const rec = getRecommendedJava(form.mc_version, form.server_type)
                  const baseLabel = ver === 25 ? t('java.option_lts_latest', { version: ver }) : t('java.option_lts', { version: ver })
                  return (
                    <option key={ver} value={String(ver)}>
                      {baseLabel}{ver === rec ? ` — ${t('servers.java_recommended')}` : ''}
                    </option>
                  )
                })}
              </select>
            </div>
          )}

          <div className={`grid gap-3 ${isBedrock ? 'grid-cols-1 sm:grid-cols-2' : isProxy ? 'grid-cols-2 sm:grid-cols-3' : 'grid-cols-2 sm:grid-cols-4'}`}>
            {!isBedrock && (
              <>
                <div>
                  <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.max_memory')}</label>
                  <input value={form.max_memory} className={INPUT_CLS} onChange={(e) => { const v = e.target.value; setForm((f) => ({ ...f, max_memory: v })); patchField({ max_memory: v }) }} />
                </div>
                <div>
                  <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.min_memory')}</label>
                  <input value={form.min_memory} className={INPUT_CLS} onChange={(e) => { const v = e.target.value; setForm((f) => ({ ...f, min_memory: v })); patchField({ min_memory: v }) }} />
                </div>
              </>
            )}
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">{isBedrock ? t('servers.port_ipv4') : t('servers.port')}</label>
              <input type="number" value={form.port} className={INPUT_CLS} onChange={(e) => { const v = e.target.value; setForm((f) => ({ ...f, port: v })); patchField({ assigned_port: v ? Number(v) : undefined }) }} />
            </div>
            {!isProxy && (
              <div>
                <label className="text-xs font-bold text-gray-500 mb-1 block">{isBedrock ? t('servers.port_ipv6') : t('servers.query_port')}</label>
                <input type="number" value={form.port_secondary} className={INPUT_CLS} onChange={(e) => { const v = e.target.value; setForm((f) => ({ ...f, port_secondary: v })); patchField({ port_secondary: v ? Number(v) : undefined }) }} />
              </div>
            )}
          </div>

          {isBedrock && <p className="text-xs text-gray-400">{t('servers.memory_not_required_bedrock')}</p>}
          {patchError && (
            <div className="rounded-xl px-3 py-2.5 bg-red-50 dark:bg-red-900/20 text-red-500 text-sm font-semibold">
              {t(patchError.i18nKey, patchError.params)} ({patchError.code})
            </div>
          )}

          <div className="space-y-1">
            <div className="flex items-center justify-between text-xs font-bold text-gray-500 dark:text-gray-300">
              <span>{t(`import.status_${status || 'created'}`) || status}</span>
              <span>{Math.max(0, Math.min(100, session.progress?.overall_percent ?? 0))}%</span>
            </div>
            <div className="relative h-2 w-full overflow-hidden rounded-full bg-gray-100 dark:bg-dream-bg">
              <div className="h-full rounded-full bg-gradient-to-r from-pastel-blue to-pastel-pink transition-all" style={{ width: `${Math.max(0, Math.min(100, session.progress?.overall_percent ?? 0))}%` }} />
            </div>
            {session.progress?.bytes_per_sec != null && (
              <p className="text-[10px] text-gray-400">
                {t('import.speed', { speed: formatBytes(session.progress.bytes_per_sec) })}
                {session.progress.eta_seconds != null && (
                  <> · {t('tasks.eta_label')} {
                    session.progress.eta_seconds < 60
                      ? t('tasks.eta_seconds', { seconds: session.progress.eta_seconds })
                      : session.progress.eta_seconds < 3600
                      ? t('tasks.eta_minutes', { minutes: Math.floor(session.progress.eta_seconds / 60), seconds: session.progress.eta_seconds % 60 })
                      : t('tasks.eta_hours', { hours: Math.floor(session.progress.eta_seconds / 3600), minutes: Math.floor((session.progress.eta_seconds % 3600) / 60) })
                  }</>
                )}
              </p>
            )}
          </div>

          {showCommitPending && (
            <div className="rounded-xl px-3 py-2.5 bg-pastel-yellow/40 text-xs font-bold text-gray-600 dark:text-gray-200">{t('import.commit_pending')}</div>
          )}
          {(warnings.length > 0 || sanitized.length > 0) && (
            <div className="rounded-xl border border-pastel-blue/30 p-3 text-xs">
              <button type="button" onClick={() => setShowDetail((v) => !v)} className="font-bold text-gray-600 dark:text-gray-300">
                {t('import.warnings_title')} ({warnings.length + sanitized.length})
              </button>
              {showDetail && (
                <ul className="mt-2 space-y-1 text-gray-500 dark:text-gray-400 max-h-32 overflow-y-auto">
                  {sanitized.map((s, i) => <li key={`s${i}`}>{t('import.renamed_entry', { from: s.from, to: s.to })}</li>)}
                  {warnings.map((w, i) => <li key={`w${i}`}>[{w.code}] {w.path}</li>)}
                </ul>
              )}
            </div>
          )}
          {status === 'completed' && (
            <div className="flex items-center gap-2 rounded-xl bg-pastel-green/30 px-3 py-2.5 text-sm font-bold text-gray-700 dark:text-gray-200">
              <CheckCircle2 size={16} className="text-green-500" />
              <CompletedMessage session={session} />
            </div>
          )}
          {status === 'failed' && session.error && (
            <div className="rounded-xl bg-red-50 dark:bg-red-900/20 px-3 py-2.5 text-sm text-red-500 font-semibold">
              {t(session.error.i18n_key, session.error.params)} ({session.error.code})
            </div>
          )}
          {!eulaKnown && !isProxy && status !== 'completed' && (
            <label className="flex items-start gap-3 rounded-xl border-2 border-pastel-yellow bg-pastel-yellow/20 p-3 cursor-pointer">
              <input type="checkbox" checked={eulaChecked} onChange={(e) => setEulaChecked(e.target.checked)} className="mt-0.5 w-4 h-4 rounded" />
              <span className="text-xs font-semibold text-gray-600 dark:text-gray-300">{t('import.eula_confirm')}</span>
            </label>
          )}
          {!TERMINAL_IMPORT_STATES.includes(status) && (
            <div className="flex gap-3">
              <button type="button" onClick={handleBackgroundClose} className="flex-1 py-2.5 rounded-2xl border-2 border-gray-200 dark:border-dream-border font-bold text-gray-500 hover:bg-gray-50 dark:hover:bg-dream-surface transition-colors text-sm">{t('import.close_background')}</button>
              <motion.button type="button" whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }} disabled={busy || versionsLoading || (!isProxy && !eulaKnown && !eulaChecked)} onClick={handleCommit} className="flex-1 btn-puffy py-3 font-black text-gray-700 dark:text-white disabled:opacity-70 flex items-center justify-center gap-2 text-sm">
                {busy ? <Loader2 size={15} className="animate-spin" /> : <HardDriveDownload size={15} />}
                {commitLabel}
              </motion.button>
            </div>
          )}
          {status !== 'completed' && (
            <button type="button" disabled={busy} onClick={() => { void handleDiscard() }} className="w-full py-2.5 rounded-2xl border-2 border-transparent disabled:opacity-50 hover:border-gray-200 dark:hover:border-dream-border font-bold text-gray-400 hover:text-gray-500 transition-colors text-sm">{t('import.discard_session')}</button>
          )}
        </div>
      )}
      {!session && uploading && <div className="flex items-center gap-2 text-sm text-gray-400"><Loader2 size={14} className="animate-spin" /> {t('import.creating_session')}</div>}
      {error && (
        <div className="rounded-xl bg-red-50 dark:bg-red-900/20 px-3 py-2.5 text-sm text-red-500 font-semibold">
          <AlertTriangle size={14} className="inline mr-1" /> {t(error.i18nKey, error.params)} ({error.code})
        </div>
      )}
    </div>
  )
}
