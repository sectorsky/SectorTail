'use client'

/**
 * EN: File tree component for selecting included and excluded backup paths with tri-state selection.
 * JA: 3状態チェックボックスを備えたバックアップ対象および除外対象パス選択ファイルツリーコンポーネント。
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ChevronRight, FileText, Folder, FolderOpen } from 'lucide-react'

import { fileApi } from '@/lib/api'
import { FileItem } from '@/types'
import { useI18n } from '@/contexts/I18nContext'

/**
 * EN: File names strictly hidden from backup path selection UI.
 * JA: バックアップ対象選択 UI から完全に除外・非表示とするファイル名。
 */
const HIDDEN_FILE_NAMES = new Set<string>(['session.lock'])

/**
 * EN: Determines whether a file item is hidden from UI display and calculations.
 * JA: ファイル項目が UI 表示および集計から除外される対象かを判定します。
 */
function isHiddenForBackupTree(item: FileItem): boolean {
  return !item.is_dir && HIDDEN_FILE_NAMES.has(item.name)
}

/**
 * EN: Filters out excluded system files such as session.lock from tree items.
 * JA: session.lock 等のシステムファイルを除外するツリー表示用フィルタ。
 */
function visibleItems(items: FileItem[]): FileItem[] {
  return items.filter((it) => !isHiddenForBackupTree(it))
}

interface Props {
  serverId: string
  mode: 'include' | 'exclude'
  selected: string[]
  onChange: (paths: string[]) => void
  /**
   * EN: Optional disabled state.
   * JA: 無効化状態フラグ。
   */
  disabled?: boolean
}

type SelState = 'checked' | 'indeterminate' | 'unchecked'

interface TreeCtxValue {
  selected: string[]
  setSelected: (next: string[]) => void
  loadedMap: Map<string, FileItem[]>
  registerLoaded: (dirPath: string, items: FileItem[]) => void
  computeState: (item: FileItem) => SelState
  toggleNode: (item: FileItem) => void
}

const TreeCtx = createContext<TreeCtxValue | null>(null)
const useTreeCtx = (): TreeCtxValue => {
  const v = useContext(TreeCtx)
  if (!v) throw new Error('TreeCtx not provided')
  return v
}

/**
 * EN: Determines whether a path is a strict descendant of an ancestor path.
 * JA: パスが祖先パスの真の子孫であるかを判定します（'/' 区切り）。
 */
function isDescendantOf(path: string, anc: string): boolean {
  if (!anc) return false
  return path.startsWith(anc + '/')
}

/**
 * EN: Expands an ancestor directory into loaded children while excluding target path.
 * JA: 祖先ディレクトリを展開し、対象パスを除外した兄弟要素リストへと置換します。
 */
function expandAncestorExcluding(
  selected: string[],
  ancestorPath: string,
  targetPath: string,
  loadedMap: Map<string, FileItem[]>,
): string[] {
  const result = selected.filter((p) => p !== ancestorPath)
  const expand = (dirPath: string) => {
    const children = loadedMap.get(dirPath)
    if (!children || children.length === 0) {
      // children 未ロード: 安全側に倒し、何も追加しない (= ancestor 全解除と同等)。
      // UX 上はディレクトリを展開した状態で操作するため通常はここに来ない。
      return
    }
    for (const c of children) {
      if (isHiddenForBackupTree(c)) continue
      if (c.path === targetPath) continue
      if (targetPath.startsWith(c.path + '/')) {
        // c は target への経路上 → さらに展開
        expand(c.path)
      } else {
        // 無関係の枝 → 全選択維持
        result.push(c.path)
      }
    }
  }
  expand(ancestorPath)
  return result
}

