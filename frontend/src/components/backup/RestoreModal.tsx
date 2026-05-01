'use client'
/**
 * RestoreModal — 高度なリストアダイアログ。
 *
 * 過去の修正 (維持):
 *   ② 複数保存先からの復元: backup.sources[] から復元元を選択。
 *   ③ プレビューのツリー化: flat items を `/` 区切りで TreeNode に組む。
 *   ④ 停止確認フロー: 起動中サーバーへの確認ダイアログ。
 *   ⑤ 通知文言の i18n キー化。
 *
 * ───────────────────────────────────────────────────────────────────
 * 今回追加修正 (不具合 ③ — tri-state チェックボックス対応):
 *
 *   旧仕様:
 *     - 親ディレクトリと子要素が独立して選択でき、親をチェックしても子は連動せず、
 *       逆に子だけチェックしても親が「一部選択」表示にならなかった。
 *     - `selectedPaths: Set<string>` を直接 toggle するだけで、子孫一括 ON/OFF が無かった。
 *     - リストア時 `target_paths` に親だけ含まれるか子だけ含まれるかが状況依存で、
 *       バックエンド側のリストア対象解決にも齟齬を生み得た。
 *
 *   新仕様 (本修正):
 *     - 全 TreeNode の選択状態は「葉 (= ファイル) の選択集合」で内部管理する
 *       (`selectedLeaves: Set<string>`)。
 *     - 親ディレクトリの状態 (`'all' | 'partial' | 'none'`) は子孫の selectedLeaves で
 *       導出 (`computeNodeState`)。これにより:
 *         - 親 click → 子孫すべての葉を一括 add/remove
 *         - 子の一部選択時 → 親は indeterminate 表示
 *         - 子完全解除時 → 親も自動的に none
 *     - `target_paths` は **重複なく最小集合** に圧縮して送る:
 *         - 完全選択ディレクトリは親パス 1 つで代表
 *         - 一部選択ディレクトリは選択された葉だけ列挙
 *       これによりリストア対象解決が常に整合する。
 *     - 大量ファイル時の遅延描画 (`+N 件` 表示) でも、内部 selectedLeaves は完全な
 *       葉集合で持つため tri-state が破綻しない (描画のみ折りたたまれる)。
 *     - indeterminate 表示は `<input type="checkbox">` のネイティブ機能を使い、
 *       スクリーンリーダーや視覚的に明確に分かるようにする (aria-checked="mixed")。
 */
import { useEffect, useMemo, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import {
  X, Download, AlertTriangle, Folder, FolderOpen, FileText,
  ChevronRight, ChevronDown, Search, Server,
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
  /** この node 配下に含まれる「葉ノードのパス」一覧。
   *  tri-state の状態判定 (computeNodeState) や一括 toggle に使う。
   *  自分が葉ならば自分のパスのみ。 */
  leafPaths: string[]
}

/** flat な [{name:"a/b/c.txt", is_dir:false}] を tree に変換する。 */
function buildTree(items: PreviewItem[]): TreeNode {
  const root: TreeNode = {
    name: '', path: '', is_dir: true, size: 0, children: [], leafPaths: [],
  }
  const cache = new Map<string, TreeNode>()
  cache.set('', root)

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
          leafPaths: [],
        }
        parent.children.push(node)
        cache.set(cur, node)
      } else if (isLast) {
        node.is_dir = node.is_dir || it.is_dir
        node.size = it.size
      }
      parent = node
    }
  }

  // ── leafPaths を後置きで集約する。
  //   - 葉 (is_dir=false) は [path]
  //   - is_dir=true で children=0 の「空ディレクトリ」も自分のパスを葉として扱う
  //     (リストア対象として明示できるように。空ディレクトリ復元の整合性確保)。
  //   - is_dir=true で children>0 はその子の leafPaths をマージ。
  const collectLeaves = (n: TreeNode): string[] => {
    if (!n.is_dir) {
      n.leafPaths = [n.path]
      return n.leafPaths
    }
    if (n.children.length === 0) {
      // 空ディレクトリは「葉」として一意に扱う (自身のパス)
      n.leafPaths = n.path ? [n.path] : []
      return n.leafPaths
    }
    const acc: string[] = []
    for (const c of n.children) {
      const part = collectLeaves(c)
      for (const p of part) acc.push(p)
    }
    n.leafPaths = acc
    return acc
  }
  collectLeaves(root)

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

