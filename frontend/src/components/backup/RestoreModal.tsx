'use client'
/**
 * RestoreModal — 高度なリストアダイアログ。
 *
 * 不具合 ②③④⑤ 対応 (今回):
 *   ② 複数保存先からの復元:
 *      - props で渡された Backup の `sources[]` を見て、ローカル / S3 / Google Drive /
 *        OneDrive / Dropbox / FTP / FTPS / SFTP / SMB / CIFS から復元元を選べるようにした。
 *      - 候補が 1 件のみなら自動選択。複数あれば最初に「復元元の選択」ステップを挟む。
 *   ③ プレビューがフラット → ディレクトリツリー化:
 *      - サーバーから返ってくる `items: [{name, size, is_dir}]` を `/` 区切りで
 *        ディレクトリツリーに組み立て、`react` 内蔵の状態で展開・折りたたみする。
 *      - 大量ファイルでも仮想的に「子の遅延展開」 (デフォルト折りたたみ) と
 *        「ノード単位の上限 200 件 + 全件表示ボタン」で見えなくならないようにする。
 *      - 検索ボックスでファイル名フィルタ (大量ファイル時の救済)。
 *      - ツリー上で選択したパスが `target_paths` として送信される。
 *   ④ 停止確認フロー:
 *      - リストア実行を押すとまず `backupApi.serverStatus()` で稼働状態を確認。
 *      - 稼働中なら `auto_stop` の値に応じて確認ダイアログを差し挟む:
 *          * auto_stop=true  → 「停止して続行」 / 「強制続行」 / 「キャンセル」
 *          * auto_stop=false → 「自動停止を有効にして続行」 / 「強制続行」 / 「キャンセル」
 *      - 「停止して続行」を選んだら `confirm_stop=true` で再投入。
 *      - 「強制続行」を選んだら `force=true` で投入。
 *      - また API レスポンスが `needs_confirmation:true` を返した場合 (= バックエンドが
 *        途中で停止確認を要求した) も同じダイアログを出して再投入する。
 *   ⑤ 通知文言:
 *      - ハードコード文言を全て翻訳キーに差し替え (`t('backup.*')` 経由)。
 *      - バックエンドが `i18n:<key>?<params>` 形式で通知メッセージを送ってくるので、
 *        UI 側の NotificationCenter (translateNotifText) が自動で日本語/英語に翻訳する。
 */
import { useEffect, useMemo, useState } from 'react'
import { motion } from 'framer-motion'
import {
  X, Download, AlertTriangle, Folder, FolderOpen, FileText,
  CheckSquare, Square, ChevronRight, ChevronDown, Search, Server,
} from 'lucide-react'
import toast from 'react-hot-toast'

import { useI18n } from '@/contexts/I18nContext'
import { backupApi } from '@/lib/api'
import LoadingSpinner from '@/components/LoadingSpinner'
import { Backup, RestoreSource } from '@/types'
import { extractErrorMessage } from '@/lib/utils'

interface Props {
  serverId: string
  backup: Backup
  /**
   * onRestore は、リストアの最終投入 (通知センター開始) を担う。
   * 親側の handleRestore は path/options/source/profile_id を全部受け取って
   * `backupApi.restore` を呼ぶ実装に揃える。
   */
  onRestore: (params: {
    path: string
    options: any
    source: any
    profile_id?: string
  }) => Promise<void>
  onClose: () => void
}

interface PreviewItem {
  name: string
  size: number
  is_dir: boolean
}

interface PreviewResponse {
  items: PreviewItem[]
  total_files?: number
  total_dirs?: number
  truncated?: boolean
}

/** ディレクトリツリーノード。 */
interface TreeNode {
  name: string         // この階層名 (e.g. "world")
  path: string         // ルートからのフルパス (e.g. "world/region")
  is_dir: boolean
  size: number
  children: TreeNode[]
}

