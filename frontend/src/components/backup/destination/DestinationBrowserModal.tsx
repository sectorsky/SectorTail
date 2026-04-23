'use client'
/**
 * 保存先ディレクトリ選択のためのファイルマネージャー風モーダル。
 *
 * 要件:
 *   - 保存先プロトコルごとに、接続情報を元にフォルダ一覧を取得して階層表示する。
 *   - 既存の Sector-Tail ファイルマネージャー (`FileManager`) と視覚的・操作的に揃える。
 *   - 狭いモーダルではなく、独立した「エクスプローラー風」ポップアップを表示する。
 *   - パンくず / 上位ディレクトリへの戻り / 名前検索 / フォルダ選択 / 選択・キャンセル のボタン群を含める。
 *   - 確定はフォルダに対してのみ。ファイルは選択不可 (表示はしてよい)。
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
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
  X,
} from 'lucide-react'
import toast from 'react-hot-toast'

import { backupDestApi } from '@/lib/api'
import { BackupStorageType, BrowseResult, RemoteEntry } from '@/types'

interface Props {
  open: boolean
  onClose: () => void
  onConfirm: (path: string) => void
  storageType: BackupStorageType
  /** ピッカーが使用する認証情報 (フォーム上の編集中の値) */
  credentials: Record<string, any>
  /** 初期表示するパス (未指定ならルート) */
  initialPath?: string
  title?: string
}

const INPUT =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-bg dark:text-white'

