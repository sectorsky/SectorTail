'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Cross-server file transfer modal managing server selection, target directory browsing, and conflict strategies.
 * JA: 転送先サーバー選択、ディレクトリ探索、および競合解決方針を管理するサーバー間ファイル転送モーダル。
 */
import { useCallback, useEffect, useMemo, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  X, Copy, MoveRight, FolderOpen, Folder, ChevronRight, ArrowLeft,
  Server, AlertTriangle, ShieldCheck, Home,
} from 'lucide-react'
import toast from 'react-hot-toast'

import { fileApi, transferApi } from '@/lib/api'
import { FileItem } from '@/types'

/**
 * EN: Transfer operation mode ('copy' or 'move').
 * JA: 転送操作種別（'copy' または 'move'）。
 */
type Operation = 'copy' | 'move'

/**
 * EN: Conflict resolution strategy matching backend transfer service.
 * JA: バックエンドと一致する競合解決方針（'overwrite_delete', 'overwrite', 'skip'）。
 */
type ConflictStrategy = 'overwrite_delete' | 'overwrite' | 'skip'

interface EligibleServer {
  id: string
  name: string
  display_name: string
}

interface Props {
  /** 転送元サーバー ID */
  sourceServerId: string
  /**
   * EN: Source server display name.
   * JA: 転送元サーバー表示名。
   */
  sourceServerName: string
  /**
   * EN: List of file and directory paths to transfer.
   * JA: 転送対象となるファイルおよびディレクトリパス一覧。
   */
  paths: string[]
  onClose: () => void
  /**
   * EN: Callback invoked after transfer task has been submitted.
   * JA: 転送タスク登録後に呼び出されるコールバック。
   */
  onStarted?: () => void
  t: (key: string, params?: Record<string, string | number>) => string
}