/** flat な [{name:"a/b/c.txt", is_dir:false}] を tree に変換する。 */
function buildTree(items: PreviewItem[]): TreeNode {
  const root: TreeNode = { name: '', path: '', is_dir: true, size: 0, children: [] }
  // path → node のキャッシュ
  const cache = new Map<string, TreeNode>()
  cache.set('', root)

  // ディレクトリエントリを先に処理して骨格を作る
  const sorted = [...items].sort((a, b) => a.name.localeCompare(b.name))
  for (const it of sorted) {
    const cleanName = it.name.replace(/\\/g, '/').replace(/\/+$/, '')
    if (!cleanName) continue
    const segments = cleanName.split('/').filter(Boolean)
    let parent = root
    let cur = ''
    for (let i = 0; i < segments.length; i++) {
      const seg = segments[i]
      cur = cur ? `${cur}/${seg}` : seg
      const isLast = i === segments.length - 1
      let node = cache.get(cur)
      if (!node) {
        node = {
          name: seg,
          path: cur,
          is_dir: !isLast || it.is_dir,
          size: isLast ? it.size : 0,
          children: [],
        }
        parent.children.push(node)
        cache.set(cur, node)
      } else if (isLast) {
        // 既に骨格として登録済みでも、葉に到達したら情報を上書き
        node.is_dir = node.is_dir || it.is_dir
        node.size = it.size
      }
      parent = node
    }
  }
  // 各階層内: ディレクトリを先頭, 名前順
  const sortRec = (n: TreeNode) => {
    n.children.sort((a, b) => {
      if (a.is_dir !== b.is_dir) return a.is_dir ? -1 : 1
      return a.name.localeCompare(b.name)
    })
    n.children.forEach(sortRec)
  }
  sortRec(root)
  return root
}

/** 検索クエリでツリーをフィルタ。マッチした葉までのパスは保持。 */
function filterTree(node: TreeNode, query: string): TreeNode | null {
  if (!query) return node
  const q = query.toLowerCase()
  const dfs = (n: TreeNode): TreeNode | null => {
    const matches = n.name.toLowerCase().includes(q)
    const newChildren: TreeNode[] = []
    for (const c of n.children) {
      const r = dfs(c)
      if (r) newChildren.push(r)
    }
    if (matches || newChildren.length > 0) {
      return { ...n, children: newChildren }
    }
    return null
  }
  return dfs(node)
}

const STORAGE_LABEL_KEYS: Record<string, string> = {
  local: 'backup.source_label_local',
  google_drive: 'backup.source_label_google_drive',
  s3: 'backup.source_label_s3',
  onedrive: 'backup.source_label_onedrive',
  dropbox: 'backup.source_label_dropbox',
  ftp: 'backup.source_label_ftp',
  ftps: 'backup.source_label_ftps',
  sftp: 'backup.source_label_sftp',
  smb: 'backup.source_label_smb',
  cifs: 'backup.source_label_cifs',
}

const TREE_NODE_INITIAL_LIMIT = 200

interface TreeRowProps {
  node: TreeNode
  depth: number
  selected: Set<string>
  toggle: (path: string) => void
  expanded: Set<string>
  toggleExpand: (path: string) => void
  searchActive: boolean
}

function formatBytes(n: number): string {
  if (!n || n < 1024) return `${n} B`
  const units = ['KB', 'MB', 'GB', 'TB']
  let v = n / 1024
  let i = 0
  while (v >= 1024 && i < units.length - 1) { v /= 1024; i++ }
  return `${v.toFixed(1)} ${units[i]}`
}