/** 検索クエリでツリーをフィルタ。leafPaths も再計算する。 */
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
      // フィルタ後も leafPaths を再計算
      const cloned: TreeNode = { ...n, children: newChildren, leafPaths: [] }
      if (!cloned.is_dir) {
        cloned.leafPaths = [cloned.path]
      } else if (cloned.children.length === 0) {
        cloned.leafPaths = cloned.path ? [cloned.path] : []
      } else {
        const acc: string[] = []
        for (const c of cloned.children) acc.push(...c.leafPaths)
        cloned.leafPaths = acc
      }
      return cloned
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

type NodeState = 'all' | 'partial' | 'none'

/**
 * 修正 (不具合 ③): node 配下の selectedLeaves から tri-state を導出する。
 *  - 葉 (is_dir=false): 選択集合に自分が居れば 'all'、居なければ 'none'
 *  - ディレクトリ: 配下の葉のうち選択数が 0 → 'none' / 全部 → 'all' / それ以外 → 'partial'
 *  - 大量ファイル時でも O(leafPaths) で済むように selectedLeaves を Set で受ける。
 */
function computeNodeState(node: TreeNode, selectedLeaves: Set<string>): NodeState {
  if (node.leafPaths.length === 0) return 'none'
  if (!node.is_dir) {
    return selectedLeaves.has(node.path) ? 'all' : 'none'
  }
  let hit = 0
  for (const p of node.leafPaths) {
    if (selectedLeaves.has(p)) hit++
  }
  if (hit === 0) return 'none'
  if (hit === node.leafPaths.length) return 'all'
  return 'partial'
}

