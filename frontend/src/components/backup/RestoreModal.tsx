'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Comprehensive backup restore dialog supporting selective folder restoration and destination checks.
 * JA: 保存先の存在確認および選択的ファイル復元に対応した高度なリストアダイアログモーダル。
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import {
  X, Download, Folder, FolderOpen, FileText,
  ChevronRight, ChevronDown, Search, Server, RefreshCw, Lock,
} from 'lucide-react'
import toast from 'react-hot-toast'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import RestoreModeOptions from '@/components/backup/RestoreModeOptions'
import { useI18n } from '@/contexts/I18nContext'
import { backupApi } from '@/lib/api'
import LoadingSpinner from '@/components/LoadingSpinner'
import { Backup, RestoreSource, RestoreSourceUnavailableReason } from '@/types'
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
  name: string         // この階層名
  path: string         // ルートからのフルパス
  is_dir: boolean
  size: number
  children: TreeNode[]
  /**
   * EN: List of descendant leaf file paths for tri-state toggling.
   * JA: tri-state 判定および一括切り替え用の配下葉ノードパス一覧。
   */
  leafPaths: string[]
}

/**
 * EN: Transforms flat path items into a nested tree structure.
 * JA: フラットなパス項目配列を階層ツリー構造へ変換します。
 */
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

  const collectLeaves = (n: TreeNode): string[] => {
    if (!n.is_dir) {
      n.leafPaths = [n.path]
      return n.leafPaths
    }
    if (n.children.length === 0) {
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

function TriStateCheckbox({
  state, onChange, ariaLabel,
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
  message, onCancel, onStop, onForce, loading, showAutoStop,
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

function buildTargetPaths(root: TreeNode, selectedLeaves: Set<string>): string[] {
  const rootState = computeNodeState(root, selectedLeaves)
  if (rootState === 'none') return []
  if (rootState === 'all') return []
  const out: string[] = []
  const dfs = (n: TreeNode) => {
    const s = computeNodeState(n, selectedLeaves)
    if (s === 'none') return
    if (s === 'all') {
      if (n.path) out.push(n.path)
      return
    }
    if (n.is_dir) {
      for (const c of n.children) dfs(c)
    } else if (selectedLeaves.has(n.path)) {
      out.push(n.path)
    }
  }
  for (const c of root.children) dfs(c)
  return out
}

/**
 * EN: Computes UI labels, colors, and availability state based on source verification status.
 * JA: 保存元の検証状態に基づいて UI 表示ラベル、配色、および選択可否状態を算出します。
 */
type SourceUiState = {
  selectable: boolean
  warn: boolean
  blocked: boolean
  reasonKey: string
  toneClass: string
}

function deriveSourceUi(
  source: RestoreSource,
  checking: boolean,
): SourceUiState {
  // チェック中
  if (checking && source.available == null && !source.unavailable_reason) {
    return {
      selectable: false,
      warn: false,
      blocked: false,
      reasonKey: 'backup.source_checking',
      toneClass: 'text-gray-400',
    }
  }
  // 取得 OK
  if (source.available === true) {
    return {
      selectable: true,
      warn: false,
      blocked: false,
      reasonKey: 'backup.source_available',
      toneClass: 'text-emerald-600 dark:text-emerald-300',
    }
  }
  // 削除済み (実体無し)
  if (source.available === false) {
    const isMissing = source.unavailable_reason === 'missing' || !source.unavailable_reason
    return {
      selectable: false,
      warn: false,
      blocked: true,
      reasonKey: isMissing ? 'backup.source_missing' : 'backup.source_unavailable',
      toneClass: 'text-red-500',
    }
  }
  // available == null だが reason が付いている = アクセス不可 / 通信失敗 / 非対応
  switch (source.unavailable_reason) {
    case 'unauthorized':
      return {
        selectable: false,
        warn: false,
        blocked: true,
        reasonKey: 'backup.source_unauthorized',
        toneClass: 'text-amber-600 dark:text-amber-300',
      }
    case 'network_error':
      return {
        selectable: true,
        warn: true,
        blocked: false,
        reasonKey: 'backup.source_check_failed',
        toneClass: 'text-amber-500',
      }
    case 'unsupported':
      return {
        selectable: true,
        warn: true,
        blocked: false,
        reasonKey: 'backup.source_unverified',
        toneClass: 'text-gray-400',
      }
    default:
      return {
        selectable: true,
        warn: true,
        blocked: false,
        reasonKey: 'backup.source_unverified',
        toneClass: 'text-gray-400',
      }
  }
}

/**
 * EN: Resolves localized error keys from preview API response exceptions.
 * JA: プレビュー API のエラーレスポンスから適切なローカライズエラーキーを判定します。
 */
function detectPreviewErrorKey(err: any): string {
  const detail = err?.response?.data?.detail
  if (typeof detail === 'string' && detail.startsWith('i18n:')) {
    return detail.slice('i18n:'.length).split('?')[0]
  }
  const status = err?.response?.status
  if (status === 404) return 'backup.preview_source_missing'
  if (status === 401 || status === 403) return 'backup.preview_source_unauthorized'
  if (status === 400) return 'backup.preview_source_error'
  if (status >= 500) return 'backup.preview_source_error'
  return 'backup.preview_source_error'
}

export default function RestoreModal({ serverId, backup, onRestore, onClose }: Props) {
  const { t } = useI18n()

  // ── sources は state として保持し、存在チェック後に上書きする ──
  const initialSources: RestoreSource[] = useMemo(() => {
    const arr = backup.sources && backup.sources.length > 0 ? backup.sources : []
    if (arr.length > 0) return arr.map((s) => ({ ...s }))
    return [{
      kind: 'local',
      storage_type: 'local',
      destination_name: 'Local',
      remote_path: backup.path,
      size_bytes: backup.size_bytes,
      available: true,
    }]
  }, [backup])

  const [sources, setSources] = useState<RestoreSource[]>(initialSources)
  const [checkingSources, setCheckingSources] = useState<boolean>(false)

  const [selectedSource, setSelectedSource] = useState<RestoreSource | null>(null)

  const [items, setItems] = useState<PreviewItem[]>([])
  const [totals, setTotals] = useState<{ files: number; dirs: number }>({ files: 0, dirs: 0 })
  const [loading, setLoading] = useState(false)
  const [previewError, setPreviewError] = useState<string | null>(null)
  const [previewErrorKey, setPreviewErrorKey] = useState<string | null>(null)
  const [decryptionPassword, setDecryptionPassword] = useState('')
  const [submittedPassword, setSubmittedPassword] = useState<string | undefined>(undefined)
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedLeaves, setSelectedLeaves] = useState<Set<string>>(new Set())
  const [expanded, setExpanded] = useState<Set<string>>(new Set())

  const [overwrite, setOverwrite] = useState(true)
  const [createSafetyBackup, setCreateSafetyBackup] = useState(true)
  const [autoStop, setAutoStop] = useState(false)
  const [force, setForce] = useState(false)

  const [submitting, setSubmitting] = useState(false)
  const [showFinalConfirm, setShowFinalConfirm] = useState(false)
  const [stopConfirm, setStopConfirm] = useState<{ message?: string } | null>(null)

  // ----------------------------------------------------------------
  // 不具合 ① (今回): モーダル表示直後に各 source の存在を並列チェックする。
  //   - kind=local かつ available=true のものはローカル fs で確定済み → スキップ
  //   - 既に available!==null かつ unavailable_reason!==null なものはスキップ
  //   - それ以外はバックエンドの `checkSource` で再判定
  // ----------------------------------------------------------------
  const refreshSourceExistence = useCallback(async (force: boolean = false) => {
    const targetIndices: number[] = []
    sources.forEach((s, i) => {
      if (force) {
        targetIndices.push(i)
        return
      }
      if (s.kind === 'local' && s.available === true) return
      if (s.available != null) return
      if (s.unavailable_reason) return
      targetIndices.push(i)
    })
    if (targetIndices.length === 0) return

    setCheckingSources(true)
    try {
      const results = await Promise.all(targetIndices.map(async (i) => {
        const s = sources[i]
        try {
          const res = await backupApi.checkSource(serverId, {
            profile_id: backup.profile_id || undefined,
            path: backup.path,
            name: backup.name,
            format: backup.format,
            source: {
              kind: s.kind,
              storage_type: s.storage_type,
              destination_id: s.destination_id,
              remote_path: s.remote_path,
              remote_filename: s.remote_filename,
              remote_root: s.remote_root,
              remote_file_id: s.remote_file_id,
            },
          })
          return { i, data: res.data }
        } catch {
          // チェック自体が失敗 → network_error
          return { i, data: { available: null, unavailable_reason: 'network_error' as const, size_bytes: null } }
        }
      }))
      setSources((prev) => {
        const next = [...prev]
        for (const r of results) {
          const cur = next[r.i]
          if (!cur) continue
          next[r.i] = {
            ...cur,
            available: r.data.available ?? null,
            unavailable_reason: (r.data.unavailable_reason ?? null) as RestoreSourceUnavailableReason,
            size_bytes: typeof r.data.size_bytes === 'number' ? r.data.size_bytes : cur.size_bytes,
          }
        }
        return next
      })
    } finally {
      setCheckingSources(false)
    }
  }, [serverId, sources, backup.profile_id, backup.path, backup.name, backup.format])

  // 起動時に 1 回だけ走らせる (依存配列は意図的に limit。再チェックボタンで明示再実行)
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { refreshSourceExistence(false) }, [])

  // 単一 source ならチェック完了後に自動選択
  useEffect(() => {
    if (selectedSource) return
    if (sources.length !== 1) return
    const only = sources[0]
    if (only.available === true || (only.kind === 'local' && only.available !== false)) {
      setSelectedSource(only)
    }
  }, [sources, selectedSource])

  // ── プレビュー読み込み ──────────────────────────────────────
  useEffect(() => {
    if (!selectedSource) return
    setLoading(true)
    setPreviewError(null)
    setPreviewErrorKey(null)
    const sourcePayload = selectedSource.kind === 'local'
      ? { kind: 'local' as const, remote_path: selectedSource.remote_path }
      : {
          kind: 'destination' as const,
          destination_id: selectedSource.destination_id,
          remote_filename: selectedSource.remote_filename,
          remote_path: selectedSource.remote_path,
          remote_file_id: selectedSource.remote_file_id,
        }
    backupApi.preview(serverId, backup.path, {
      profile_id: backup.profile_id || undefined,
      source: sourcePayload,
      password: submittedPassword || undefined,
    })
      .then((res) => {
        const data = res.data as PreviewResponse
        setItems(data.items || [])
        setTotals({
          files: data.total_files ?? (data.items || []).filter(i => !i.is_dir).length,
          dirs: data.total_dirs ?? (data.items || []).filter(i => i.is_dir).length,
        })
        setSelectedLeaves(new Set())
      })
      .catch((err) => {
        setItems([])
        // EN: Resolve localized preview error key from backend i18n marker or HTTP status.
        // JA: バックエンドの i18n キーまたは HTTP ステータスからローカライズ済みプレビューエラーを判定する。
        const key = detectPreviewErrorKey(err)
        setPreviewErrorKey(key)
        const detail = err?.response?.data?.detail
        const msg =
          typeof detail === 'string' && detail.startsWith('i18n:')
            ? extractErrorMessage(err, t('backup.preview_source_error'), t)
            : t(key)
        setPreviewError(msg || extractErrorMessage(err, t('backup.preview_source_error'), t))

        // 「missing」を確認できたら、選んでいる source の available も false に倒す
        if (key === 'backup.preview_source_missing') {
          setSources((prev) => prev.map((s) => (
            s.destination_id === selectedSource.destination_id && s.kind === selectedSource.kind
              ? { ...s, available: false, unavailable_reason: 'missing' }
              : s
          )))
        } else if (key === 'backup.preview_source_unauthorized') {
          setSources((prev) => prev.map((s) => (
            s.destination_id === selectedSource.destination_id && s.kind === selectedSource.kind
              ? { ...s, available: null, unavailable_reason: 'unauthorized' }
              : s
          )))
        }
      })
      .finally(() => setLoading(false))
  }, [selectedSource, submittedPassword, serverId, backup.path, backup.profile_id, t])

  const tree = useMemo(() => buildTree(items), [items])
  const visibleTree = useMemo(
    () => filterTree(tree, searchQuery.trim()),
    [tree, searchQuery],
  )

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
      const target_paths = buildTargetPaths(tree, selectedLeaves)
      const resolvedDecryptionPassword = (submittedPassword || decryptionPassword).trim()
      const finalOptions = {
        target_paths,
        overwrite,
        create_safety_backup: createSafetyBackup,
        auto_stop: override?.auto_stop ?? autoStop,
        confirm_stop: override?.confirm_stop ?? false,
        force: override?.force ?? force,
        ...(resolvedDecryptionPassword ? { decryption_password: resolvedDecryptionPassword } : {}),
      }
      const sourcePayload = selectedSource.kind === 'local'
        ? { kind: 'local' as const, remote_path: selectedSource.remote_path }
        : {
            kind: 'destination' as const,
            destination_id: selectedSource.destination_id,
            remote_path: selectedSource.remote_path,
            remote_filename: selectedSource.remote_filename,
            remote_file_id: selectedSource.remote_file_id,
          }

      if (!override) {
        try {
          const status = await backupApi.serverStatus(serverId)
          if (status?.data?.running && !finalOptions.force) {
            setStopConfirm({})
            return
          }
        } catch {
          /* EN: Proceed on server status check failure. JA: サーバー状態の取得失敗時は処理を継続。 */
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
        toast.error(extractErrorMessage(err, t('backup.restore_error'), t))
      }
    } finally {
      setSubmitting(false)
    }
  }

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
    // 不具合 ① (今回): 「削除済み」「アクセス不可」を完全に弾くため、
    //   blocked な source は別セクションで畳んで表示する。
    const decorated = sources.map((s) => ({
      source: s,
      ui: deriveSourceUi(s, checkingSources),
    }))
    const visible = decorated.filter((d) => !d.ui.blocked)
    const blocked = decorated.filter((d) => d.ui.blocked)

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
          <p className="text-xs text-gray-400 mb-3">{t('backup.source_select_hint')}</p>

          <div className="mb-3 flex items-center justify-between text-[11px] text-gray-400">
            {checkingSources ? (
              <span>{t('backup.source_checking_summary')}</span>
            ) : (
              <span>{t('backup.source_count', { count: visible.length + blocked.length })}</span>
            )}
            <button
              type="button"
              onClick={() => refreshSourceExistence(true)}
              disabled={checkingSources}
              className="flex items-center gap-1 text-blue-500 hover:underline disabled:opacity-40"
            >
              <RefreshCw size={12} className={checkingSources ? 'animate-spin' : ''} />
              {t('backup.source_recheck')}
            </button>
          </div>

          <div className="space-y-2 max-h-[60vh] overflow-y-auto">
            {visible.length === 0 && !checkingSources && (
              <div className="rounded-2xl border-2 border-dashed border-pastel-blue/30 p-4 text-center text-xs text-gray-400">
                {t('backup.source_no_available')}
              </div>
            )}
            {visible.map(({ source: s, ui }, i) => {
              const labelKey = STORAGE_LABEL_KEYS[s.storage_type] || ''
              const label = (labelKey && t(labelKey)) || s.label || s.destination_name || s.storage_type
              return (
                <button
                  key={`${s.storage_type}:${s.destination_id || ''}:${i}`}
                  type="button"
                  onClick={() => {
                    setSelectedSource(s)
                    setDecryptionPassword('')
                    setSubmittedPassword(undefined)
                    setPreviewErrorKey(null)
                  }}
                  disabled={!ui.selectable}
                  className="w-full flex items-center gap-3 rounded-2xl bg-pastel-blue/10 hover:bg-pastel-blue/20 dark:bg-dream-surface dark:hover:bg-dream-bg p-3 text-left disabled:opacity-50"
                  title={ui.warn ? t(ui.reasonKey) : undefined}
                >
                  <Folder size={18} className="text-yellow-400 shrink-0" />
                  <div className="flex-1 min-w-0">
                    <div className="font-bold text-sm text-gray-700 dark:text-white truncate">{label}</div>
                    <div className="text-[11px] text-gray-400 truncate">
                      {s.destination_name && s.destination_name !== label ? `${s.destination_name} · ` : ''}
                      {s.remote_path || s.remote_root || s.remote_filename || ''}
                    </div>
                  </div>
                  <span className={`text-[10px] font-black ${ui.toneClass}`}>{t(ui.reasonKey)}</span>
                </button>
              )
            })}

            {blocked.length > 0 && (
              <div className="pt-3 mt-3 border-t border-pastel-blue/20 space-y-2">
                <p className="text-[11px] font-black text-gray-400">
                  {t('backup.source_blocked_section')}
                </p>
                {blocked.map(({ source: s, ui }, i) => {
                  const labelKey = STORAGE_LABEL_KEYS[s.storage_type] || ''
                  const label = (labelKey && t(labelKey)) || s.label || s.destination_name || s.storage_type
                  return (
                    <div
                      key={`blocked:${s.storage_type}:${s.destination_id || ''}:${i}`}
                      className="w-full flex items-center gap-3 rounded-2xl bg-gray-50 dark:bg-dream-surface/40 p-3 text-left opacity-60"
                      title={t(ui.reasonKey)}
                    >
                      <Folder size={18} className="text-gray-300 shrink-0" />
                      <div className="flex-1 min-w-0">
                        <div className="font-bold text-sm text-gray-500 dark:text-gray-300 line-through truncate">{label}</div>
                        <div className="text-[11px] text-gray-400 truncate">
                          {s.destination_name && s.destination_name !== label ? `${s.destination_name} · ` : ''}
                          {s.remote_path || s.remote_root || s.remote_filename || ''}
                        </div>
                      </div>
                      <span className={`text-[10px] font-black ${ui.toneClass}`}>{t(ui.reasonKey)}</span>
                    </div>
                  )
                })}
              </div>
            )}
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
              onClick={() => {
                setSelectedSource(null)
                setSelectedLeaves(new Set())
                setDecryptionPassword('')
                setSubmittedPassword(undefined)
                setPreviewErrorKey(null)
              }}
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
                <div className="px-2 py-3 space-y-3">
                  <p className="text-xs font-bold text-red-500">{previewError}</p>
                  {(previewErrorKey === 'backup.notif.decryption_password_required' ||
                    previewErrorKey === 'backup.notif.decryption_failed' ||
                    backup.is_encrypted) && (
                    <div className="space-y-2 rounded-2xl border border-pastel-blue/40 bg-white/80 p-3 dark:border-dream-border dark:bg-dream-surface">
                      <label className="block text-[11px] font-bold text-gray-600 dark:text-gray-300">
                        <Lock size={12} className="mr-1 inline" />
                        {t('backup.decryption_password_label')}
                      </label>
                      <div className="flex flex-col gap-2 sm:flex-row">
                        <input
                          type="password"
                          value={decryptionPassword}
                          onChange={(e) => setDecryptionPassword(e.target.value)}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter') {
                              e.preventDefault()
                              const trimmed = decryptionPassword.trim()
                              if (trimmed) setSubmittedPassword(trimmed)
                            }
                          }}
                          placeholder={t('backup.decryption_password_placeholder')}
                          className="flex-1 rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-xs text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-bg dark:text-white"
                        />
                        <button
                          type="button"
                          onClick={() => {
                            const trimmed = decryptionPassword.trim()
                            if (trimmed) setSubmittedPassword(trimmed)
                          }}
                          disabled={!decryptionPassword.trim()}
                          className="btn-puffy px-4 py-1.5 text-xs font-black text-gray-700 disabled:cursor-not-allowed disabled:opacity-40"
                        >
                          {t('backup.decryption_unlock_btn')}
                        </button>
                      </div>
                    </div>
                  )}
                  {sources.length > 1 && (
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedSource(null)
                        setSelectedLeaves(new Set())
                        setDecryptionPassword('')
                        setSubmittedPassword(undefined)
                        setPreviewErrorKey(null)
                      }}
                      className="text-[11px] font-black text-blue-500 hover:underline"
                    >
                      {t('backup.source_filter_label')}
                    </button>
                  )}
                </div>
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

          <RestoreModeOptions
            overwrite={overwrite}
            onChangeOverwrite={setOverwrite}
            createSafetyBackup={createSafetyBackup}
            onChangeCreateSafetyBackup={setCreateSafetyBackup}
            autoStop={autoStop}
            onChangeAutoStop={setAutoStop}
            force={force}
            onChangeForce={setForce}
          />
        </div>

        <div className="pt-4 flex gap-3 mt-auto">
          <button onClick={onClose} className="flex-1 py-3 rounded-2xl border-2 border-gray-200 dark:border-dream-border text-gray-500 dark:text-gray-300 font-bold hover:bg-gray-50 dark:hover:bg-dream-bg">
            {t('common.cancel')}
          </button>
          <button
            onClick={() => setShowFinalConfirm(true)}
            disabled={submitting || !!previewError}
            className="flex-1 btn-puffy btn-puffy-danger py-3 text-white font-bold flex items-center justify-center gap-2 disabled:opacity-60"
          >
            <Download size={16} /> {submitting ? t('common.loading') : t('backup.execute_restore')}
          </button>
        </div>

        <ConfirmActionModal
          open={showFinalConfirm}
          tone="danger"
          loading={submitting}
          title={t('backup.restore_final_confirm_title')}
          description={t('backup.restore_final_confirm_desc', { name: backup.name })}
          details={[
            overwrite
              ? t('backup.restore_mode_overwrite')
              : t('backup.restore_mode_clean'),
            createSafetyBackup
              ? t('backup.restore_final_safety_on')
              : t('backup.restore_final_safety_off'),
          ]}
          confirmLabel={t('backup.execute_restore')}
          onCancel={() => setShowFinalConfirm(false)}
          onConfirm={() => {
            setShowFinalConfirm(false)
            void submit()
          }}
        />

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