function TreeRow({ node, depth, selected, toggle, expanded, toggleExpand, searchActive }: TreeRowProps) {
  const isExpanded = searchActive || expanded.has(node.path) || depth === 0
  const isSelected = selected.has(node.path)
  const [showAll, setShowAll] = useState(false)
  const visible = showAll || node.children.length <= TREE_NODE_INITIAL_LIMIT
    ? node.children
    : node.children.slice(0, TREE_NODE_INITIAL_LIMIT)
  const hidden = node.children.length - visible.length

  if (depth === 0) {
    // root はラベルを描かず子だけ
    return (
      <div>
        {visible.map((c) => (
          <TreeRow
            key={c.path}
            node={c}
            depth={depth + 1}
            selected={selected}
            toggle={toggle}
            expanded={expanded}
            toggleExpand={toggleExpand}
            searchActive={searchActive}
          />
        ))}
        {hidden > 0 && (
          <button
            type="button"
            onClick={() => setShowAll(true)}
            className="ml-2 mt-1 text-xs font-bold text-blue-500 hover:underline"
          >
            +{hidden}
          </button>
        )}
      </div>
    )
  }

  return (
    <div>
      <div
        className="flex items-center gap-1 text-sm text-gray-700 hover:bg-white/50 dark:text-gray-200 dark:hover:bg-black/20 rounded px-1 py-0.5 cursor-pointer select-none"
        style={{ paddingLeft: `${(depth - 1) * 14 + 2}px` }}
      >
        {node.is_dir ? (
          <button
            type="button"
            onClick={() => toggleExpand(node.path)}
            className="p-0.5 text-gray-400 hover:text-gray-600"
            aria-label={isExpanded ? 'collapse' : 'expand'}
          >
            {isExpanded ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
          </button>
        ) : (
          <span className="w-[18px]" />
        )}
        <button
          type="button"
          onClick={() => toggle(node.path)}
          className="text-blue-500 dark:text-blue-300"
          aria-label={isSelected ? 'unselect' : 'select'}
        >
          {isSelected ? <CheckSquare size={14} /> : <Square size={14} className="text-gray-400" />}
        </button>
        {node.is_dir ? (
          isExpanded ? <FolderOpen size={14} className="text-yellow-400" />
                     : <Folder size={14} className="text-yellow-400" />
        ) : <FileText size={14} className="text-gray-400" />}
        <span className="truncate flex-1">{node.name}</span>
        {!node.is_dir && (
          <span className="ml-2 text-[10px] text-gray-400 shrink-0">{formatBytes(node.size)}</span>
        )}
      </div>
      {isExpanded && node.is_dir && (
        <div>
          {visible.map((c) => (
            <TreeRow
              key={c.path}
              node={c}
              depth={depth + 1}
              selected={selected}
              toggle={toggle}
              expanded={expanded}
              toggleExpand={toggleExpand}
              searchActive={searchActive}
            />
          ))}
          {hidden > 0 && (
            <button
              type="button"
              onClick={() => setShowAll(true)}
              className="ml-2 mt-1 text-xs font-bold text-blue-500 hover:underline"
              style={{ marginLeft: `${depth * 14 + 18}px` }}
            >
              +{hidden}
            </button>
          )}
        </div>
      )}
    </div>
  )
}

/** 不具合 ④: 停止確認ダイアログ */
function StopConfirmDialog({
  message,
  onCancel,
  onStop,
  onForce,
  loading,
  showAutoStop,
}: {
  message?: string
  onCancel: () => void
  onStop: () => void
  onForce: () => void
  loading?: boolean
  showAutoStop?: boolean
}) {
  const { t } = useI18n()
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="absolute inset-0 z-10 flex items-center justify-center bg-black/40 backdrop-blur-sm rounded-2xl"
    >
      <div className="card-puffy w-full max-w-md p-6 m-4">
        <div className="mb-3 flex items-center gap-2 text-amber-500 font-black">
          <Server size={18} />
          <span>{t('backup.stop_confirm_title')}</span>
        </div>
        <p className="text-sm text-gray-700 dark:text-gray-200 mb-5 whitespace-pre-line">
          {message || t('backup.stop_confirm_message')}
        </p>
        <div className="flex flex-col gap-2">
          <button
            type="button"
            onClick={onStop}
            disabled={loading}
            className="btn-puffy py-3 text-sm font-black text-gray-700 disabled:opacity-50"
          >
            {showAutoStop ? t('backup.stop_confirm_yes') : t('backup.stop_confirm_yes')}
          </button>
          <button
            type="button"
            onClick={onForce}
            disabled={loading}
            className="rounded-2xl bg-red-50 px-3 py-3 text-sm font-black text-red-600 hover:bg-red-100 dark:bg-red-500/10 dark:text-red-300 disabled:opacity-50"
          >
            {t('backup.stop_confirm_force')}
          </button>
          <button
            type="button"
            onClick={onCancel}
            disabled={loading}
            className="rounded-2xl border-2 border-gray-200 py-3 text-sm font-black text-gray-500 hover:bg-gray-50 disabled:opacity-50"
          >
            {t('backup.stop_confirm_cancel')}
          </button>
        </div>
      </div>
    </motion.div>
  )
}

