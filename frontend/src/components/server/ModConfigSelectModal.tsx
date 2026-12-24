'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Lets the user pick which settings file to open when a mod or plugin has more than one.
 * JA: 設定ファイルが複数ある Mod・プラグインで、開くファイルを選ぶダイアログ。
 */
import { ChevronRight, FileCode } from 'lucide-react'
import Dialog from '@/components/ui/Dialog'
import { useI18n } from '@/contexts/I18nContext'

interface ModConfigSelectModalProps {
  open: boolean
  filename: string
  candidates: string[]
  onSelect: (path: string) => void
  onClose: () => void
}

export default function ModConfigSelectModal({ open, filename, candidates, onSelect, onClose }: ModConfigSelectModalProps) {
  const { t } = useI18n()
  return (
    <Dialog open={open} onClose={onClose} title={t('api.mods.select_config_title')} description={t('api.mods.select_config_desc', { name: filename })}>
      <ul className="space-y-2">
        {candidates.map((path) => (
          <li key={path}>
            <button type="button" onClick={() => onSelect(path)} className="flex min-h-12 w-full items-center gap-3 rounded-2xl border-2 border-pastel-blue/40 px-4 py-2.5 text-left transition-colors hover:bg-pastel-blue/15 dark:border-dream-border dark:hover:bg-dream-bg/60">
              <FileCode size={18} aria-hidden="true" className="shrink-0 text-blue-600 dark:text-dream-neon-blue" />
              <span className="min-w-0 flex-1 break-all font-mono text-sm font-bold text-gray-800 dark:text-gray-100">{path}</span>
              <ChevronRight size={18} aria-hidden="true" className="shrink-0 text-gray-400" />
            </button>
          </li>
        ))}
      </ul>
    </Dialog>
  )
}
