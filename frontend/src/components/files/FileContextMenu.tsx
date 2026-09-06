import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { FileItem } from '@/types'
import {
  FolderOpen, Edit2, Copy, MoveRight, ClipboardPaste,
  Download, Trash2, FileArchive, FileBox, Type, ArrowLeftRight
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
  /** [今回追加] server.file.write / server.file.delete 権限。 */
  canWrite: boolean
  canDelete: boolean
  t: (key: string) => string
}

/**
 * 画面端の余白 (メニューと画面外縁の間に必ず確保する px)。
 * PC でも Termux/モバイルでもタップ/カーソル操作が破綻しない値に調整。
 */
const VIEWPORT_MARGIN = 8

export default function FileContextMenu({ state, onClose, onAction, canPaste, canWrite, canDelete, t }: Props) {
  const menuRef = useRef<HTMLDivElement>(null)

  /**
   * [改修②] 画面端でのメニューはみ出し対策。
   *
   * 旧実装は `Math.min(y, innerHeight - 300)` のように「高さ 300px 決め打ち」で
   * クランプしていたため、
   *   ・実際のメニュー高さが 300px より大きいと下端がはみ出す
   *   ・小さい画面（Termux 縦持ち等）ではメニュー上端が画面上端を突き抜ける
   *   ・幅も 220px 決め打ちで左端はみ出しには未対応
   * という不具合があった。
   *
   * 新実装:
   *   1. 一旦画面外 (opacity:0) にレンダリングして実寸を測定
   *   2. viewport (visualViewport 優先, なければ window) と実寸から
   *      左右上下すべてクランプした最終座標を確定
   *   3. その座標にメニューを表示する
   *
   * これにより「メニュー項目数が増えても」「小さな画面でも」
   * 必ず画面内に収まる。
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

  // [改修②] 実寸計測が終わるまでは opacity:0 で画面外に置いて "ちらつき" を防ぐ。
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
          // [改修②] 大量項目でも viewport 内に収まるよう max-h と overflow-y-auto を付与。
          // 幅は従来の w-56 を維持。
          className="absolute w-56 max-h-[85vh] overflow-y-auto bg-white/90 dark:bg-dream-surface/90 backdrop-blur-md rounded-2xl shadow-puffy border border-pastel-blue/30 dark:border-dream-border p-2 flex flex-col gap-1"
        >
          <div className="px-3 py-2 border-b border-gray-100 dark:border-dream-border mb-1">
            <p className="text-xs font-black text-gray-500 truncate">{item.name}</p>
          </div>

          <MenuItem icon={item.is_dir ? FolderOpen : Edit2} label={t('files.open')} onClick={() => handle('open')} color="text-blue-500" />
          {/* [今回追加] リネームは server.file.write 権限保持時のみ表示 */}
          {canWrite && (
            <MenuItem icon={Type} label={t('files.rename')} onClick={() => handle('rename')} />
          )}
          <div className="h-px bg-gray-100 dark:bg-dream-border my-1" />
          
          {/* [今回追加] コピー / 移動 / 貼り付けは server.file.write 権限保持時のみ表示 */}
          {canWrite && (
            <>
              <MenuItem icon={Copy} label={t('files.copy')} onClick={() => handle('copy')} />
              <MenuItem icon={MoveRight} label={t('files.move')} onClick={() => handle('move')} />
            </>
          )}
          {canWrite && canPaste && item.is_dir && (
            <MenuItem icon={ClipboardPaste} label={t('files.paste')} onClick={() => handle('paste')} color="text-green-500" />
          )}

          {/* [今回追加] サーバー間転送 (ファイル管理統合)。
              ファイル/ディレクトリ双方・単一/複数選択に対応。
              転送先権限はモーダル側 (eligible-servers API) で絞り込まれる。 */}
          <MenuItem icon={ArrowLeftRight} label={t('transfer.menu_label')} onClick={() => handle('transfer')} color="text-indigo-500" />

          <div className="h-px bg-gray-100 dark:bg-dream-border my-1" />
          
          {/* [今回追加] 圧縮 / 解凍は server.file.write 権限保持時のみ表示 */}
          {canWrite && (
            <MenuItem icon={FileArchive} label={t('files.archive')} onClick={() => handle('compress')} />
          )}
          {isArchive && canWrite && (
            <MenuItem icon={FileBox} label={t('files.extract')} onClick={() => handle('extract')} color="text-purple-500" />
          )}
          
          {!item.is_dir && (
            <MenuItem icon={Download} label={t('files.download')} onClick={() => handle('download')} />
          )}
          
          <div className="h-px bg-gray-100 dark:bg-dream-border my-1" />
          {/* [今回追加] 削除は server.file.delete 権限保持時のみ表示 */}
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