export default function RestoreModal({ serverId, backup, onRestore, onClose }: Props) {
  const { t } = useI18n()
  const sources: RestoreSource[] = useMemo(() => {
    const arr = backup.sources && backup.sources.length > 0 ? backup.sources : []
    if (arr.length > 0) return arr
    // 後方互換: sources が無いバックアップは local 1 件として扱う
    return [{
      kind: 'local',
      storage_type: 'local',
      destination_name: 'Local',
      remote_path: backup.path,
      size_bytes: backup.size_bytes,
      available: true,
    }]
  }, [backup])

  const [selectedSource, setSelectedSource] = useState<RestoreSource | null>(
    sources.length === 1 ? sources[0] : null,
  )

  const [items, setItems] = useState<PreviewItem[]>([])
  const [totals, setTotals] = useState<{ files: number; dirs: number }>({ files: 0, dirs: 0 })
  const [loading, setLoading] = useState(false)
  const [previewError, setPreviewError] = useState<string | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedPaths, setSelectedPaths] = useState<Set<string>>(new Set())
  const [expanded, setExpanded] = useState<Set<string>>(new Set())

  const [overwrite, setOverwrite] = useState(true)
  const [autoStop, setAutoStop] = useState(false)
  const [force, setForce] = useState(false)

  const [submitting, setSubmitting] = useState(false)
  const [stopConfirm, setStopConfirm] = useState<{ message?: string } | null>(null)

  // ── プレビュー読み込み (source が決まってから) ─────────────────
  useEffect(() => {
    if (!selectedSource) return
    setLoading(true)
    setPreviewError(null)
    const sourcePayload = selectedSource.kind === 'local'
      ? { kind: 'local' as const }
      : {
          kind: 'destination' as const,
          destination_id: selectedSource.destination_id,
          remote_filename: selectedSource.remote_filename,
          remote_path: selectedSource.remote_path,
        }
    backupApi.preview(serverId, backup.path, {
      profile_id: backup.profile_id || undefined,
      source: sourcePayload,
    })
      .then((res) => {
        const data = res.data as PreviewResponse
        setItems(data.items || [])
        setTotals({
          files: data.total_files ?? (data.items || []).filter(i => !i.is_dir).length,
          dirs: data.total_dirs ?? (data.items || []).filter(i => i.is_dir).length,
        })
      })
      .catch((err) => {
        setItems([])
        setPreviewError(extractErrorMessage(err, t('common.error')))
      })
      .finally(() => setLoading(false))
  }, [selectedSource, serverId, backup.path, backup.profile_id, t])

  const tree = useMemo(() => buildTree(items), [items])
  const visibleTree = useMemo(
    () => filterTree(tree, searchQuery.trim()),
    [tree, searchQuery],
  )

  const togglePath = (path: string) => {
    setSelectedPaths((prev) => {
      const next = new Set(prev)
      if (next.has(path)) next.delete(path)
      else next.add(path)
      return next
    })
  }
  const toggleExpand = (path: string) => {
    setExpanded((prev) => {
      const next = new Set(prev)
      if (next.has(path)) next.delete(path)
      else next.add(path)
      return next
    })
  }
  const expandAll = () => {
    const all = new Set<string>()
    const dfs = (n: TreeNode) => {
      if (n.is_dir && n.path) all.add(n.path)
      n.children.forEach(dfs)
    }
    dfs(tree)
    setExpanded(all)
  }
  const collapseAll = () => setExpanded(new Set())

  const submit = async (override?: { confirm_stop?: boolean; force?: boolean; auto_stop?: boolean }) => {
    if (!selectedSource) return
    setSubmitting(true)
    try {
      const finalOptions = {
        target_paths: Array.from(selectedPaths),
        overwrite,
        auto_stop: override?.auto_stop ?? autoStop,
        confirm_stop: override?.confirm_stop ?? false,
        force: override?.force ?? force,
      }
      const sourcePayload = selectedSource.kind === 'local'
        ? { kind: 'local' as const, remote_path: selectedSource.remote_path }
        : {
            kind: 'destination' as const,
            destination_id: selectedSource.destination_id,
            remote_path: selectedSource.remote_path,
            remote_filename: selectedSource.remote_filename,
          }

      // ── 不具合 ④: 起動中なら確認ダイアログを差し挟む ─────────
      if (!override) {
        try {
          const status = await backupApi.serverStatus(serverId)
          if (status?.data?.running && !finalOptions.force) {
            setStopConfirm({})
            return
          }
        } catch {
          /* status 取得失敗時はそのまま進む (バックエンド側でも防衛的に確認する) */
        }
      }

      await onRestore({
        path: backup.path,
        options: finalOptions,
        source: sourcePayload,
        profile_id: backup.profile_id || undefined,
      })
      setStopConfirm(null)
    } catch (err: any) {
      // バックエンドが needs_confirmation を返した場合、停止確認ダイアログを出す
      const detail = err?.response?.data
      const reason = detail?.detail || detail?.error || ''
      if (typeof reason === 'string' && reason.includes('restore_needs_stop_confirmation')) {
        setStopConfirm({ message: t('backup.stop_confirm_message') })
      } else {
        toast.error(extractErrorMessage(err, t('backup.restore_error')))
      }
    } finally {
      setSubmitting(false)
    }
  }

  // ── 保存先選択ステップ ───────────────────────────────
  if (!selectedSource) {
    return (
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
        onClick={(e) => e.target === e.currentTarget && onClose()}
      >
        <motion.div
          initial={{ scale: 0.9, y: 20 }}
          animate={{ scale: 1, y: 0 }}
          exit={{ scale: 0.9, y: 20 }}
          className="card-puffy w-full max-w-lg p-6 relative"
        >
          <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface">
            <X size={18} />
          </button>
          <h2 className="text-xl font-black text-gray-800 dark:text-white mb-2 flex items-center gap-2">
            <Download size={20} className="text-blue-500" /> {t('backup.source_select_title')}
          </h2>
          <p className="text-sm text-gray-500 mb-1 truncate">{backup.name}</p>
          <p className="text-xs text-gray-400 mb-4">{t('backup.source_select_hint')}</p>
          <div className="space-y-2 max-h-[60vh] overflow-y-auto">
            {sources.map((s, i) => {
              const labelKey = STORAGE_LABEL_KEYS[s.storage_type] || ''
              const label = (labelKey && t(labelKey)) || s.label || s.destination_name || s.storage_type
              const availLabel = s.available === true
                ? t('backup.source_available')
                : s.available === false
                  ? t('backup.source_unavailable')
                  : t('backup.source_unverified')
              const availColor = s.available === true
                ? 'text-emerald-600 dark:text-emerald-300'
                : s.available === false
                  ? 'text-red-500'
                  : 'text-gray-400'
              return (
                <button
                  key={`${s.storage_type}:${s.destination_id || ''}:${i}`}
                  type="button"
                  onClick={() => setSelectedSource(s)}
                  disabled={s.available === false}
                  className="w-full flex items-center gap-3 rounded-2xl bg-pastel-blue/10 hover:bg-pastel-blue/20 dark:bg-dream-surface dark:hover:bg-dream-bg p-3 text-left disabled:opacity-50"
                >
                  <Folder size={18} className="text-yellow-400 shrink-0" />
                  <div className="flex-1 min-w-0">
                    <div className="font-bold text-sm text-gray-700 dark:text-white truncate">{label}</div>
                    <div className="text-[11px] text-gray-400 truncate">
                      {s.destination_name && s.destination_name !== label ? `${s.destination_name} · ` : ''}
                      {s.remote_path || s.remote_root || s.remote_filename || ''}
                    </div>
                  </div>
                  <span className={`text-[10px] font-black ${availColor}`}>{availLabel}</span>
                </button>
              )
            })}
          </div>
        </motion.div>
      </motion.div>
    )
  }

  // ── プレビュー + オプション ステップ ─────────────────────
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.9, y: 20 }}
        className="card-puffy w-full max-w-2xl p-6 relative max-h-[90vh] flex flex-col"
      >
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface">
          <X size={18} />
        </button>
        <h2 className="text-xl font-black text-gray-800 dark:text-white mb-2 flex items-center gap-2">
          <Download size={20} className="text-blue-500" /> {t('backup.restore_title')}
        </h2>
        <p className="text-sm text-gray-500 mb-1 truncate">{backup.name}</p>
        <div className="text-[11px] text-gray-400 mb-4 flex items-center gap-2 flex-wrap">
          <span>
            {t(STORAGE_LABEL_KEYS[selectedSource.storage_type] || 'backup.source_label_local')}
          </span>
          {sources.length > 1 && (
            <button
              type="button"
              onClick={() => { setSelectedSource(null); setSelectedPaths(new Set()) }}
              className="text-blue-500 hover:underline"
            >
              ({t('backup.source_filter_label')})
            </button>
          )}
        </div>

        <div className="flex-1 overflow-hidden flex flex-col gap-4">
          <div className="bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl p-4 flex-1 overflow-hidden flex flex-col">
            <div className="flex items-center justify-between gap-2 mb-2">
              <h3 className="text-sm font-bold text-gray-700 dark:text-white">{t('backup.preview_files')}</h3>
              <span className="text-xs text-gray-400">
                {t('backup.preview_summary', { files: totals.files, dirs: totals.dirs })}
              </span>
            </div>
            <div className="mb-2 flex items-center gap-2">
              <div className="relative flex-1">
                <Search size={14} className="absolute left-2 top-1/2 -translate-y-1/2 text-gray-400" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder={t('backup.preview_search_placeholder')}
                  className="w-full pl-7 pr-2 py-1 text-xs rounded-xl border border-pastel-blue/30 bg-white/80 dark:bg-dream-bg dark:text-white outline-none focus:border-pastel-pink/60"
                />
              </div>
              <button type="button" onClick={expandAll} className="text-[11px] font-black text-blue-500 hover:underline">
                {t('backup.preview_expand_all')}
              </button>
              <button type="button" onClick={collapseAll} className="text-[11px] font-black text-gray-500 hover:underline">
                {t('backup.preview_collapse_all')}
              </button>
            </div>
            <div className="flex-1 overflow-y-auto bg-white/40 dark:bg-black/20 rounded-xl p-2">
              {loading ? (
                <LoadingSpinner className="py-10" message={t('backup.preview_loading')} />
              ) : previewError ? (
                <p className="text-xs text-red-500 px-2 py-3">{previewError}</p>
              ) : (visibleTree && visibleTree.children.length > 0) ? (
                <TreeRow
                  node={visibleTree}
                  depth={0}
                  selected={selectedPaths}
                  toggle={togglePath}
                  expanded={expanded}
                  toggleExpand={toggleExpand}
                  searchActive={!!searchQuery.trim()}
                />
              ) : (
                <p className="text-xs text-gray-400 px-2 py-3">{t('backup.preview_empty')}</p>
              )}
            </div>
            <p className="text-xs text-gray-400 mt-2">{t('backup.preview_hint')}</p>
          </div>

          <div className="space-y-3 bg-red-50 dark:bg-red-900/10 p-4 rounded-2xl border border-red-200 dark:border-red-900/30">
            <h3 className="text-sm font-bold text-red-600 dark:text-red-400 flex items-center gap-1">
              <AlertTriangle size={16}/> {t('backup.restore_options')}
            </h3>
            <label className="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={overwrite} onChange={(e) => setOverwrite(e.target.checked)} className="w-4 h-4 accent-red-500" />
              <span className="text-sm text-gray-700 dark:text-gray-300">{t('backup.opt_overwrite')}</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={autoStop} onChange={(e) => setAutoStop(e.target.checked)} className="w-4 h-4 accent-red-500" />
              <span className="text-sm text-gray-700 dark:text-gray-300">{t('backup.opt_auto_stop')}</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={force} onChange={(e) => setForce(e.target.checked)} className="w-4 h-4 accent-red-500" />
              <span className="text-sm text-red-600 dark:text-red-400 font-bold">{t('backup.opt_force')}</span>
            </label>
          </div>
        </div>

        <div className="pt-4 flex gap-3 mt-auto">
          <button onClick={onClose} className="flex-1 py-3 rounded-2xl border-2 border-gray-200 text-gray-500 font-bold hover:bg-gray-50">
            {t('common.cancel')}
          </button>
          <button
            onClick={() => submit()}
            disabled={submitting}
            className="flex-1 btn-puffy btn-puffy-danger py-3 text-white font-bold flex items-center justify-center gap-2 disabled:opacity-60"
          >
            <Download size={16} /> {submitting ? t('common.loading') : t('backup.execute_restore')}
          </button>
        </div>

        {stopConfirm && (
          <StopConfirmDialog
            message={stopConfirm.message}
            onCancel={() => setStopConfirm(null)}
            onStop={() => submit({ confirm_stop: true, auto_stop: true })}
            onForce={() => submit({ force: true })}
            loading={submitting}
            showAutoStop={!autoStop}
          />
        )}
      </motion.div>
    </motion.div>
  )
}