interface TreeRowProps {
  node: TreeNode
  depth: number
  selectedLeaves: Set<string>
  toggleNode: (node: TreeNode, nextChecked: boolean) => void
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

/**
 * 修正 (不具合 ③): tri-state checkbox。
 *   - ネイティブ <input type="checkbox" /> の `indeterminate` プロパティに
 *     ref 経由で `state==='partial'` を反映させる。
 *   - ARIA: aria-checked="mixed" を併設してアクセシビリティを担保。
 *   - 視覚的にも `data-state="partial"` で枠を強調 (CSS に依存せず Tailwind で表現)。
 */
function TriStateCheckbox({
  state,
  onChange,
  ariaLabel,
}: {
  state: NodeState
  onChange: (next: boolean) => void
  ariaLabel?: string
}) {
  const ref = useRef<HTMLInputElement>(null)
  useEffect(() => {
    if (ref.current) ref.current.indeterminate = state === 'partial'
  }, [state])
  return (
    <input
      ref={ref}
      type="checkbox"
      // 'partial' 時は checked=false で良い (indeterminate が優先表示される)
      checked={state === 'all'}
      aria-checked={state === 'partial' ? 'mixed' : state === 'all' ? 'true' : 'false'}
      aria-label={ariaLabel}
      onChange={(e) => onChange(e.target.checked)}
      onClick={(e) => e.stopPropagation()}
      className={`w-4 h-4 accent-pink-500 cursor-pointer ${
        state === 'partial' ? 'ring-2 ring-pink-300 rounded' : ''
      }`}
    />
  )
}

function TreeRow({
  node, depth, selectedLeaves, toggleNode, expanded, toggleExpand, searchActive,
}: TreeRowProps) {
  const isExpanded = searchActive || expanded.has(node.path) || depth === 0
  const [showAll, setShowAll] = useState(false)
  const visible = showAll || node.children.length <= TREE_NODE_INITIAL_LIMIT
    ? node.children
    : node.children.slice(0, TREE_NODE_INITIAL_LIMIT)
  const hidden = node.children.length - visible.length
  const state = computeNodeState(node, selectedLeaves)

  if (depth === 0) {
    return (
      <div>
        {visible.map((c) => (
          <TreeRow
            key={c.path}
            node={c}
            depth={depth + 1}
            selectedLeaves={selectedLeaves}
            toggleNode={toggleNode}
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
        {/* 修正 (不具合 ③): tri-state checkbox */}
        <TriStateCheckbox
          state={state}
          onChange={(next) => toggleNode(node, next)}
          ariaLabel={node.path}
        />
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
              selectedLeaves={selectedLeaves}
              toggleNode={toggleNode}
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

/**
 * 修正 (不具合 ③): selectedLeaves をリストア API 用の `target_paths` に圧縮する。
 *
 *   - tree を DFS して、ノード状態 'all' (= 配下が完全に選択) のディレクトリを見つけたら
 *     親パス 1 つで代表させ、子孫を target_paths に積まない。
 *   - 'partial' のディレクトリは子へ降りる。
 *   - 'none' は対象外。
 *   - 葉ノードは 'all' のとき自身のパスを積む。
 *   - root (path="") の状態が 'all' の場合は target_paths を空 ([]) として返す
 *     (= 全量リストアの慣例)。
 */
function buildTargetPaths(root: TreeNode, selectedLeaves: Set<string>): string[] {
  const rootState = computeNodeState(root, selectedLeaves)
  if (rootState === 'none') return []
  if (rootState === 'all') return []   // 全量 → 空配列 (バックエンドが「全量」と解釈)
  const out: string[] = []
  const dfs = (n: TreeNode) => {
    const s = computeNodeState(n, selectedLeaves)
    if (s === 'none') return
    if (s === 'all') {
      if (n.path) out.push(n.path)
      return
    }
    // partial
    if (n.is_dir) {
      for (const c of n.children) dfs(c)
    } else if (selectedLeaves.has(n.path)) {
      out.push(n.path)
    }
  }
  for (const c of root.children) dfs(c)
  return out
}

export default function RestoreModal({ serverId, backup, onRestore, onClose }: Props) {
  const { t } = useI18n()
  const sources: RestoreSource[] = useMemo(() => {
    const arr = backup.sources && backup.sources.length > 0 ? backup.sources : []
    if (arr.length > 0) return arr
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
  /**
   * 修正 (不具合 ③): 選択は「葉のフルパス集合」で持つ。
   *   親ディレクトリ自身はここに入れない (state は computeNodeState で導出)。
   */
  const [selectedLeaves, setSelectedLeaves] = useState<Set<string>>(new Set())
  const [expanded, setExpanded] = useState<Set<string>>(new Set())

  const [overwrite, setOverwrite] = useState(true)
  const [autoStop, setAutoStop] = useState(false)
  const [force, setForce] = useState(false)

  const [submitting, setSubmitting] = useState(false)
  const [stopConfirm, setStopConfirm] = useState<{ message?: string } | null>(null)

  // ── プレビュー読み込み ──────────────────────────────────────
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
        // プレビューが切り替わったら選択をリセット (整合性維持)
        setSelectedLeaves(new Set())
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

  /**
   * 修正 (不具合 ③): tri-state 一括 toggle。
   *   - dir or file 問わず、`node.leafPaths` を一気に add/remove する。
   *   - これによって「親 click で全子要素 ON/OFF」「子 click 後の親 indeterminate」
   *     が同じロジックで成立する。
   */
  const toggleNode = (node: TreeNode, nextChecked: boolean) => {
    setSelectedLeaves((prev) => {
      const next = new Set(prev)
      if (nextChecked) {
        for (const p of node.leafPaths) next.add(p)
      } else {
        for (const p of node.leafPaths) next.delete(p)
      }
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
      // 修正 (不具合 ③): tri-state から target_paths を圧縮生成。
      const target_paths = buildTargetPaths(tree, selectedLeaves)
      const finalOptions = {
        target_paths,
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

      if (!override) {
        try {
          const status = await backupApi.serverStatus(serverId)
          if (status?.data?.running && !finalOptions.force) {
            setStopConfirm({})
            return
          }
        } catch {
          /* status 取得失敗時はそのまま進む */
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

  /**
   * 修正 (不具合 ③): 補助カウンタ。
   *   選択中の葉数 / 全葉数 を画面上に出して「一部選択」を分かりやすくする。
   */
  const selectionSummary = useMemo(() => {
    const total = tree.leafPaths.length
    let selected = 0
    for (const p of tree.leafPaths) {
      if (selectedLeaves.has(p)) selected++
    }
    return { total, selected }
  }, [tree, selectedLeaves])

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
              onClick={() => { setSelectedSource(null); setSelectedLeaves(new Set()) }}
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
                  selectedLeaves={selectedLeaves}
                  toggleNode={toggleNode}
                  expanded={expanded}
                  toggleExpand={toggleExpand}
                  searchActive={!!searchQuery.trim()}
                />
              ) : (
                <p className="text-xs text-gray-400 px-2 py-3">{t('backup.preview_empty')}</p>
              )}
            </div>
            {/* 修正 (不具合 ③): 選択状況の補助表示 */}
            <p className="text-xs text-gray-400 mt-2">
              {t('backup.preview_hint')}
            </p>
            <p className="text-[11px] text-gray-500 dark:text-gray-300 mt-1">
              {t('backup.preview_selection_summary', {
                selected: selectionSummary.selected,
                total: selectionSummary.total,
              })}
            </p>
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
