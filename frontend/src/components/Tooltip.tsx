/**
 * クロスプラットフォームなツールチップ (portal + 動的配置版)。
 *
 * - PC      : hover / focus で表示
 * - モバイル : タップでトグル表示 (タップ外しで閉じる)
 * - キーボード: Tab フォーカスで開く / Esc で閉じる
 *
 * [今回修正]
 *  ・本体を `document.body` に portal でレンダリングし、祖先の
 *    overflow-hidden / transform / sticky / z-index に干渉されないようにする。
 *  ・トリガーの getBoundingClientRect から動的に位置を計算し、
 *    画面端 (左/右/上/下) で自動的に flip させてはみ出しを防ぐ。
 *  ・改行は whitespace-normal + word-break。元の text に \n が混ざっていても
 *    縦長になりすぎないよう改行を空白に正規化する。
 *  ・最大幅 min(92vw, 320px)。長文でも読める。
 *  ・z-index を 9999 にして常に最前面。
 *
 * 翻訳キー化された文言を直接 `text` prop に渡す想定。空文字 / 空 prop の場合は
 * トリガー自体をレンダリングしない。
 */
'use client'
import { Info } from 'lucide-react'
import {
  ReactNode,
  useCallback,
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
} from 'react'
import { createPortal } from 'react-dom'

interface Props {
  /** 本文。空なら何も描画しない (i アイコンも出さない)。 */
  text?: string
  /** 副題 (例: 入力例 "60" / "30" など) を追加表示する。任意。 */
  example?: string
  /** デフォルトは i アイコン。children を渡すとカスタムトリガーになる。 */
  children?: ReactNode
  /** ARIA 用のトリガーラベル (省略時 "info")。 */
  ariaLabel?: string
  /** 警告色で表示。 */
  variant?: 'default' | 'warning'
  /** 配置位置の希望。実際の表示位置は画面端で自動 flip される。 */
  placement?: 'top' | 'bottom' | 'right' | 'left'
}

interface PositionState {
  top: number
  left: number
  placement: 'top' | 'bottom' | 'right' | 'left'
}

/** 改行 (\n / \r / 連続スペース) を 1 スペースに正規化する。 */
function normalizeText(raw: string): string {
  return raw.replace(/[\r\n]+/g, ' ').replace(/\s{2,}/g, ' ').trim()
}

