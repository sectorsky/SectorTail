'use client'
/**
 * バックアップ対象 / 除外対象を選択するファイルマネージャー風ツリー UI。
 *
 * 修正 (今回):
 *  - 不具合 ③ : `mode` を切り替えても **再マウント・再 fetch されない**設計。
 *               旧実装は include/exclude を別ツリーとしてレンダリングしており、
 *               切替の度に root の取得から再実行されていたためちらつきが
 *               発生していた。
 *               本実装は単一の root list を保持し、`mode` 変更時はラベル・
 *               選択状態・チェックボックスの色などの「表示部分だけ」を更新する。
 *  - 不具合 ④ : ツリー上部の説明文を、選択中モードに応じた自然な日本語へ変更。
 *               翻訳キー (`backup.target_hint_include` / `backup.target_hint_exclude`)
 *               を新規追加。`tree_hint` は廃止 (互換のため lang ファイルには
 *               一応残置)。
 *  - i18n キー化済み。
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
   * 旧 API 互換のため残置。本コンポーネントではもう使わない (mode 切替で
   * 再マウントしないため、disabled 表示は不要になった)。
   */
  disabled?: boolean
}

interface NodeProps extends Props {
  item: FileItem
  level: number
}

export default function BackupPathTree(props: Props) {
  const [roots, setRoots] = useState<FileItem[]>([])
  const [loading, setLoading] = useState(true)
  const { t } = useI18n()

  // 修正 (不具合 ③):
  //   roots の fetch は serverId が変わったとき **だけ** 行う。
  //   mode 変更ではここに来ない (props.mode は依存配列に入れない)。
  useEffect(() => {
    let cancelled = false
    setLoading(true)
    fileApi.list(props.serverId)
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

  // 修正 (不具合 ④):
  //   モードに応じた自然な日本語説明文を出す。
  //   旧文言 「ファイルマネージャー風ツリーから対象を選択します。」 を廃止。
  const headerText = props.mode === 'include'
    ? t('backup.target_hint_include')
    : t('backup.target_hint_exclude')

  return (
    <div
      className="space-y-2 rounded-[28px] border border-pastel-blue/30 bg-white/60 p-4 dark:border-dream-border dark:bg-dream-surface/70"
    >
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm font-black text-gray-700 dark:text-white">
            {props.mode === 'include' ? t('backup.include_paths') : t('backup.exclude_paths')}
          </p>
          <p className="text-xs text-gray-400">{headerText}</p>
        </div>
        <span className="rounded-full bg-pastel-blue/30 px-3 py-1 text-xs font-bold text-gray-600 dark:bg-dream-bg dark:text-gray-200">
          {props.selected.length}
        </span>
      </div>
      {/*
        修正 (不具合 ③):
          コンテナ高さを固定気味に保ち、loading / empty / list の切替で
          ジャンプしないようにする (min-height で skeleton 表示用の余白を確保)。
      */}
      <div className="max-h-80 min-h-[8rem] overflow-y-auto rounded-2xl bg-white/70 p-2 dark:bg-dream-bg/70">
        {loading ? (
          <div className="flex h-32 items-center justify-center text-xs text-gray-400">
            {t('common.loading')}
          </div>
        ) : roots.length === 0 ? (
          <div className="flex h-32 items-center justify-center text-xs text-gray-400">
            {t('backup.tree_empty') || ''}
          </div>
        ) : (
          roots.map((item) => (
            <PathNode key={item.path} item={item} level={0} {...props} />
          ))
        )}
      </div>
    </div>
  )
}

function PathNode({ serverId, item, level, mode, selected, onChange }: NodeProps) {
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
    const next = isChecked ? selected.filter((path) => path !== item.path) : [...selected, item.path]
    onChange(next)
  }

  // 修正 (不具合 ③):
  //   バッジの色だけを mode で切り替え (再マウントしない)。
  const badgeClass = mode === 'include'
    ? 'bg-pastel-pink/20 text-rose-500 dark:bg-pink-500/15 dark:text-pink-200'
    : 'bg-amber-100 text-amber-600 dark:bg-amber-500/15 dark:text-amber-200'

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
            className="h-4 w-4 accent-pink-500"
          />
          {item.is_dir ? expanded ? <FolderOpen size={15} className="text-yellow-400" /> : <Folder size={15} className="text-yellow-400" /> : <FileText size={15} className="text-blue-400" />}
          <span className="truncate">{item.name}</span>
        </label>
        <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide ${badgeClass}`}>{mode}</span>
      </div>
      <AnimatePresence initial={false}>
        {expanded && item.is_dir && (
          <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }}>
            {children.map((child) => <PathNode key={child.path} item={child} level={level + 1} serverId={serverId} mode={mode} selected={selected} onChange={onChange} />)}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
