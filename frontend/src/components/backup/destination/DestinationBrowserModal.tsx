'use client'
/**
 * 保存先ディレクトリ選択のためのファイルマネージャー風モーダル。
 *
 * 修正 (今回):
 *  (A) 不具合 ② / Google Drive のパスが folderId のままになる:
 *      - サーバーから返る `current_display_path` / `parent_display_path` を使い、
 *        パンくず・現在位置・選択済みフォルダを **人間可読** にする。
 *      - `onConfirm(path, displayPath)` で表示パスも親へ返す
 *        (以前は path のみを渡していたため `root_display_path` が永続化できなかった)。
 *      - 子要素の display_path をクリック時に保持する `selectedDisplayPath` を追加。
 *        以前は未宣言の `setSelectedDisplay(...)` を呼んで JS ランタイムエラーで
 *        モーダルが壊れていた。
 *
 *  (B) 不具合 ① / フォルダ選択の ASCII codec エラー:
 *      - 編集画面では credentials がマスク (`••••••••`) になっているため、
 *        adhoc browse に送ると httpx 側で
 *        `Authorization: Bearer ••••••••` を作って ASCII codec エラーを起こす。
 *      - serverId / profileId / targetId が指定されている場合は、
 *        **保存済み destination 用の browse 端点 (`browseSaved`) を使用** し、
 *        DB の真の credentials でブラウズする。
 *      - 新規 (profileId 不明) の場合は従来どおり adhoc browse、
 *        ただしマスク済みクレデンシャルは送信前に除去する。
 *
 *  (C) 不具合 ⑨ 関連: 文言は i18n キー化。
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
import { BackupStorageType, BackupStorageTarget, BrowseResult, RemoteEntry } from '@/types'
import { canBrowseDestination, isOAuthType, SECRET_MASK } from '@/lib/authState'
import { useI18n } from '@/contexts/I18nContext'
import { useStorageTypeLabel } from '@/components/backup/destination/DestinationForms'

interface Props {
  open: boolean
  onClose: () => void
  /** path = folder ID (実体)、displayPath = 人間可読パス */
  onConfirm: (path: string, displayPath?: string) => void
  storageType: BackupStorageType
  credentials: Record<string, any>
  initialPath?: string
  title?: string

  /** 修正: 保存済みプロファイル所属ターゲットの場合、これらが渡されると
   *        adhoc browse ではなく `browseSaved` で DB credentials を使う。 */
  serverId?: string
  profileId?: string
  targetId?: string
  /** target metadata (has_access_token 等の判定に使う) */
  target?: BackupStorageTarget
}

const INPUT =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-bg dark:text-white'

function humanizeBackendErrorKey(raw: string, storageType: BackupStorageType): string {
  const s = (raw || '').toString().trim()
  if (!s) return 'backup.destination.browserFetchFail'
  if (s === "'access_token'" || s.includes('access_token')) {
    return 'backup.destination.browserAccessTokenMissing'
  }
  if (s.includes('token expired') || s.includes('401')) {
    return 'backup.destination.browserTokenExpired'
  }
  if (isOAuthType(storageType) && s.includes('401')) {
    return 'backup.destination.browserOauthFail'
  }
  // ASCII codec エラーが UI に漏れた場合の救済表示
  if (s.toLowerCase().includes('ascii') && s.toLowerCase().includes('codec')) {
    return 'backup.destination.browserAccessTokenMissing'
  }
  return ''
}

