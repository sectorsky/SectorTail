'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Floating contextual menu providing file manipulation actions with viewport boundary protection.
 * JA: 画面外へのはみ出し防止機能を備えたファイル操作用フローティングコンテキストメニュー。
 */

import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { FileItem } from '@/types'
import {
  FolderOpen, Edit2, Copy, MoveRight, ClipboardPaste,
  Download, Trash2, FileArchive, FileBox, Type, ArrowLeftRight, Shield
} from 'lucide-react'
import { isExtractableArchive } from '@/lib/archiveUtils'

export interface ContextMenuState {
  x: number
  y: number
  item: FileItem | null
}

interface Props {
  state: ContextMenuState | null
  onClose: () => void
  onAction: (action: string, item: FileItem) => void
  canPaste: boolean
  /**
   * EN: File write and delete permission flags.
   * JA: ファイル書き込みおよび削除権限フラグ。
   */
  canWrite: boolean
  canDelete: boolean
  t: (key: string) => string
}

/**
 * EN: Edge viewport padding margin in pixels.
 * JA: 画面外縁とメニューの間に確保するパディング余白（ピクセル）。
 */
const VIEWPORT_MARGIN = 8

export default function FileContextMenu({ state, onClose, onAction, canPaste, canWrite, canDelete, t }: Props) {
  const menuRef = useRef<HTMLDivElement>(null)

  /**
   * EN: Clamps context menu position to prevent viewport overflow on small or narrow screens.
   * JA: 画面外へのはみ出しを防ぐため実 DOM サイズに基づいてメニュー座標をクランプします。
   */
  const [pos, setPos] = useState<{ top: number; left: number } | null>(null)

  useLayoutEffect(() => {
    if (!state) {
      setPos(null)
      return
    }
    const el = menuRef.current
    if (!el) return

    // visualViewport が使える環境 (モバイル / Termux のブラウザ) では、
    // ソフトキーボードやアドレスバーによる可視領域縮小も考慮できる。
    const vv = typeof window !== 'undefined' ? window.visualViewport : undefined
    const viewportWidth = vv?.width ?? window.innerWidth
    const viewportHeight = vv?.height ?? window.innerHeight
    const viewportOffsetLeft = vv?.offsetLeft ?? 0
    const viewportOffsetTop = vv?.offsetTop ?? 0

    // requestAnimationFrame でレイアウト確定後の実寸を取得
    const raf = requestAnimationFrame(() => {
      const rect = el.getBoundingClientRect()
      const menuWidth = rect.width
      const menuHeight = rect.height

      const minLeft = viewportOffsetLeft + VIEWPORT_MARGIN
      const minTop = viewportOffsetTop + VIEWPORT_MARGIN
      const maxLeft = viewportOffsetLeft + viewportWidth - menuWidth - VIEWPORT_MARGIN
      const maxTop = viewportOffsetTop + viewportHeight - menuHeight - VIEWPORT_MARGIN

      // 座標決定:
      //   ・要求座標 (state.x / state.y) を尊重
      //   ・右/下がはみ出るなら「クリック位置の左/上に反転」ではなく、
      //     まずは maxLeft/maxTop へ寄せる (ユーザーのカーソル近くを維持)
      //   ・それでもメニュー高/幅が viewport より大きい極端なケースは
      //     minLeft/minTop で頭打ちにする
      let left = Math.min(state.x, maxLeft)
      let top = Math.min(state.y, maxTop)
      left = Math.max(left, minLeft)
      top = Math.max(top, minTop)

      // メニュー自体が viewport より大きい場合 (項目が非常に多い + 極小画面) は
      // 上端/左端合わせにして、少なくとも上と左は必ず画面内に出す。
      if (menuHeight + VIEWPORT_MARGIN * 2 > viewportHeight) {
        top = minTop
      }
      if (menuWidth + VIEWPORT_MARGIN * 2 > viewportWidth) {
        left = minLeft
      }

      setPos({ top, left })
    })

    return () => cancelAnimationFrame(raf)
  }, [state])

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        onClose()
      }
    }
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    // 画面リサイズ / スクロール / visualViewport 変化で位置がずれるので閉じる
    const handleReflow = () => onClose()

    if (state) {
      document.addEventListener('mousedown', handleClickOutside)
      document.addEventListener('keydown', handleEsc)
      window.addEventListener('resize', handleReflow)
      window.addEventListener('scroll', handleReflow, true)
      window.visualViewport?.addEventListener('resize', handleReflow)
    }
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
      document.removeEventListener('keydown', handleEsc)
      window.removeEventListener('resize', handleReflow)
      window.removeEventListener('scroll', handleReflow, true)
      window.visualViewport?.removeEventListener('resize', handleReflow)
    }
  }, [state, onClose])

  if (!state || !state.item) return null

  const { item } = state
  // 共通ユーティリティで解凍可否判定 (バッチ側と揃える)
  const isArchive = isExtractableArchive(item.name)

  const handle = (action: string) => {
    onAction(action, item)
    onClose()
  }

  // 実寸計測が終わるまでは opacity:0 で画面外に置いて "ちらつき" を防ぐ。
  const style: React.CSSProperties = pos
    ? { top: pos.top, left: pos.left, opacity: 1 }
    : {
        // 計測中: 一旦オフスクリーンで描画してサイズだけ確定
        top: -9999,
        left: -9999,
        opacity: 0,
        pointerEvents: 'none',
      }

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 z-50 bg-black/10 backdrop-blur-[1px]"
        onContextMenu={e => e.preventDefault()}
      >
        <motion.div
          ref={menuRef}
          initial={{ scale: 0.9, opacity: 0, y: -10 }}
          animate={{ scale: 1, opacity: 1, y: 0 }}
          exit={{ scale: 0.9, opacity: 0 }}
          transition={{ type: 'spring', damping: 25, stiffness: 400 }}
          style={style}
          // EN: Constrain height and enable vertical scroll for long menus while preserving the w-56 width.
          // JA: 大量項目でもビューポート内に収まるよう最大高さと縦スクロールを設定しつつ w-56 幅を維持する。
          className="absolute w-56 max-h-[85vh] overflow-y-auto bg-white/90 dark:bg-dream-surface/90 backdrop-blur-md rounded-2xl shadow-puffy border border-pastel-blue/30 dark:border-dream-border p-2 flex flex-col gap-1"
        >
          <div className="px-3 py-2 border-b border-gray-100 dark:border-dream-border mb-1">
            <p className="text-xs font-black text-gray-500 truncate">{item.name}</p>
          </div>

          <MenuItem icon={item.is_dir ? FolderOpen : Edit2} label={t('files.open')} onClick={() => handle('open')} color="text-blue-500" />
          {/* EN: Rename action requiring write permission. JA: 書き込み権限が必要なリネーム操作。 */}
          {canWrite && (
            <>
              <MenuItem icon={Type} label={t('files.rename')} onClick={() => handle('rename')} />
              <MenuItem icon={Shield} label={t('files.chmod')} onClick={() => handle('chmod')} />
            </>
          )}
          <div className="h-px bg-gray-100 dark:bg-dream-border my-1" />
          
          {/* EN: Copy/move/paste actions requiring write permission. JA: 書き込み権限が必要なコピー/移動/貼り付け操作。 */}
          {canWrite && (
            <>
              <MenuItem icon={Copy} label={t('files.copy')} onClick={() => handle('copy')} />
              <MenuItem icon={MoveRight} label={t('files.move')} onClick={() => handle('move')} />
            </>
          )}
          {canWrite && canPaste && item.is_dir && (
            <MenuItem icon={ClipboardPaste} label={t('files.paste')} onClick={() => handle('paste')} color="text-green-500" />
          )}

          {/* EN: Cross-server transfer menu item. JA: サーバー間転送メニュー項目。 */}
          <MenuItem icon={ArrowLeftRight} label={t('transfer.menu_label')} onClick={() => handle('transfer')} color="text-indigo-500" />

          <div className="h-px bg-gray-100 dark:bg-dream-border my-1" />
          
          {/* EN: Archive/extract actions requiring write permission. JA: 書き込み権限が必要な圧縮/解凍操作。 */}
          {canWrite && (
            <MenuItem icon={FileArchive} label={t('files.archive')} onClick={() => handle('compress')} />
          )}
          {isArchive && canWrite && (
            <MenuItem icon={FileBox} label={t('files.extract')} onClick={() => handle('extract')} color="text-purple-500" />
          )}
          
          <MenuItem
            icon={Download}
            label={item.is_dir ? t('files.download_zip') : t('files.download')}
            onClick={() => handle('download')}
          />
          
          <div className="h-px bg-gray-100 dark:bg-dream-border my-1" />
          {/* EN: Delete action requiring delete permission. JA: 削除権限が必要な削除操作。 */}
          {canDelete && (
            <MenuItem icon={Trash2} label={t('files.delete')} onClick={() => handle('delete')} color="text-red-500" />
          )}
        </motion.div>
      </motion.div>
    </AnimatePresence>
  )
}

function MenuItem({ icon: Icon, label, onClick, color = 'text-gray-600 dark:text-gray-300' }: any) {
  return (
    <button
      onClick={onClick}
      className={`flex items-center gap-3 px-3 py-2 rounded-xl hover:bg-pastel-blue/20 dark:hover:bg-dream-bg transition-colors text-sm font-bold w-full text-left ${color}`}
    >
      <Icon size={16} />
      {label}
    </button>
  )
}
