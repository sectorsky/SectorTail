'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Breadcrumb navigation bar for filesystem hierarchy navigation in file manager.
 * JA: ファイル管理画面でディレクトリ階層をナビゲーションするためのパンくずリストコンポーネント。
 */
import { motion } from 'framer-motion'
import { Server, ChevronRight } from 'lucide-react'

/**
 * EN: Props for FileBreadcrumbs component.
 * JA: FileBreadcrumbs コンポーネントのプロパティ定義。
 */
interface Props {
  serverName: string
  currentPath: string
  onNavigate: (path: string) => void
}

export default function FileBreadcrumbs({ serverName, currentPath, onNavigate }: Props) {
  const parts = currentPath.split('/').filter(Boolean)

  return (
    <div className="flex items-center gap-1.5 flex-wrap text-sm">
      <motion.button
        whileHover={{ scale: 1.05 }}
        whileTap={{ scale: 0.95 }}
        onClick={() => onNavigate('')}
        className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full font-bold transition-all ${
          parts.length === 0
            ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-800 shadow-btn'
            : 'bg-white dark:bg-dream-surface border-2 border-pastel-blue/30 text-gray-500 hover:bg-pastel-blue/10'
        }`}
      >
        <Server size={14} className={parts.length === 0 ? 'text-blue-700' : 'text-gray-400'} />
        {serverName}
      </motion.button>

      {parts.map((part, idx) => {
        const path = parts.slice(0, idx + 1).join('/')
        const isLast = idx === parts.length - 1

        return (
          <div key={path} className="flex items-center gap-1.5">
            <ChevronRight size={14} className="text-gray-300" />
            <motion.button
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={() => onNavigate(path)}
              className={`px-3 py-1.5 rounded-full font-bold transition-all ${
                isLast
                  ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-800 shadow-btn'
                  : 'bg-white dark:bg-dream-surface border-2 border-pastel-blue/30 text-gray-500 hover:bg-pastel-blue/10'
              }`}
            >
              {part}
            </motion.button>
          </div>
        )
      })}
    </div>
  )
}