export default function DestinationBrowserModal({
  open,
  onClose,
  onConfirm,
  storageType,
  credentials,
  initialPath = '',
  title,
}: Props) {
  const [path, setPath] = useState<string>(initialPath || '')
  const [data, setData] = useState<BrowseResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string>('')
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState<string>(initialPath || '')
  const historyRef = useRef<string[]>([])

  const load = useCallback(async (target: string, searchText = '') => {
    setLoading(true)
    setError('')
    try {
      const res = await backupDestApi.browse({
        type: storageType,
        credentials,
        remote_path: initialPath || '',
        path: target || null,
        search: searchText || null,
      })
      setData(res.data as BrowseResult)
    } catch (exc: any) {
      const msg = exc?.response?.data?.detail || exc?.message || 'ディレクトリ一覧の取得に失敗しました'
      setError(msg)
      setData({ current: target, parent: null, entries: [] })
    } finally {
      setLoading(false)
    }
  }, [credentials, initialPath, storageType])

  // 初回および path 変更時に再読込
  useEffect(() => {
    if (!open) return
    setPath(initialPath || '')
    setSelected(initialPath || '')
    historyRef.current = []
    load(initialPath || '')
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, storageType])

  const handleEnter = (entry: RemoteEntry) => {
    if (!entry.is_dir) return
    historyRef.current.push(path)
    setPath(entry.path)
    setSelected(entry.path)
    setSearch('')
    load(entry.path)
  }

  const handleUp = () => {
    const parent = data?.parent
    if (parent !== null && parent !== undefined) {
      historyRef.current.push(path)
      setPath(parent)
      setSelected(parent)
      load(parent)
    } else if (historyRef.current.length > 0) {
      const prev = historyRef.current.pop()!
      setPath(prev)
      setSelected(prev)
      load(prev)
    }
  }

  const handleRefresh = () => load(path, search)
  const handleSearchSubmit = (ev: React.FormEvent) => {
    ev.preventDefault()
    load(path, search)
  }

  const handleConfirm = () => {
    const finalPath = selected || path
    if (!finalPath) {
      toast.error('フォルダを選択してください')
      return
    }
    onConfirm(finalPath)
    onClose()
  }

  const breadcrumbs = useMemo(() => buildBreadcrumbs(data?.current || path), [data?.current, path])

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
        {/* Header */}
        <div className="flex items-center justify-between gap-3 border-b border-pastel-blue/30 px-6 py-4 dark:border-dream-border">
          <div className="flex items-center gap-3">
            <FolderOpen size={18} className="text-pink-400" />
            <div>
              <h3 className="text-base font-black text-gray-800 dark:text-white">
                {title || '保存先フォルダを選択'}
              </h3>
              <p className="text-xs text-gray-400">{storageTypeLabel(storageType)} から保存先フォルダを選んでください</p>
            </div>
          </div>
          <button onClick={onClose} className="rounded-2xl p-2 text-gray-400 transition hover:bg-white/60 dark:hover:bg-dream-surface">
            <X size={18} />
          </button>
        </div>

        {/* Toolbar */}
        <div className="flex flex-wrap items-center gap-2 border-b border-pastel-blue/20 px-6 py-3 dark:border-dream-border">
          <button
            type="button"
            onClick={handleUp}
            className="inline-flex items-center gap-1 rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-xs font-black text-gray-600 transition hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-bg dark:text-gray-100"
            title="一階層上へ"
          >
            <ArrowUp size={14} />
            上へ
          </button>
          <button
            type="button"
            onClick={handleRefresh}
            className="inline-flex items-center gap-1 rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-xs font-black text-gray-600 transition hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-bg dark:text-gray-100"
            title="再読み込み"
          >
            <RefreshCcw size={14} />
            更新
          </button>

          <form onSubmit={handleSearchSubmit} className="flex flex-1 items-center gap-2 min-w-[12rem]">
            <div className="relative flex-1">
              <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
              <input
                value={search}
                onChange={(ev) => setSearch(ev.target.value)}
                placeholder="名前で検索 (ワイルドカード *, ? も可)"
                className={`${INPUT} pl-9`}
              />
            </div>
            <button
              type="submit"
              className="rounded-2xl bg-gradient-to-r from-pastel-blue to-pastel-pink px-4 py-2 text-xs font-black text-gray-700 shadow-btn"
            >
              検索
            </button>
          </form>
        </div>

        {/* Breadcrumb */}
        <div className="flex flex-wrap items-center gap-1 border-b border-pastel-blue/20 px-6 py-2 text-xs text-gray-500 dark:border-dream-border dark:text-gray-300">
          <span className="font-black text-gray-600 dark:text-gray-200">パス:</span>
          {breadcrumbs.length === 0 ? (
            <span className="font-mono break-all">{data?.current || '/'}</span>
          ) : (
            breadcrumbs.map((crumb, i) => (
              <span key={`${crumb.path}-${i}`} className="flex items-center gap-1">
                {i > 0 && <ChevronRight size={12} className="text-gray-300" />}
                <button
                  type="button"
                  onClick={() => {
                    historyRef.current.push(path)
                    setPath(crumb.path)
                    setSelected(crumb.path)
                    load(crumb.path)
                  }}
                  className="rounded-lg px-1 font-mono text-gray-600 transition hover:bg-pastel-blue/20 dark:text-gray-200"
                >
                  {crumb.label || '/'}
                </button>
              </span>
            ))
          )}
        </div>

        {/* List */}
        <div className="flex-1 overflow-y-auto px-4 py-2">
          {loading ? (
            <div className="flex items-center justify-center gap-2 py-16 text-sm text-gray-400">
              <Loader2 size={18} className="animate-spin" />
              読み込み中...
            </div>
          ) : error ? (
            <div className="mx-4 my-6 rounded-2xl bg-red-50 px-4 py-3 text-sm font-bold text-red-600 dark:bg-red-500/10">
              {error}
            </div>
          ) : !data || data.entries.length === 0 ? (
            <div className="py-16 text-center text-sm text-gray-400">
              <Folder size={40} className="mx-auto mb-3 opacity-30" />
              空のディレクトリです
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
                    <span className="truncate font-bold text-gray-700 dark:text-gray-100">{entry.name}</span>
                    {entry.is_dir && (
                      <ChevronRight
                        size={14}
                        className="ml-auto text-gray-300"
                        onClick={(ev) => { ev.stopPropagation(); handleEnter(entry) }}
                      />
                    )}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Footer */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-pastel-blue/30 px-6 py-4 dark:border-dream-border">
          <div className="min-w-0 flex-1">
            <p className="text-[10px] font-black uppercase tracking-wide text-gray-400">選択中</p>
            <p className="truncate font-mono text-sm text-gray-700 dark:text-gray-100">
              {selected || '(未選択)'}
            </p>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-2xl border-2 border-gray-200 px-5 py-2.5 text-sm font-bold text-gray-500 transition hover:bg-gray-50 dark:border-dream-border dark:hover:bg-dream-surface"
            >
              キャンセル
            </button>
            <button
              type="button"
              onClick={handleConfirm}
              disabled={!selected}
              className="inline-flex items-center gap-1 rounded-2xl bg-gradient-to-r from-pastel-blue to-pastel-pink px-5 py-2.5 text-sm font-black text-gray-700 shadow-btn transition hover:-translate-y-0.5 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Check size={14} />
              このフォルダに決定
            </button>
          </div>
        </div>
      </motion.div>
    </motion.div>
  )
}

function buildBreadcrumbs(path: string): { label: string; path: string }[] {
  if (!path) return []
  // POSIX 風 (/foo/bar) / Windows UNC (\\server\share\..) / S3 key (foo/bar/)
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

function storageTypeLabel(type: BackupStorageType) {
  switch (type) {
    case 'local': return 'Local Disk'
    case 'google_drive': return 'Google Drive'
    case 's3': return 'Amazon S3 / 互換'
    case 'onedrive': return 'OneDrive'
    case 'dropbox': return 'Dropbox'
    case 'ftp': return 'FTP'
    case 'ftps': return 'FTPS'
    case 'sftp': return 'SFTP'
    case 'smb':
    case 'cifs': return 'SMB / CIFS'
    default: return type
  }
}
