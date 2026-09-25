'use client'
/**
 * LocalServerDirectoryPicker.tsx
 *
 * 既存サーバー登録 (SERVERS_DIR 直下) の未登録フォルダを一覧取得し、
 * プルダウン選択できるコンポーネント (REQ-003 / REQ-004)。
 *
 * 規約:
 *   - DESIGN.md / AGENTS.md 準拠 (HEX 直書き禁止、dark: 必須、rounded-xl)。
 *   - i18n キーを完全利用しテキストをハードコードしない。
 *   - 取得失敗時も手入力入力欄を妨げない。
 */
import { useEffect, useState } from 'react'
import { AlertCircle, Folder, Loader2 } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'

export interface LocalDirectoryItem {
  name: string
  path: string
}

interface Props {
  selectedPath?: string
  onSelect: (item: LocalDirectoryItem) => void
}

const SELECT_CLS =
  'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue text-sm shadow-sm transition-colors'

export default function LocalServerDirectoryPicker({ selectedPath, onSelect }: Props) {
  const { t } = useI18n()
  const [items, setItems] = useState<LocalDirectoryItem[]>([])
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState(false)

  useEffect(() => {
    let active = true
    const fetchDirectories = async () => {
      setLoading(true)
      setLoadError(false)
      try {
        const res = await (serverApi as any).importListLocalDirectories()
        if (active) {
          setItems(res?.data?.items || [])
        }
      } catch {
        if (active) {
          setLoadError(true)
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }
    void fetchDirectories()
    return () => {
      active = false
    }
  }, [])

  if (loading) {
    return (
      <div className="flex items-center gap-2 px-3 py-2.5 rounded-xl bg-pastel-blue/10 dark:bg-dream-surface/40 border border-pastel-blue/30 dark:border-dream-border text-xs text-gray-500 dark:text-gray-400">
        <Loader2 size={14} className="animate-spin text-pastel-blue" />
        <span>{t('import.local_directory_loading')}</span>
      </div>
    )
  }

  if (loadError) {
    return (
      <div className="flex items-center gap-2 px-3 py-2.5 rounded-xl bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-xs text-red-500 font-semibold">
        <AlertCircle size={14} />
        <span>{t('import.local_directory_load_failed')}</span>
      </div>
    )
  }

  if (items.length === 0) {
    return (
      <div className="flex items-center gap-2 px-3 py-2.5 rounded-xl bg-gray-50 dark:bg-dream-surface/30 border border-gray-200 dark:border-dream-border text-xs text-gray-400">
        <Folder size={14} />
        <span>{t('import.local_directory_none')}</span>
      </div>
    )
  }

  return (
    <div>
      <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
        {t('import.local_directory_select')}
      </label>
      <select
        value={selectedPath || ''}
        onChange={(e) => {
          const val = e.target.value
          const found = items.find((i) => i.path === val)
          if (found) {
            onSelect(found)
          }
        }}
        className={SELECT_CLS}
      >
        <option value="">
          -- {t('import.local_directory_select')} --
        </option>
        {items.map((it) => (
          <option key={it.path} value={it.path}>
            {it.name}
          </option>
        ))}
      </select>
    </div>
  )
}