export default function BackupPathTree(props: Props) {
  const [roots, setRoots] = useState<FileItem[]>([])
  const [loading, setLoading] = useState(true)
  const { t } = useI18n()

  // root fetch は serverId が変わったときのみ
  useEffect(() => {
    let cancelled = false
    setLoading(true)
    fileApi
      .list(props.serverId)
      .then((res) => {
        if (cancelled) return
        setRoots(res.data.items || [])
      })
      .catch(() => {
        if (cancelled) return
        setRoots([])
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [props.serverId])

  // ----- 各ディレクトリの直下要素を蓄積 (tri-state 計算 / 兄弟展開に使う) -----
  const [loadedMap, setLoadedMap] = useState<Map<string, FileItem[]>>(() => new Map())
  // root を loadedMap に登録 (キー "" = root)
  useEffect(() => {
    setLoadedMap((prev) => {
      const next = new Map(prev)
      next.set('', roots)
      return next
    })
  }, [roots])

  const registerLoaded = useCallback((dirPath: string, items: FileItem[]) => {
    setLoadedMap((prev) => {
      const next = new Map(prev)
      next.set(dirPath, items)
      return next
    })
  }, [])

  // ----- 状態計算 (tri-state) -----
  // 再帰呼び出しで stack overflow しないよう、loadedMap が無いところは
  // descendants 包含チェックでフォールバックする。
  const selected = props.selected
  const computeState = useCallback(
    (item: FileItem): SelState => {
      if (selected.includes(item.path)) return 'checked'
      for (const s of selected) {
        if (isDescendantOf(item.path, s)) return 'checked'
      }
      if (!item.is_dir) return 'unchecked'
      const children = loadedMap.get(item.path)
      if (!children || children.length === 0) {
        const hasDescendant = selected.some((s) => isDescendantOf(s, item.path))
        return hasDescendant ? 'indeterminate' : 'unchecked'
      }
      // children ロード済み → 直下から再帰判定 (session.lock は除外)
      let allChecked = true
      let anyChecked = false
      let visibleCount = 0
      for (const c of children) {
        if (isHiddenForBackupTree(c)) continue
        visibleCount += 1
        const s = computeState(c)
        if (s === 'checked') {
          anyChecked = true
        } else if (s === 'indeterminate') {
          anyChecked = true
          allChecked = false
        } else {
          allChecked = false
        }
      }
      if (visibleCount === 0) return 'unchecked'
      if (allChecked) return 'checked'
      if (anyChecked) return 'indeterminate'
      return 'unchecked'
    },
    [selected, loadedMap],
  )

  const toggleNode = useCallback(
    (item: FileItem) => {
      if (isHiddenForBackupTree(item)) return
      const state = computeState(item)
      if (state === 'checked') {
        // 解除する
        if (selected.includes(item.path)) {
          const next = selected.filter(
            (p) => p !== item.path && !isDescendantOf(p, item.path),
          )
          props.onChange(next)
          return
        }
        // 祖先で覆われている → 兄弟へ展開
        const ancestor = selected.find((p) => isDescendantOf(item.path, p))
        if (ancestor) {
          const next = expandAncestorExcluding(selected, ancestor, item.path, loadedMap)
          props.onChange(next)
          return
        }
        // 直下が全選択 → そこをまとめて外す
        // (ここに到達するのは「item.path 自体は selected に無いが children が全選択
        //  → checked と判定された」ケース。loadedMap 上の子孫から取り除く)
        const next = selected.filter(
          (p) => p !== item.path && !isDescendantOf(p, item.path),
        )
        props.onChange(next)
      } else {
        // 選択する
        // item.path 配下の既存選択は親に集約されるので削除
        const filtered = selected.filter(
          (p) => p !== item.path && !isDescendantOf(p, item.path),
        )
        // 祖先で既に覆われている場合は何もしない (チェック表示は維持されている)
        const coveredByAncestor = filtered.some((p) => isDescendantOf(item.path, p))
        if (coveredByAncestor) {
          // ロジック上ここに来ると state は既に 'checked' なので分岐外 — 念のため no-op。
          props.onChange(filtered)
          return
        }
        props.onChange([...filtered, item.path])
      }
    },
    [selected, loadedMap, computeState, props],
  )

  const ctxValue = useMemo<TreeCtxValue>(
    () => ({
      selected,
      setSelected: props.onChange,
      loadedMap,
      registerLoaded,
      computeState,
      toggleNode,
    }),
    [selected, props.onChange, loadedMap, registerLoaded, computeState, toggleNode],
  )

  // モードに応じた説明 / 注意書き
  const headerText =
    props.mode === 'include' ? t('backup.target_hint_include') : t('backup.target_hint_exclude')
  const emptyHint =
    props.mode === 'include'
      ? t('backup.target_empty_full_backup_include')
      : t('backup.target_empty_full_backup_exclude')

  const visibleRoots = visibleItems(roots)

  return (
    <TreeCtx.Provider value={ctxValue}>
      <div className="space-y-2 rounded-[28px] border border-pastel-blue/30 bg-white/60 p-4 dark:border-dream-border dark:bg-dream-surface/70">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-sm font-black text-gray-700 dark:text-white">
              {props.mode === 'include' ? t('backup.include_paths') : t('backup.exclude_paths')}
            </p>
            <p className="text-xs text-gray-400">{headerText}</p>
          </div>
          <span className="rounded-full bg-pastel-blue/30 px-3 py-1 text-xs font-bold text-gray-600 dark:bg-dream-bg dark:text-gray-200">
            {selected.length}
          </span>
        </div>
        {/* EN: Clarifies behavior when no paths are explicitly selected. JA: 何も選択されていない場合の動作を明示する注記。 */}
        {selected.length === 0 && (
          <div className="rounded-2xl border border-amber-200/60 bg-amber-50/60 px-3 py-2 text-[11px] font-bold text-amber-700 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-200">
            {emptyHint}
          </div>
        )}
        <div className="max-h-80 min-h-[8rem] overflow-y-auto rounded-2xl bg-white/70 p-2 dark:bg-dream-bg/70">
          {loading ? (
            <div className="flex h-32 items-center justify-center text-xs text-gray-400">
              {t('common.loading')}
            </div>
          ) : visibleRoots.length === 0 ? (
            <div className="flex h-32 items-center justify-center text-xs text-gray-400">
              {t('backup.tree_empty') || ''}
            </div>
          ) : (
            visibleRoots.map((item) => (
              <PathNode key={item.path} item={item} level={0} mode={props.mode} serverId={props.serverId} />
            ))
          )}
        </div>
      </div>
    </TreeCtx.Provider>
  )
}

interface NodeProps {
  item: FileItem
  level: number
  mode: 'include' | 'exclude'
  serverId: string
}

function PathNode({ serverId, item, level, mode }: NodeProps) {
  const ctx = useTreeCtx()
  const [expanded, setExpanded] = useState(false)
  const [children, setChildren] = useState<FileItem[]>([])
  const [loaded, setLoaded] = useState(false)

  // tri-state checkbox を反映するための DOM ref
  const checkboxRef = useRef<HTMLInputElement | null>(null)

  // 不具合③: 直下を fetch して loadedMap にも反映する。
  // 展開していなくても親 indeterminate を正しく出すため、初回マウント時に
  // ディレクトリ直下を 1 回だけ取得しておくのが理想だが、サーバ負荷軽減のため
  // ここではユーザーが展開した時に取得 + 親の状態は loadedMap キャッシュを利用する。
  useEffect(() => {
    if (!expanded || !item.is_dir || loaded) return
    fileApi
      .list(serverId, item.path)
      .then((res) => {
        const items: FileItem[] = res.data.items || []
        setChildren(items)
        ctx.registerLoaded(item.path, items)
      })
      .finally(() => setLoaded(true))
  }, [expanded, item.is_dir, item.path, loaded, serverId, ctx])

  const state = ctx.computeState(item)
  const isChecked = state === 'checked'
  const isIndeterminate = state === 'indeterminate'

  // ネイティブ checkbox の indeterminate は DOM プロパティで設定する必要あり
  useEffect(() => {
    if (checkboxRef.current) {
      checkboxRef.current.indeterminate = isIndeterminate
    }
  }, [isIndeterminate, isChecked])

  // バッジ色 (mode に応じて変える / 再マウント不要)
  const badgeClass =
    mode === 'include'
      ? 'bg-pastel-pink/20 text-rose-500 dark:bg-pink-500/15 dark:text-pink-200'
      : 'bg-amber-100 text-amber-600 dark:bg-amber-500/15 dark:text-amber-200'

  const visibleChildren = visibleItems(children)

  return (
    <div>
      <div
        className="flex items-center gap-2 rounded-2xl px-2 py-2 text-sm text-gray-700 transition hover:bg-pastel-blue/10 dark:text-gray-200 dark:hover:bg-dream-surface"
        style={{ paddingLeft: `${level * 18 + 8}px` }}
      >
        {item.is_dir ? (
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="rounded-full p-1 hover:bg-white/70 dark:hover:bg-dream-bg"
          >
            <ChevronRight size={14} className={`transition-transform ${expanded ? 'rotate-90' : ''}`} />
          </button>
        ) : (
          <span className="w-6" />
        )}
        <label className="flex flex-1 items-center gap-2">
          <input
            ref={checkboxRef}
            type="checkbox"
            checked={isChecked}
            onChange={() => ctx.toggleNode(item)}
            className="h-4 w-4 accent-pink-500"
            aria-checked={isIndeterminate ? 'mixed' : isChecked}
          />
          {item.is_dir ? (
            expanded ? (
              <FolderOpen size={15} className="text-yellow-400" />
            ) : (
              <Folder size={15} className="text-yellow-400" />
            )
          ) : (
            <FileText size={15} className="text-blue-400" />
          )}
          <span className="truncate">{item.name}</span>
        </label>
        <span
          className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide ${badgeClass}`}
        >
          {mode}
        </span>
      </div>
      <AnimatePresence initial={false}>
        {expanded && item.is_dir && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
          >
            {visibleChildren.map((child) => (
              <PathNode
                key={child.path}
                item={child}
                level={level + 1}
                serverId={serverId}
                mode={mode}
              />
            ))}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