/**
 * 修正 (不具合 ①): credentials から `••••••••` マスクを取り除く。
 * adhoc browse はマスクを実値として送ってしまうと破滅するため、サーバーへ送る前に除去する。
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
  /**
   * 修正: フォルダ選択中の human-readable path を保持する。
   * 以前は同名 setter (`setSelectedDisplay`) が未宣言で ReferenceError を起こしていた。
   */
  const [selectedDisplayPath, setSelectedDisplayPath] = useState<string>('')
  const historyRef = useRef<string[]>([])

  /** 「DB から読める保存済み」とみなせるか — has_access_token があれば picker を許可する。 */
  const useSaved = !!(serverId && profileId && targetId)

  const preflightError = useMemo<string>(() => {
    if (!open) return ''
    // useSaved の場合はサーバー側で credentials を組み立てるので skip 可。
    if (useSaved) return ''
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
  }, [open, storageType, credentials, target, useSaved, t])

  const load = useCallback(
    async (targetPath: string, searchText = '') => {
      if (preflightError) return
      setLoading(true)
      setError('')
      try {
        let res: any
        if (useSaved && serverId && profileId && targetId) {
          res = await backupDestApi.browseSaved(serverId, profileId, targetId, {
            path: targetPath || null,
            search: searchText || null,
          })
        } else {
          // 修正 (不具合 ①): adhoc にマスクは送らない。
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
        setError(key ? t(key) : String(raw))
        setData({ current: targetPath, parent: null, entries: [] })
      } finally {
        setLoading(false)
      }
    },
    [credentials, initialPath, storageType, preflightError, useSaved, serverId, profileId, targetId, t],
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
      // 親への display path はサーバー側 `parent_display_path` を採用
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
    // 修正 (不具合 ②): displayPath を呼び出し元に渡す。
    //   selectedDisplayPath が空のときは current_display_path を使う。
    const displayPath = selectedDisplayPath || data?.current_display_path || ''
    onConfirm(finalPath, displayPath)
    onClose()
  }

  /**
   * 修正 (不具合 ②): パンくずは display_path 優先で組み立てる。
   *   `current_display_path` が "My Drive / backups / server1" のような形で来るので
   *   " / " 区切りで分解する (Google Drive 表示用)。
   *   それ以外 (FTP/SMB/Local 等) は従来の `/` ベースで組み立てる。
   */
  const breadcrumbs = useMemo(
    () => buildBreadcrumbs(data?.current_display_path || '', data?.current || path),
    [data?.current_display_path, data?.current, path],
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

            {/* Breadcrumb */}
            <div className="flex flex-wrap items-center gap-1 border-b border-pastel-blue/20 px-6 py-2 text-xs text-gray-500 dark:border-dream-border dark:text-gray-300">
              <span className="font-black text-gray-600 dark:text-gray-200">
                {t('backup.destination.browserPathLabel')}
              </span>
              {breadcrumbs.length === 0 ? (
                <span className="break-all">
                  {data?.current_display_path || data?.current || '/'}
                </span>
              ) : (
                breadcrumbs.map((crumb, i) => (
                  <span key={`${crumb.label}-${i}`} className="flex items-center gap-1">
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
                            // 修正: human-readable path を確実に保持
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

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-pastel-blue/30 px-6 py-4 dark:border-dream-border">
              <div className="min-w-0 flex-1">
                <p className="text-[10px] font-black uppercase tracking-wide text-gray-400">
                  {t('backup.destination.browserSelected')}
                </p>
                {/* 修正 (不具合 ②): 選択中の表示は人間可読パスを優先する。
                     folder ID は内部識別子として小さく併記。 */}
                <p className="truncate text-sm font-bold text-gray-700 dark:text-gray-100">
                  {selectedDisplayPath
                    || data?.current_display_path
                    || (selected ? selected : t('backup.destination.browserUnselected'))}
                </p>
                {selected && (selectedDisplayPath || data?.current_display_path) && (
                  <p className="truncate text-[10px] font-mono text-gray-400">
                    {t('backup.destination.rootIdHint', { id: selected })}
                  </p>
                )}
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={onClose}
                  className="rounded-2xl border-2 border-gray-200 px-5 py-2.5 text-sm font-bold text-gray-500 transition hover:bg-gray-50 dark:border-dream-border dark:hover:bg-dream-surface"
                >
                  {t('backup.destination.browserCancel')}
                </button>
                <button
                  type="button"
                  onClick={handleConfirm}
                  disabled={!selected}
                  className="inline-flex items-center gap-1 rounded-2xl bg-gradient-to-r from-pastel-blue to-pastel-pink px-5 py-2.5 text-sm font-black text-gray-700 shadow-btn transition hover:-translate-y-0.5 disabled:cursor-not-allowed disabled:opacity-50"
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
 * 修正: パンくずビルダー。
 *  - displayPath が指定されていれば " / " 区切りで分解する (Google Drive 用)。
 *  - 無ければ従来通り `/` または `\\` ベースで分解する。
 */
function buildBreadcrumbs(displayPath: string, fallbackPath: string): { label: string; path: string }[] {
  if (displayPath) {
    const parts = displayPath.split(/\s*\/\s*/).filter(Boolean)
    let cursor = ''
    return parts.map((label, index) => {
      cursor = cursor ? `${cursor} / ${label}` : label
      // path は表示用なので、ここでは ID を持たず label を返す。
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