export default function TransferModal({
  sourceServerId, sourceServerName, paths, onClose, onStarted, t,
}: Props) {
  const [operation, setOperation] = useState<Operation>('copy')
  const [servers, setServers] = useState<EligibleServer[] | null>(null)
  const [destServerId, setDestServerId] = useState('')
  // 転送先ディレクトリブラウザ (FM 踏襲)
  const [destDir, setDestDir] = useState('')
  const [destItems, setDestItems] = useState<FileItem[]>([])
  const [destLoading, setDestLoading] = useState(false)
  // 競合解決 / 最終確認
  const [conflicts, setConflicts] = useState<string[] | null>(null)
  const [strategy, setStrategy] = useState<ConflictStrategy>('overwrite')
  const [confirming, setConfirming] = useState(false)
  const [starting, setStarting] = useState(false)

  // ── 転送先候補サーバー一覧 (3 権限すべて保有サーバーのみ) ──
  useEffect(() => {
    transferApi.eligibleServers()
      .then(res => {
        const raw = res.data as EligibleServer[] | { servers?: EligibleServer[] }
        const list = Array.isArray(raw) ? raw : (raw?.servers ?? [])
        setServers(list.filter(s => s.id !== sourceServerId))
      })
      .catch(() => {
        setServers([])
        toast.error(t('transfer.load_eligible_error'))
      })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sourceServerId])

  // ── 転送先ディレクトリの読み込み (既存 FM と同じ fileApi.list を使用) ──
  const loadDestDir = useCallback(async (serverId: string, path: string) => {
    setDestLoading(true)
    try {
      const res = await fileApi.list(serverId, path)
      setDestItems(res.data.items ?? [])
      setDestDir(path)
    } catch {
      toast.error(t('files.list_error'))
    } finally {
      setDestLoading(false)
    }
  }, [t])

  useEffect(() => {
    if (destServerId) loadDestDir(destServerId, '')
    else { setDestItems([]); setDestDir('') }
  }, [destServerId, loadDestDir])

  const destDirs = useMemo(() => destItems.filter(i => i.is_dir), [destItems])
  const destServer = servers?.find(s => s.id === destServerId)

  const breadcrumbs = useMemo(() => destDir.split('/').filter(Boolean), [destDir])

  // ── 実行フロー: 競合検出 → (競合モーダル) → 最終確認モーダル → 開始 ──
  const handleExecute = async () => {
    if (paths.length === 0) { toast.error(t('transfer.no_targets_error')); return }
    if (!destServerId) { toast.error(t('transfer.no_dest_server_error')); return }
    const names = paths.map(p => p.split('/').filter(Boolean).pop() || p)
    try {
      const res = await transferApi.checkConflicts({
        destination_server_id: destServerId,
        destination_dir: destDir,
        names,
        source_server_id: sourceServerId,
      })
      const found: string[] = res.data.conflicts ?? []
      if (found.length > 0) {
        // 競合あり → 競合解決モーダルへ
        setConflicts(found)
      } else {
        // 競合なし → そのまま最終確認モーダルへ
        setConflicts(null)
        setConfirming(true)
      }
    } catch {
      toast.error(t('transfer.start_error'))
    }
  }

  const handleStart = async () => {
    setStarting(true)
    try {
      await transferApi.transfer({
        source_server_id: sourceServerId,
        destination_server_id: destServerId,
        paths,
        destination_dir: destDir,
        operation,
        conflict_strategy: strategy,
      })
      toast.success(t('transfer.started_toast'))
      onStarted?.()
      onClose()
    } catch (err: any) {
      const detail = err?.response?.data?.detail
      toast.error(typeof detail === 'string' && detail.startsWith('i18n:')
        ? t(detail.slice(5).split('?')[0])
        : t('transfer.start_error'))
    } finally {
      setStarting(false)
    }
  }

  const strategyMeta: { key: ConflictStrategy; labelKey: string; descKey: string }[] = [
    { key: 'overwrite_delete', labelKey: 'transfer.conflict_strategy_overwrite_delete', descKey: 'transfer.conflict_strategy_overwrite_delete_desc' },
    { key: 'overwrite', labelKey: 'transfer.conflict_strategy_overwrite', descKey: 'transfer.conflict_strategy_overwrite_desc' },
    { key: 'skip', labelKey: 'transfer.conflict_strategy_skip', descKey: 'transfer.conflict_strategy_skip_desc' },
  ]

  const inputCls = 'w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-bg dark:text-white focus:outline-none bg-white font-semibold'

  return (
    <motion.div
      initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-[60] flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => { if (e.target === e.currentTarget && !confirming && !conflicts) onClose() }}
    >
      <motion.div
        initial={{ scale: 0.95, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} exit={{ scale: 0.95, opacity: 0 }}
        transition={{ type: 'spring', damping: 26, stiffness: 320 }}
        className="card-puffy w-full max-w-2xl max-h-[90vh] overflow-y-auto p-6 space-y-5"
      >
        {/* EN: Modal header. JA: モーダルヘッダー。 */}
        <div className="flex items-center justify-between">
          <h2 className="flex items-center gap-2 font-black text-gray-800 dark:text-white text-lg">
            <FolderOpen size={20} className="text-pastel-blue" />
            {t('transfer.modal_title')}
          </h2>
          <button onClick={onClose} className="p-1.5 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-bg text-gray-400">
            <X size={18} />
          </button>
        </div>

        {/* EN: Transfer target item summary. JA: 転送対象の概要表示。 */}
        <div className="rounded-2xl bg-pastel-blue/10 dark:bg-dream-bg p-4">
          <p className="text-xs font-black text-gray-500 dark:text-gray-400 mb-2">
            {t('transfer.modal_targets', { count: paths.length })}
          </p>
          <ul className="max-h-28 overflow-y-auto space-y-1">
            {paths.map(p => (
              <li key={p} className="truncate font-mono text-xs text-gray-600 dark:text-gray-300">{p}</li>
            ))}
          </ul>
        </div>

        {/* EN: Transfer mode selection (copy or move). JA: 転送種別（コピー/移動）選択。 */}
        <div>
          <p className="mb-2 text-xs font-black text-gray-500 dark:text-gray-400">{t('transfer.operation_label')}</p>
          <div className="flex gap-2">
            <button
              onClick={() => setOperation('copy')}
              className={`flex flex-1 items-center justify-center gap-2 rounded-2xl px-4 py-2.5 text-sm font-bold transition-all ${operation === 'copy' ? 'bg-pastel-blue text-blue-800 shadow-puffy' : 'bg-gray-100 text-gray-500 dark:bg-dream-surface dark:text-gray-400'}`}
            >
              <Copy size={16} /> {t('transfer.copy_btn_label')}
            </button>
            <button
              onClick={() => setOperation('move')}
              className={`flex flex-1 items-center justify-center gap-2 rounded-2xl px-4 py-2.5 text-sm font-bold transition-all ${operation === 'move' ? 'bg-pastel-pink text-pink-800 shadow-puffy-pink' : 'bg-gray-100 text-gray-500 dark:bg-dream-surface dark:text-gray-400'}`}
            >
              <MoveRight size={16} /> {t('transfer.move_btn_label')}
            </button>
          </div>
        </div>

        {/* EN: Target server selection. JA: 転送先サーバー選択。 */}
        <div>
          <p className="mb-2 text-xs font-black text-gray-500 dark:text-gray-400">{t('transfer.dest_server_label')}</p>
          {servers === null ? (
            <div className={`${inputCls} text-gray-400`}>{t('common.loading')}</div>
          ) : servers.length === 0 ? (
            <div className="rounded-2xl border-2 border-amber-200 bg-amber-50 p-3 text-xs font-semibold text-amber-700 dark:border-amber-900/40 dark:bg-amber-900/10 dark:text-amber-300">
              {t('transfer.no_eligible_servers')}
            </div>
          ) : (
            <select value={destServerId} onChange={e => setDestServerId(e.target.value)} className={inputCls}>
              <option value="">{t('transfer.select_server')}</option>
              {servers.map(s => (
                <option key={s.id} value={s.id}>{s.display_name || s.name}</option>
              ))}
            </select>
          )}
        </div>

        {/* EN: Destination directory browser. JA: 転送先ディレクトリブラウザー。 */}
        {destServerId && (
          <div>
            <p className="mb-2 text-xs font-black text-gray-500 dark:text-gray-400">{t('transfer.dest_dir_label')}</p>
            {/* EN: Breadcrumb navigation. JA: パンくずリスト表示。 */}
            <div className="mb-2 flex flex-wrap items-center gap-1 text-xs font-bold text-gray-500 dark:text-gray-300">
              <button onClick={() => loadDestDir(destServerId, '')} className="flex items-center gap-1 rounded-lg px-2 py-1 hover:bg-pastel-blue/20 dark:hover:bg-dream-bg">
                <Home size={12} /> {destServer?.display_name || destServer?.name}
              </button>
              {breadcrumbs.map((seg, i) => (
                <span key={i} className="flex items-center gap-1">
                  <ChevronRight size={12} className="text-gray-300" />
                  <button
                    onClick={() => loadDestDir(destServerId, breadcrumbs.slice(0, i + 1).join('/'))}
                    className="rounded-lg px-2 py-1 hover:bg-pastel-blue/20 dark:hover:bg-dream-bg"
                  >
                    {seg}
                  </button>
                </span>
              ))}
            </div>
            {/* EN: Folder-only directory listing. JA: フォルダのみの一覧表示。 */}
            <div className="max-h-48 overflow-y-auto rounded-2xl border-2 border-pastel-blue/30 dark:border-dream-border">
              {destDir && (
                <button
                  onClick={() => loadDestDir(destServerId, breadcrumbs.slice(0, -1).join('/'))}
                  className="flex w-full items-center gap-2 border-b border-gray-100 px-4 py-2.5 text-sm font-bold text-gray-500 hover:bg-pastel-blue/10 dark:border-dream-border dark:text-gray-300 dark:hover:bg-dream-bg"
                >
                  <ArrowLeft size={14} /> ..
                </button>
              )}
              {destLoading ? (
                <p className="px-4 py-6 text-center text-xs font-bold text-gray-400">{t('common.loading')}</p>
              ) : destDirs.length === 0 ? (
                <p className="px-4 py-6 text-center text-xs font-bold text-gray-400">{t('transfer.dest_empty_dir')}</p>
              ) : destDirs.map(d => (
                <button
                  key={d.path}
                  onClick={() => loadDestDir(destServerId, d.path)}
                  className="flex w-full items-center gap-2 border-b border-gray-100 px-4 py-2.5 text-left text-sm font-bold text-gray-700 last:border-b-0 hover:bg-pastel-blue/10 dark:border-dream-border dark:text-gray-200 dark:hover:bg-dream-bg"
                >
                  <Folder size={15} className="flex-shrink-0 text-yellow-500" />
                  <span className="truncate">{d.name}</span>
                  <ChevronRight size={13} className="ml-auto flex-shrink-0 text-gray-300" />
                </button>
              ))}
            </div>
            {/* EN: Currently selected destination path. JA: 現在選択中の転送先パス。 */}
            <p className="mt-2 flex items-center gap-1.5 text-xs font-bold text-blue-500">
              <ShieldCheck size={13} />
              {t('transfer.dest_current_dir', { path: destDir || t('transfer.dest_root') })}
            </p>
          </div>
        )}

        {/* EN: Execution action button. JA: 転送実行ボタン。 */}
        <button
          onClick={handleExecute}
          disabled={!destServerId || paths.length === 0 || starting}
          className={`w-full rounded-2xl py-3.5 text-base font-black flex items-center justify-center gap-2 disabled:opacity-50 transition-all ${operation === 'copy' ? 'btn-puffy text-gray-700' : 'btn-puffy btn-puffy-pink text-gray-700'}`}
        >
          {operation === 'copy'
            ? <><Copy size={18} /> {t('transfer.execute_copy')}</>
            : <><MoveRight size={18} /> {t('transfer.execute_move')}</>}
        </button>
      </motion.div>

      {/* EN: Conflict resolution configuration modal. JA: 競合解決設定モーダル。 */}
      <AnimatePresence>
        {conflicts && (
          <motion.div
            initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            className="fixed inset-0 z-[70] flex items-center justify-center bg-black/50 p-4"
          >
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} exit={{ scale: 0.95, opacity: 0 }}
              className="card-puffy w-full max-w-lg p-6 space-y-4"
            >
              <h3 className="flex items-center gap-2 font-black text-gray-800 dark:text-white">
                <AlertTriangle size={18} className="text-amber-500" />
                {t('transfer.conflict_title')}
              </h3>
              <p className="text-xs font-semibold text-gray-500 dark:text-gray-400">
                {t('transfer.conflict_body', { count: conflicts.length })}
              </p>
              <ul className="max-h-24 overflow-y-auto rounded-xl bg-gray-50 p-2 dark:bg-dream-bg">
                {conflicts.map(n => (
                  <li key={n} className="truncate font-mono text-xs text-gray-600 dark:text-gray-300">{n}</li>
                ))}
              </ul>
              <div className="space-y-2">
                {strategyMeta.map(meta => (
                  <button
                    key={meta.key}
                    onClick={() => setStrategy(meta.key)}
                    className={`w-full rounded-2xl border-2 p-3 text-left transition-all ${strategy === meta.key ? 'border-pastel-blue bg-pastel-blue/15 dark:bg-dream-bg' : 'border-gray-100 dark:border-dream-border'}`}
                  >
                    <p className="text-sm font-black text-gray-700 dark:text-white">{t(meta.labelKey)}</p>
                    <p className="mt-0.5 text-[11px] font-semibold text-gray-400">{t(meta.descKey)}</p>
                  </button>
                ))}
              </div>
              <div className="flex gap-2">
                <button onClick={() => setConflicts(null)} className="flex-1 rounded-2xl bg-gray-100 py-2.5 text-sm font-bold text-gray-500 dark:bg-dream-surface dark:text-gray-300">
                  {t('common.back')}
                </button>
                <button
                  onClick={() => { setConflicts(null); setConfirming(true) }}
                  className="btn-puffy flex-1 rounded-2xl py-2.5 text-sm font-black text-gray-700"
                >
                  {t('common.confirm')}
                </button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* EN: Final confirmation dialog preventing accidental moves. JA: 誤操作防止の最終確認モーダル。 */}
      <AnimatePresence>
        {confirming && (
          <motion.div
            initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            className="fixed inset-0 z-[70] flex items-center justify-center bg-black/50 p-4"
          >
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} exit={{ scale: 0.95, opacity: 0 }}
              className="card-puffy w-full max-w-lg p-6 space-y-4"
            >
              <h3 className="flex items-center gap-2 font-black text-gray-800 dark:text-white">
                <AlertTriangle size={18} className="text-amber-500" />
                {t('transfer.confirm_title')}
              </h3>
              <p className="text-xs font-semibold text-gray-500 dark:text-gray-400">{t('transfer.confirm_body')}</p>
              <dl className="space-y-2 rounded-2xl bg-gray-50 p-4 text-xs dark:bg-dream-bg">
                <div className="flex justify-between gap-3">
                  <dt className="font-black text-gray-500 dark:text-gray-400">{t('transfer.confirm_operation')}</dt>
                  <dd className="font-bold text-gray-700 dark:text-gray-200">
                    {operation === 'copy' ? t('transfer.copy_btn_label') : t('transfer.move_btn_label')}
                  </dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="font-black text-gray-500 dark:text-gray-400">{t('transfer.confirm_source')}</dt>
                  <dd className="truncate font-bold text-gray-700 dark:text-gray-200">{sourceServerName}</dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="font-black text-gray-500 dark:text-gray-400">{t('transfer.confirm_destination')}</dt>
                  <dd className="truncate font-bold text-gray-700 dark:text-gray-200">
                    <Server size={11} className="mr-1 inline" />
                    {destServer?.display_name || destServer?.name} : {destDir || t('transfer.dest_root')}
                  </dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="font-black text-gray-500 dark:text-gray-400">{t('transfer.confirm_conflict')}</dt>
                  <dd className="font-bold text-gray-700 dark:text-gray-200">
                    {t(strategyMeta.find(m => m.key === strategy)!.labelKey)}
                  </dd>
                </div>
                <div>
                  <dt className="mb-1 font-black text-gray-500 dark:text-gray-400">
                    {t('transfer.modal_targets', { count: paths.length })}
                  </dt>
                  <dd>
                    <ul className="max-h-24 space-y-0.5 overflow-y-auto">
                      {paths.map(p => (
                        <li key={p} className="truncate font-mono text-gray-600 dark:text-gray-300">{p}</li>
                      ))}
                    </ul>
                  </dd>
                </div>
              </dl>
              <div className="flex gap-2">
                <button
                  onClick={() => setConfirming(false)}
                  disabled={starting}
                  className="flex-1 rounded-2xl bg-gray-100 py-2.5 text-sm font-bold text-gray-500 disabled:opacity-50 dark:bg-dream-surface dark:text-gray-300"
                >
                  {t('common.cancel')}
                </button>
                <button
                  onClick={handleStart}
                  disabled={starting}
                  className="btn-puffy flex-1 rounded-2xl py-2.5 text-sm font-black text-gray-700 disabled:opacity-50"
                >
                  {starting ? t('transfer.processing') : t('transfer.confirm_execute')}
                </button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  )
}
