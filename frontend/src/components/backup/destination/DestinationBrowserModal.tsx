'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Remote directory picker modal browsing destination folders with breadcrumbs and error mapping.
 * JA: パンくずリストとエラー翻訳を備えたリモート保存先ディレクトリ選択用ブラウザーモーダル。
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import {
  ArrowUp,
  Check,
  ChevronRight,
  File as FileIcon,
  Folder,
  FolderOpen,
  Loader2,
  RefreshCcw,
  Search,
  ShieldAlert,
  X,
} from 'lucide-react'
import toast from 'react-hot-toast'

import { backupDestApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import { BackupStorageType, BackupStorageTarget, BrowseResult, RemoteEntry } from '@/types'
import { canBrowseDestination, isOAuthType, SECRET_MASK } from '@/lib/authState'
import { useI18n } from '@/contexts/I18nContext'
import { useStorageTypeLabel } from '@/components/backup/destination/DestinationForms'

interface Props {
  open: boolean
  onClose: () => void
  /**
   * EN: Real path or ID alongside human-readable display path.
   * JA: 実体パス/ID および人間可読な表示パス。
   */
  onConfirm: (path: string, displayPath?: string) => void
  storageType: BackupStorageType
  credentials: Record<string, any>
  initialPath?: string
  title?: string

  /**
   * EN: Server, profile, and target identifiers for persisted destinations.
   * JA: 保存済みプロファイル保存先をブラウズするための識別子群。
   */
  serverId?: string
  profileId?: string
  targetId?: string
  /**
   * EN: Target metadata for token presence evaluation.
   * JA: トークン存在判定等に用いるターゲットメタデータ。
   */
  target?: BackupStorageTarget
}

const INPUT =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-bg dark:text-white'

/**
 * EN: Normalizes backend error details into localized translation keys.
 * JA: バックエンドから返却されたエラー詳細を多言語翻訳キーに正規化します。
 */
function humanizeBackendErrorKey(raw: string, storageType: BackupStorageType): string {
  const s = (raw || '').toString().trim()
  if (!s) return 'backup.destination.browserFetchFail'
  // バックエンドが既に i18n キーを返してきていればそれを使う
  if (s.startsWith('i18n:')) {
    return s.slice('i18n:'.length).split('?')[0]
  }
  if (s === "'access_token'" || s.includes('access_token')) {
    return 'backup.destination.browserAccessTokenMissing'
  }
  if (s.includes('token expired') || s.includes('401')) {
    return 'backup.destination.browserTokenExpired'
  }
  if (isOAuthType(storageType) && s.includes('401')) {
    return 'backup.destination.browserOauthFail'
  }
  if (s.toLowerCase().includes('destination not found')) {
    return 'backup.destination.browserDestinationNotFound'
  }
  // ASCII codec エラーが UI に漏れた場合の救済表示
  if (s.toLowerCase().includes('ascii') && s.toLowerCase().includes('codec')) {
    return 'backup.destination.browserAccessTokenMissing'
  }
  return ''
}

/**
 * EN: Strips masked credential values for ad-hoc directory browsing.
 * JA: ad-hoc ディレクトリ参照用にマスク済み認証情報を除外します。
 */
function stripMaskedSecrets(creds: Record<string, any>): Record<string, any> {
  const out: Record<string, any> = {}
  for (const [k, v] of Object.entries(creds || {})) {
    if (v === SECRET_MASK) continue
    out[k] = v
  }
  return out
}

export default function DestinationBrowserModal({
  open,
  onClose,
  onConfirm,
  storageType,
  credentials,
  initialPath = '',
  title,
  serverId,
  profileId,
  targetId,
  target,
}: Props) {
  const { t } = useI18n()
  const storageTypeLabel = useStorageTypeLabel()
  const [path, setPath] = useState<string>(initialPath || '')
  const [data, setData] = useState<BrowseResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string>('')
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState<string>(initialPath || '')
  const [selectedDisplayPath, setSelectedDisplayPath] = useState<string>('')
  const historyRef = useRef<string[]>([])

  // EN: True if target belongs to a persisted profile.
  // JA: 保存済みプロファイル所属ターゲットの場合は true。
  const useSaved = !!(serverId && profileId && targetId)

  const preflightError = useMemo<string>(() => {
    if (!open) return ''
    if (!canBrowseDestination(storageType, credentials, target)) {
      if (isOAuthType(storageType)) {
        return t('backup.destination.browserOauthMissingToken')
      }
      if (storageType === 's3') {
        return t('backup.destination.browserS3Missing')
      }
      return t('backup.destination.browserGenericMissing')
    }
    return ''
  }, [open, storageType, credentials, target, t])

  // EN: Override target metadata sent to browseSaved endpoint.
  // JA: 未保存ターゲットでもブラウズ可能にするためバックエンドへ送る override 情報。
  const buildOverrideTarget = useCallback(
    () => ({
      storage_type: storageType,
      credentials: credentials || {},
      remote_path: initialPath || target?.remote_path || target?.root_path_or_id || '',
      root_path_or_id: initialPath || target?.root_path_or_id || target?.remote_path || '',
      name: target?.name,
    }),
    [storageType, credentials, initialPath, target],
  )

  const load = useCallback(
    async (targetPath: string, searchText = '') => {
      if (preflightError) return
      setLoading(true)
      setError('')
      try {
        let res: any
        if (useSaved && serverId && profileId && targetId) {
          // EN: Always pass `override_target` so unsaved or draft targets can be browsed consistently.
          // JA: DB スナップショット外のターゲットでもブラウズできるよう `override_target` を送信する。
          try {
            res = await backupDestApi.browseSaved(serverId, profileId, targetId, {
              path: targetPath || null,
              search: searchText || null,
              override_target: buildOverrideTarget(),
            })
          } catch (savedErr: any) {
            // EN: Fall back to ad-hoc browse when saved-destination lookup returns 404.
            // JA: 保存済み保存先の参照で 404 が返った場合は ad-hoc browse へフォールバックする。
            const detail =
              savedErr?.response?.data?.detail ||
              savedErr?.message ||
              ''
            const lowered = String(detail).toLowerCase()
            const is404 = savedErr?.response?.status === 404
            const isDestNotFound =
              lowered.includes('destination not found') ||
              lowered.includes('browserdestinationnotfound') ||
              detail === 'i18n:backup.destination.browserDestinationNotFound'
            if (!(is404 || isDestNotFound)) throw savedErr
            const safeCreds = stripMaskedSecrets(credentials)
            res = await backupDestApi.browse({
              type: storageType,
              credentials: safeCreds,
              remote_path: initialPath || '',
              path: targetPath || null,
              search: searchText || null,
            })
          }
        } else {
          // adhoc 経路: マスク済み credentials は除去してから送る。
          const safeCreds = stripMaskedSecrets(credentials)
          res = await backupDestApi.browse({
            type: storageType,
            credentials: safeCreds,
            remote_path: initialPath || '',
            path: targetPath || null,
            search: searchText || null,
          })
        }
        setData(res.data as BrowseResult)
      } catch (exc: any) {
        const raw = exc?.response?.data?.detail || exc?.message || t('backup.destination.browserFetchFail')
        const key = humanizeBackendErrorKey(String(raw), storageType)
        setError(key ? t(key) : extractErrorMessage(exc, t('backup.destination.browserFetchFail'), t))
        setData({ current: targetPath, parent: null, entries: [] })
      } finally {
        setLoading(false)
      }
    },
    [
      credentials,
      initialPath,
      storageType,
      preflightError,
      useSaved,
      serverId,
      profileId,
      targetId,
      buildOverrideTarget,
      t,
    ],
  )

  useEffect(() => {
    if (!open) return
    setPath(initialPath || '')
    setSelected(initialPath || '')
    setSelectedDisplayPath('')
    historyRef.current = []
    if (!preflightError) load(initialPath || '')
    else {
      setData({ current: '', parent: null, entries: [] })
      setLoading(false)
      setError('')
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, storageType, preflightError])

  const handleEnter = (entry: RemoteEntry) => {
    if (!entry.is_dir) return
    historyRef.current.push(path)
    setPath(entry.path)
    setSelected(entry.path)
    setSelectedDisplayPath(entry.display_path || entry.name || '')
    setSearch('')
    load(entry.path)
  }

  const handleUp = () => {
    const parent = data?.parent
    if (parent !== null && parent !== undefined) {
      historyRef.current.push(path)
      setPath(parent)
      setSelected(parent)
      setSelectedDisplayPath(data?.parent_display_path || '')
      load(parent)
    } else if (historyRef.current.length > 0) {
      const prev = historyRef.current.pop()!
      setPath(prev)
      setSelected(prev)
      setSelectedDisplayPath('')
      load(prev)
    }
  }

  const handleRefresh = () => load(path, search)
  const handleSearchSubmit = () => {
    load(path, search)
  }

  const handleConfirm = () => {
    const finalPath = selected || path
    if (!finalPath) {
      toast.error(t('backup.destination.browserSelectFirst'))
      return
    }
    const displayPath = selectedDisplayPath || data?.current_display_path || ''
    onConfirm(finalPath, displayPath)
    onClose()
  }

  const currentDisplayPath = data?.current_display_path || ''
  const currentBrowsePath = data?.current || path

  const breadcrumbs = useMemo(
    () => buildBreadcrumbs(currentDisplayPath, currentBrowsePath),
    [currentDisplayPath, currentBrowsePath],
  )

  if (!open) return null

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-[60] flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm"
      onClick={(ev) => ev.target === ev.currentTarget && onClose()}
    >
      <motion.div
        initial={{ scale: 0.94, y: 16 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.94, y: 16 }}
        className="card-puffy relative flex max-h-[88vh] w-full max-w-4xl flex-col p-0"
      >
        <div className="flex items-center justify-between gap-3 border-b border-pastel-blue/30 px-6 py-4 dark:border-dream-border">
          <div className="flex items-center gap-3">
            <FolderOpen size={18} className="text-pink-400" />
            <div>
              <h3 className="text-base font-black text-gray-800 dark:text-white">
                {title || t('backup.destination.browserTitle')}
              </h3>
              <p className="text-xs text-gray-400">
                {t('backup.destination.browserSubtitle', { type: storageTypeLabel(storageType) })}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-2xl p-2 text-gray-400 transition hover:bg-white/60 dark:hover:bg-dream-surface"
          >
            <X size={18} />
          </button>
        </div>

        {preflightError ? (
          <div className="flex flex-1 flex-col items-center justify-center px-6 py-16 text-center">
            <ShieldAlert size={36} className="mb-3 text-amber-500" />
            <h4 className="mb-2 text-base font-black text-gray-800 dark:text-white">
              {t('backup.destination.browserUnavailable')}
            </h4>
            <p className="max-w-md text-sm text-gray-600 dark:text-gray-300">{preflightError}</p>
            <button
              type="button"
              onClick={onClose}
              className="mt-6 inline-flex items-center gap-1 rounded-2xl bg-gradient-to-r from-pastel-blue to-pastel-pink px-5 py-2.5 text-sm font-black text-gray-700 shadow-btn"
            >
              {t('backup.destination.browserClose')}
            </button>
          </div>
        ) : (
          <>
            <div className="flex flex-wrap items-center gap-2 border-b border-pastel-blue/20 px-6 py-3 dark:border-dream-border">
              <button
                type="button"
                onClick={handleUp}
                className="inline-flex items-center gap-1 rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-xs font-black text-gray-600 transition hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-bg dark:text-gray-100"
                title={t('backup.destination.browserUp')}
              >
                <ArrowUp size={14} />
                {t('backup.destination.browserUp')}
              </button>
              <button
                type="button"
                onClick={handleRefresh}
                className="inline-flex items-center gap-1 rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-xs font-black text-gray-600 transition hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-bg dark:text-gray-100"
                title={t('backup.destination.browserRefresh')}
              >
                <RefreshCcw size={14} />
                {t('backup.destination.browserRefresh')}
              </button>

              <div className="flex flex-1 items-center gap-2 min-w-[12rem]" role="search">
                <div className="relative flex-1">
                  <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
                  <input
                    value={search}
                    onChange={(ev) => setSearch(ev.target.value)}
                    onKeyDown={(ev) => {
                      if (ev.key === 'Enter') {
                        ev.preventDefault()
                        ev.stopPropagation()
                        handleSearchSubmit()
                      }
                    }}
                    placeholder={t('backup.destination.browserSearchPlaceholder')}
                    className={`${INPUT} pl-9`}
                  />
                </div>
                <button
                  type="button"
                  onClick={handleSearchSubmit}
                  className="rounded-2xl bg-gradient-to-r from-pastel-blue to-pastel-pink px-4 py-2 text-xs font-black text-gray-700 shadow-btn"
                >
                  {t('backup.destination.browserSearch')}
                </button>
              </div>
            </div>

            {/* EN: Horizontally scrollable breadcrumb bar keeping `/` separators single-line on narrow viewports.
                JA: モバイルでも `/` 区切りのパス全長を読み取れるよう横スクロール可能 (`flex-nowrap` + `overflow-x-auto`) にする。 */}
            <div
              className="flex flex-nowrap items-center gap-1 overflow-x-auto whitespace-nowrap border-b border-pastel-blue/20 px-4 py-2 text-xs text-gray-500 dark:border-dream-border dark:text-gray-300 sm:px-6"
              title={data?.current_display_path || data?.current || ''}
            >
              <span className="shrink-0 font-black text-gray-600 dark:text-gray-200">
                {t('backup.destination.browserPathLabel')}
              </span>
              {breadcrumbs.length === 0 ? (
                <span className="shrink-0">
                  {data?.current_display_path || data?.current || '/'}
                </span>
              ) : (
                breadcrumbs.map((crumb, i) => (
                  <span key={`${crumb.label}-${i}`} className="flex shrink-0 items-center gap-1">
                    {i > 0 && <ChevronRight size={12} className="text-gray-300" />}
                    <span className="rounded-lg px-1 text-gray-600 dark:text-gray-200">
                      {crumb.label || '/'}
                    </span>
                  </span>
                ))
              )}
            </div>

            <div className="flex-1 overflow-y-auto px-4 py-2">
              {loading ? (
                <div className="flex items-center justify-center gap-2 py-16 text-sm text-gray-400">
                  <Loader2 size={18} className="animate-spin" />
                  {t('backup.destination.browserLoading')}
                </div>
              ) : error ? (
                <div className="mx-4 my-6 rounded-2xl bg-red-50 px-4 py-3 text-sm font-bold text-red-600 dark:bg-red-500/10">
                  {error}
                </div>
              ) : !data || data.entries.length === 0 ? (
                <div className="py-16 text-center text-sm text-gray-400">
                  <Folder size={40} className="mx-auto mb-3 opacity-30" />
                  {t('backup.destination.browserEmpty')}
                </div>
              ) : (
                <ul className="grid grid-cols-1 gap-1 sm:grid-cols-2 lg:grid-cols-3">
                  {data.entries.map((entry) => (
                    <li key={entry.path}>
                      <button
                        type="button"
                        onDoubleClick={() => handleEnter(entry)}
                        onClick={() => {
                          if (entry.is_dir) {
                            setSelected(entry.path)
                            setSelectedDisplayPath(entry.display_path || entry.name || '')
                          }
                        }}
                        className={`flex w-full items-center gap-3 rounded-2xl border-2 px-3 py-2.5 text-left text-sm transition ${
                          selected === entry.path
                            ? 'border-pastel-pink bg-pastel-pink/20'
                            : 'border-transparent hover:border-pastel-blue/40 hover:bg-pastel-blue/10 dark:hover:bg-dream-surface/60'
                        } ${entry.is_dir ? 'cursor-pointer' : 'cursor-not-allowed opacity-60'}`}
                      >
                        {entry.is_dir ? (
                          <Folder size={16} className="shrink-0 text-yellow-400" />
                        ) : (
                          <FileIcon size={16} className="shrink-0 text-blue-400" />
                        )}
                        <span className="truncate font-bold text-gray-700 dark:text-gray-100">
                          {entry.name}
                        </span>
                        {entry.is_dir && (
                          <ChevronRight
                            size={14}
                            className="ml-auto text-gray-300"
                            onClick={(ev) => {
                              ev.stopPropagation()
                              handleEnter(entry)
                            }}
                          />
                        )}
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {/* EN: Responsive footer stacking vertically below `sm` so the scrollable selected path never overlaps buttons.
                JA: モバイル幅でパス表示と操作ボタンが重ならないよう `sm` 未満は縦積みとし、選択パスは横スクロールと `title` ツールチップで全文確認可能にする。 */}
            <div className="flex flex-col items-stretch gap-3 border-t border-pastel-blue/30 px-4 py-4 dark:border-dream-border sm:flex-row sm:items-center sm:justify-between sm:gap-4 sm:px-6">
              <div className="min-w-0 flex-1">
                <p className="text-[10px] font-black uppercase tracking-wide text-gray-400">
                  {t('backup.destination.browserSelected')}
                </p>
                {(() => {
                  const fullPath =
                    selectedDisplayPath
                    || data?.current_display_path
                    || (selected ? selected : '')
                  const placeholder = t('backup.destination.browserUnselected')
                  return (
                    <p
                      className="max-w-full overflow-x-auto whitespace-nowrap pb-1 text-sm font-bold text-gray-700 dark:text-gray-100"
                      title={fullPath || placeholder}
                      aria-label={fullPath || placeholder}
                      tabIndex={0}
                    >
                      {fullPath || placeholder}
                    </p>
                  )
                })()}
                {selected && (selectedDisplayPath || data?.current_display_path) && (
                  <p
                    className="max-w-full overflow-x-auto whitespace-nowrap pb-0.5 text-[10px] font-mono text-gray-400"
                    title={selected}
                    aria-label={t('backup.destination.rootIdHint', { id: selected })}
                    tabIndex={0}
                  >
                    {t('backup.destination.rootIdHint', { id: selected })}
                  </p>
                )}
                {/* EN: Mobile hint indicator. JA: モバイル表示向けの補助ヒント。 */}
                <p className="mt-0.5 text-[10px] text-gray-400 sm:hidden">
                  {t('backup.destination.browserSelectedScrollHint')}
                </p>
              </div>
              <div className="flex shrink-0 gap-2 self-stretch sm:self-auto">
                <button
                  type="button"
                  onClick={onClose}
                  className="flex-1 rounded-2xl border-2 border-gray-200 px-4 py-2.5 text-sm font-bold text-gray-500 transition hover:bg-gray-50 dark:border-dream-border dark:hover:bg-dream-surface sm:flex-initial sm:px-5"
                >
                  {t('backup.destination.browserCancel')}
                </button>
                <button
                  type="button"
                  onClick={handleConfirm}
                  disabled={!selected}
                  className="inline-flex flex-1 items-center justify-center gap-1 rounded-2xl bg-gradient-to-r from-pastel-blue to-pastel-pink px-4 py-2.5 text-sm font-black text-gray-700 shadow-btn transition hover:-translate-y-0.5 disabled:cursor-not-allowed disabled:opacity-50 sm:flex-initial sm:px-5"
                >
                  <Check size={14} />
                  {t('backup.destination.browserConfirm')}
                </button>
              </div>
            </div>
          </>
        )}
      </motion.div>
    </motion.div>
  )
}

/**
 * パンくずビルダー。
 *  - displayPath が指定されていれば " / " 区切りで分解 (Google Drive 用)。
 *  - 無ければ `/` または `\\` ベースで分解 (FTP / SMB / Local など)。
 */
function buildBreadcrumbs(displayPath: string, fallbackPath: string): { label: string; path: string }[] {
  if (displayPath) {
    const parts = displayPath.split(/\s*\/\s*/).filter(Boolean)
    let cursor = ''
    return parts.map((label) => {
      cursor = cursor ? `${cursor} / ${label}` : label
      return { label, path: cursor }
    })
  }
  const path = fallbackPath || ''
  if (!path) return []
  const isUnc = path.startsWith('\\\\')
  if (isUnc) {
    const parts = path.replace(/^\\+/, '').split('\\').filter(Boolean)
    const crumbs: { label: string; path: string }[] = []
    let cursor = '\\\\'
    parts.forEach((p, i) => {
      cursor = cursor + (i === 0 ? '' : '\\') + p
      crumbs.push({ label: p, path: cursor })
    })
    return crumbs
  }
  const sep = path.includes('\\') && !path.startsWith('/') ? '\\' : '/'
  const parts = path.split(sep).filter(Boolean)
  const crumbs: { label: string; path: string }[] = []
  if (path.startsWith('/')) crumbs.push({ label: '/', path: '/' })
  let cursor = path.startsWith('/') ? '' : ''
  parts.forEach((p) => {
    cursor = cursor + sep + p
    crumbs.push({ label: p, path: cursor.replace(/^\/+/, '/') })
  })
  return crumbs
}