export default function Tooltip({
  text,
  example,
  children,
  ariaLabel = 'info',
  variant = 'default',
  placement = 'top',
}: Props) {
  const [open, setOpen] = useState(false)
  const [mounted, setMounted] = useState(false)
  const [pos, setPos] = useState<PositionState>({ top: 0, left: 0, placement })
  const triggerRef = useRef<HTMLSpanElement | null>(null)
  const tipRef = useRef<HTMLDivElement | null>(null)
  const tipId = useId()

  useEffect(() => {
    setMounted(true)
  }, [])

  // 外側クリック / Esc で閉じる
  useEffect(() => {
    if (!open) return
    const onDoc = (e: MouseEvent | TouchEvent) => {
      const t = e.target as Node | null
      if (
        triggerRef.current?.contains(t as Node) ||
        tipRef.current?.contains(t as Node)
      ) {
        return
      }
      setOpen(false)
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false)
    }
    const onScroll = () => setOpen(false)
    document.addEventListener('mousedown', onDoc)
    document.addEventListener('touchstart', onDoc)
    document.addEventListener('keydown', onKey)
    window.addEventListener('scroll', onScroll, true)
    window.addEventListener('resize', onScroll)
    return () => {
      document.removeEventListener('mousedown', onDoc)
      document.removeEventListener('touchstart', onDoc)
      document.removeEventListener('keydown', onKey)
      window.removeEventListener('scroll', onScroll, true)
      window.removeEventListener('resize', onScroll)
    }
  }, [open])

  // 表示位置を動的計算 (画面端で flip)
  useLayoutEffect(() => {
    if (!open || !triggerRef.current || !tipRef.current) return
    const trigger = triggerRef.current.getBoundingClientRect()
    const tip = tipRef.current.getBoundingClientRect()
    const margin = 8
    const vw = window.innerWidth
    const vh = window.innerHeight

    let actual: PositionState['placement'] = placement
    // 上下のスペースを判定して flip
    if (placement === 'top' && trigger.top < tip.height + margin) actual = 'bottom'
    if (placement === 'bottom' && trigger.bottom + tip.height + margin > vh) actual = 'top'

    let top = 0
    let left = 0
    if (actual === 'top') {
      top = trigger.top - tip.height - margin
      left = trigger.left + trigger.width / 2 - tip.width / 2
    } else if (actual === 'bottom') {
      top = trigger.bottom + margin
      left = trigger.left + trigger.width / 2 - tip.width / 2
    } else if (actual === 'right') {
      top = trigger.top + trigger.height / 2 - tip.height / 2
      left = trigger.right + margin
    } else {
      top = trigger.top + trigger.height / 2 - tip.height / 2
      left = trigger.left - tip.width - margin
    }

    // 横方向のはみ出し防止
    left = Math.max(margin, Math.min(left, vw - tip.width - margin))
    // 縦方向のはみ出し防止 (左右配置時など)
    top = Math.max(margin, Math.min(top, vh - tip.height - margin))

    setPos({ top, left, placement: actual })
  }, [open, placement, text, example])

  const onTriggerClick = useCallback((e: React.MouseEvent) => {
    e.preventDefault()
    e.stopPropagation()
    setOpen((o) => !o)
  }, [])

  if (!text) return null

  const colorCls =
    variant === 'warning'
      ? 'bg-amber-500 text-white'
      : 'bg-gray-800 text-white dark:bg-gray-700'

  const cleanText = normalizeText(text)
  const cleanExample = example ? normalizeText(example) : ''

  return (
    <>
      <span
        ref={triggerRef}
        className="relative inline-flex items-center"
        onMouseEnter={() => setOpen(true)}
        onMouseLeave={(e) => {
          // tooltip 本体に移ったら閉じない
          const next = e.relatedTarget as Node | null
          if (next && tipRef.current?.contains(next)) return
          setOpen(false)
        }}
        onFocus={() => setOpen(true)}
        onBlur={(e) => {
          const next = e.relatedTarget as Node | null
          if (next && (tipRef.current?.contains(next) || triggerRef.current?.contains(next))) return
          setOpen(false)
        }}
      >
        <button
          type="button"
          aria-label={ariaLabel}
          aria-describedby={open ? tipId : undefined}
          onClick={onTriggerClick}
          className={`inline-flex h-4 w-4 shrink-0 cursor-help items-center justify-center rounded-full text-gray-400 transition hover:text-pastel-blue focus:text-pastel-blue focus:outline-none focus:ring-1 focus:ring-pastel-blue/60 ${
            variant === 'warning' ? 'text-amber-500 hover:text-amber-600' : ''
          }`}
        >
          {children ?? <Info size={12} />}
        </button>
      </span>
      {open && mounted &&
        createPortal(
          <div
            ref={tipRef}
            id={tipId}
            role="tooltip"
            style={{
              position: 'fixed',
              top: pos.top,
              left: pos.left,
              maxWidth: 'min(92vw, 320px)',
              zIndex: 9999,
              pointerEvents: 'none',
            }}
            className={`whitespace-normal break-words rounded-lg px-3 py-2 text-[12px] font-normal leading-relaxed shadow-xl ${colorCls}`}
          >
            <span className="block">{cleanText}</span>
            {cleanExample ? (
              <span className="mt-1 block opacity-80">↳ {cleanExample}</span>
            ) : null}
          </div>,
          document.body,
        )}
    </>
  )
}
