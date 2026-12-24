'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Header toolbar and reorder guidance banner for the Minecraft server list page.
 * JA: サーバー一覧ページ上部のツールバー（件数・各操作ボタン・並べ替え保存ボタン）と案内バナー。
 */

import { AlertTriangle, ArrowUpDown, Boxes, Check, CheckSquare, FolderOpen, HardDriveDownload, Plus, RefreshCw, Search, X } from 'lucide-react'
import ActionMenu from '@/components/ui/ActionMenu'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { PERM } from '@/lib/permissions'

const BUTTON = 'inline-flex min-h-11 items-center gap-2 px-3 py-2 text-sm sm:px-4'

interface ServerListHeaderProps {
  serverCount: number
  ghostCount: number
  isReordering: boolean
  canReorder: boolean
  canGroup: boolean
  canCreate: boolean
  savingOrder: boolean
  onRefresh: () => void
  onStartReorder: () => void
  onCancelReorder: () => void
  onSaveOrder: () => void
  onOpenImport: () => void
  onOpenCreate: () => void
  onOpenFilters: () => void
  onOpenSelection: () => void
  onCreateGroup: () => void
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
  canGroup,
  canCreate,
  savingOrder,
  onRefresh,
  onStartReorder,
  onCancelReorder,
  onSaveOrder,
  onOpenImport,
  onOpenCreate,
  onOpenFilters,
  onOpenSelection,
  onCreateGroup,
}: ServerListHeaderProps) {
  const { t } = useI18n()
  const { hasPermission } = useAuth()

  return (
    <>
      <div className="flex items-center justify-between flex-wrap gap-2">
        <div className="flex items-center gap-3">
          <p className="text-sm text-gray-500 dark:text-gray-400 font-medium">
            {serverCount} {t('servers.server_count')}
          </p>
          {ghostCount > 0 && (
            <span className="flex items-center gap-1.5 text-xs font-bold px-3 py-1 rounded-full bg-orange-100 dark:bg-orange-900/30 text-orange-600 dark:text-orange-300">
              <AlertTriangle size={12} /> {ghostCount} {t('servers.ghost_servers')}
            </span>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          {isReordering ? (
            <>
              <button type="button" onClick={onCancelReorder} disabled={savingOrder} className={`btn-plain ${BUTTON}`}>
                <X size={16} aria-hidden="true" /> {t('servers.reorder_cancel')}
              </button>
              <button type="button" onClick={onSaveOrder} disabled={savingOrder} className={`btn-puffy ${BUTTON}`}>
                <Check size={16} aria-hidden="true" />
                {savingOrder ? t('servers.reorder_saving') : t('servers.reorder_save')}
              </button>
            </>
          ) : (
            <>
              {canCreate && (
                <>
                  <button type="button" onClick={onOpenCreate} className={`btn-puffy ${BUTTON}`}>
                    <Plus size={17} aria-hidden="true" /> {t('servers.add_server')}
                  </button>
                  <button type="button" onClick={onOpenImport} className={`btn-plain ${BUTTON}`}>
                    <HardDriveDownload size={16} aria-hidden="true" /> {t('servers.import_server')}
                  </button>
                </>
              )}
              <ActionMenu
                items={[
                  { key: 'filter', label: t('servers.filter_title'), icon: Search, onSelect: onOpenFilters, hidden: serverCount === 0 },
                  { key: 'bulk', label: t('servers.bulk_title'), icon: CheckSquare, onSelect: onOpenSelection, hidden: serverCount === 0 },
                  { key: 'reorder', label: t('servers.reorder_mode'), icon: ArrowUpDown, onSelect: onStartReorder, hidden: !canReorder },
                  { key: 'group', label: t('server_groups.create'), icon: Boxes, onSelect: onCreateGroup, hidden: !canGroup },
                  { key: 'files', label: t('nav.files'), icon: FolderOpen, href: '/files', hidden: !hasPermission(PERM.MENU_FILES_READ) },
                  { key: 'refresh', label: t('common.refresh'), icon: RefreshCw, onSelect: onRefresh },
                ]}
              />
            </>
          )}
        </div>
      </div>

      {isReordering && (
        <div className="flex items-center gap-2.5 px-4 py-3 rounded-2xl surface-inset text-sm font-medium text-gray-700 dark:text-gray-200 shadow-xs">
          <ArrowUpDown size={16} className="text-gray-500 dark:text-dream-neon-blue shrink-0" />
          <span>{t('servers.reorder_hint')}</span>
        </div>
      )}
    </>
  )
}
