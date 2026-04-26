'use client'
/**
 * バックアップ対象 / 除外対象を選択するファイルマネージャー風ツリー UI。
 *
 * 修正 (今回):
 *  - 当初要件: 「バックアップ対象」「除外対象」の **どちらか一方** のみ設定する。
 *  - 親 (BackupProfileModal) からモード選択を受け取り、自分が反対側のときは
 *    `disabled` でクリックできず、見た目もグレーアウトさせる。
 *  - 文言はすべて i18n キー経由。
 */
import { useEffect, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ChevronRight, FileText, Folder, FolderOpen } from 'lucide-react'

import { fileApi } from '@/lib/api'
import { FileItem } from '@/types'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  serverId: string
  mode: 'include' | 'exclude'
  selected: string[]
  onChange: (paths: string[]) => void
  /**
   * 修正: 反対側のモードが選択されているときに true を渡し、
   *       入力を無効化（チェックボックスを disable + 半透明）する。
   */
  disabled?: boolean
}

interface NodeProps extends Props {
  item: FileItem
  level: number
}

export default function BackupPathTree(props: Props) {
  const [roots, setRoots] = useState<FileItem[]>([])
  const { t } = useI18n()

  useEffect(() => {
    fileApi.list(props.serverId)
      .then((res) => setRoots(res.data.items || []))
      .catch(() => setRoots([]))
  }, [props.serverId])

  return (
    <div
      className={`space-y-2 rounded-[28px] border border-pastel-blue/30 bg-white/60 p-4 dark:border-dream-border dark:bg-dream-surface/70 ${
        props.disabled ? 'opacity-50 pointer-events-none select-none' : ''
      }`}
      aria-disabled={props.disabled || undefined}
    >
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm font-black text-gray-700 dark:text-white">{props.mode === 'include' ? t('backup.include_paths') : t('backup.exclude_paths')}</p>
          <p className="text-xs text-gray-400">
            {props.disabled ? t('backup.target_mode_disabled_hint') : t('backup.tree_hint')}
          </p>
        </div>
        <span className="rounded-full bg-pastel-blue/30 px-3 py-1 text-xs font-bold text-gray-600 dark:bg-dream-bg dark:text-gray-200">{props.selected.length}</span>
      </div>
      <div className="max-h-80 overflow-y-auto rounded-2xl bg-white/70 p-2 dark:bg-dream-bg/70">
        {roots.map((item) => <PathNode key={item.path} item={item} level={0} {...props} />)}
      </div>
    </div>
  )
}

function PathNode({ serverId, item, level, mode, selected, onChange, disabled }: NodeProps) {
  const [expanded, setExpanded] = useState(false)
  const [children, setChildren] = useState<FileItem[]>([])
  const [loaded, setLoaded] = useState(false)
  const isChecked = selected.includes(item.path)

  useEffect(() => {
    if (!expanded || !item.is_dir || loaded) return
    fileApi.list(serverId, item.path)
      .then((res) => setChildren(res.data.items || []))
      .finally(() => setLoaded(true))
  }, [expanded, item.is_dir, item.path, loaded, serverId])

  const togglePath = () => {
    if (disabled) return
    const next = isChecked ? selected.filter((path) => path !== item.path) : [...selected, item.path]
    onChange(next)
  }

  return (
    <div>
      <div className="flex items-center gap-2 rounded-2xl px-2 py-2 text-sm text-gray-700 transition hover:bg-pastel-blue/10 dark:text-gray-200 dark:hover:bg-dream-surface" style={{ paddingLeft: `${level * 18 + 8}px` }}>
        {item.is_dir ? (
          <button type="button" onClick={() => setExpanded((current) => !current)} className="rounded-full p-1 hover:bg-white/70 dark:hover:bg-dream-bg">
            <ChevronRight size={14} className={`transition-transform ${expanded ? 'rotate-90' : ''}`} />
          </button>
        ) : <span className="w-6" />}
        <label className="flex flex-1 items-center gap-2">
          <input
            type="checkbox"
            checked={isChecked}
            onChange={togglePath}
            disabled={disabled}
            className="h-4 w-4 accent-pink-500 disabled:opacity-40"
          />
          {item.is_dir ? expanded ? <FolderOpen size={15} className="text-yellow-400" /> : <Folder size={15} className="text-yellow-400" /> : <FileText size={15} className="text-blue-400" />}
          <span className="truncate">{item.name}</span>
        </label>
        <span className="rounded-full bg-pastel-pink/20 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-gray-500 dark:bg-dream-bg dark:text-gray-300">{mode}</span>
      </div>
      <AnimatePresence initial={false}>
        {expanded && item.is_dir && (
          <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }}>
            {children.map((child) => <PathNode key={child.path} item={child} level={level + 1} serverId={serverId} mode={mode} selected={selected} onChange={onChange} disabled={disabled} />)}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
