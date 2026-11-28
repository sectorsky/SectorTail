'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Header toolbar and reorder guidance banner for the Minecraft server list page.
 * JA: サーバー一覧ページ上部のツールバー（件数・各操作ボタン・並べ替え保存ボタン）と案内バナー。
 */

import { motion } from 'framer-motion'
import {
  AlertTriangle,
  ArrowUpDown,
  Check,
  HardDriveDownload,
  Plus,
  RefreshCw,
  X,
} from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

interface ServerListHeaderProps {
  serverCount: number
  ghostCount: number
  isReordering: boolean
  canReorder: boolean
  canCreate: boolean
  savingOrder: boolean
  onRefresh: () => void
  onStartReorder: () => void
  onCancelReorder: () => void
  onSaveOrder: () => void
  onOpenImport: () => void
  onOpenCreate: () => void
}

/**
 * EN: Render server list header controls, toggling between standard actions and reorder save/cancel controls.
 * JA: 通常操作ボタン群と並べ替え確定・キャンセルボタン群を切り替えて描画するヘッダーコンポーネント。
 */
export default function ServerListHeader({
  serverCount,
  ghostCount,
  isReordering,
  canReorder,
  canCreate,
  savingOrder,
  onRefresh,
  onStartReorder,
  onCancelReorder,
  onSaveOrder,
  onOpenImport,
  onOpenCreate,
}: ServerListHeaderProps) {
  const { t } = useI18n()

  return (
    <>
      <div className="flex items-center justify-between flex-wrap gap-2">
        <div className="flex items-center gap-3">
          <p className="text-sm text-gray-500 dark:text-gray-400 font-semibold">
            {serverCount} {t('servers.server_count')}
          </p>
          {ghostCount > 0 && (
            <span className="flex items-center gap-1.5 text-xs font-bold px-3 py-1 rounded-full bg-orange-100 dark:bg-orange-900/30 text-orange-600 dark:text-orange-300">
              <AlertTriangle size={12} /> {ghostCount} {t('servers.ghost_servers')}
            </span>
          )}
        </div>
        <div className="flex gap-2 flex-wrap">
          {isReordering ? (
            <>
              <motion.button
                whileHover={{ scale: 1.03 }}
                whileTap={{ scale: 0.97 }}
                onClick={onCancelReorder}
                disabled={savingOrder}
                className="flex items-center gap-2 px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border bg-white dark:bg-dream-surface text-gray-600 dark:text-gray-300 font-bold text-sm hover:bg-pastel-blue/10 shadow-sm transition-colors disabled:opacity-50"
              >
                <X size={15} /> {t('servers.reorder_cancel')}
              </motion.button>
              <motion.button
                whileHover={{ scale: 1.03 }}
                whileTap={{ scale: 0.97 }}
                onClick={onSaveOrder}
                disabled={savingOrder}
                className="flex items-center gap-2 px-4 py-2.5 btn-puffy btn-puffy-green text-gray-800 font-bold text-sm disabled:opacity-50"
              >
                <Check size={16} />
                {savingOrder ? t('servers.reorder_saving') : t('servers.reorder_save')}
              </motion.button>
            </>
          ) : (
            <>
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={onRefresh}
                className="p-2.5 rounded-xl bg-white dark:bg-dream-surface border border-pastel-blue/30 dark:border-dream-border shadow-sm"
              >
                <RefreshCw size={16} className="text-gray-500 dark:text-gray-300" />
              </motion.button>
              {canReorder && (
                <motion.button
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.95 }}
                  onClick={onStartReorder}
                  className="flex items-center gap-2 px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border bg-white dark:bg-dream-surface text-gray-600 dark:text-gray-300 font-bold text-sm hover:bg-pastel-blue/10 shadow-sm transition-colors"
                >
                  <ArrowUpDown size={15} /> {t('servers.reorder_mode')}
                </motion.button>
              )}
              {canCreate && (
                <motion.button
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.95 }}
                  onClick={onOpenImport}
                  className="flex items-center gap-2 px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border bg-white dark:bg-dream-surface text-gray-600 dark:text-gray-300 font-bold text-sm hover:bg-pastel-blue/10 shadow-sm transition-colors"
                >
                  <HardDriveDownload size={15} /> {t('servers.import_server')}
                </motion.button>
              )}
              {canCreate && (
                <motion.button
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.95 }}
                  onClick={onOpenCreate}
                  className="flex items-center gap-2 px-4 py-2.5 btn-puffy text-gray-700 font-bold text-sm"
                >
                  <Plus size={16} /> {t('servers.add_server')}
                </motion.button>
              )}
            </>
          )}
        </div>
      </div>

      {isReordering && (
        <div className="flex items-center gap-2.5 px-4 py-3 rounded-2xl bg-pastel-blue/20 dark:bg-dream-surface/80 border border-pastel-blue/40 dark:border-dream-border text-sm font-semibold text-gray-700 dark:text-gray-200 shadow-xs">
          <ArrowUpDown size={16} className="text-gray-500 dark:text-dream-neon-blue shrink-0" />
          <span>{t('servers.reorder_hint')}</span>
        </div>
      )}
    </>
  )
}
