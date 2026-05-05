/**
 * クロスプラットフォームなツールチップ。
 *
 * - PC: hover / focus で表示
 * - モバイル: タップでトグル表示 (タップ外しで閉じる)
 * - キーボード操作: Tab フォーカスで開く / Esc で閉じる
 *
 * `title` 属性は PC でしか表示されず、モバイルでは事実上表示されないため、
 * 条件タブの全ツールチップは本コンポーネントを使用する。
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
  useRef,
  useState,
} from 'react'

interface Props {
  /** 本文。空なら何も描画しない (i アイコンも出さない)。 */
  text?: string
  /** 副題 (例: 入力例 "60" / "30" など) を追加表示する。任意。 */
  example?: string
  /** デフォルトは i アイコン。children を渡すとカスタムトリガーになる。 */
  children?: ReactNode
  /** ARIA 用のトリガーラベル (省略時 "info")。 */
  ariaLabel?: string
  /** 警告色で表示 (実装困難 / 未実装の説明用)。 */
  variant?: 'default' | 'warning'
  /** 配置位置。デフォルトは "top"。 */
  placement?: 'top' | 'bottom' | 'right' | 'left'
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
  const wrapRef = useRef<HTMLSpanElement | null>(null)
  const tipId = useId()

  // 外側クリック / Esc で閉じる
  useEffect(() => {
    if (!open) return
    const onDoc = (e: MouseEvent | TouchEvent) => {
      if (!wrapRef.current) return
      const target = e.target as Node | null
      if (target && !wrapRef.current.contains(target)) setOpen(false)
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false)
    }
    document.addEventListener('mousedown', onDoc)
    document.addEventListener('touchstart', onDoc)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDoc)
      document.removeEventListener('touchstart', onDoc)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  const onTriggerClick = useCallback((e: React.MouseEvent) => {
    // モバイル / タップ用: クリックでトグル
    e.preventDefault()
    e.stopPropagation()
    setOpen((o) => !o)
  }, [])

  if (!text) return null

  const placementCls = (() => {
    switch (placement) {
      case 'bottom':
        return 'top-full left-1/2 -translate-x-1/2 mt-1'
      case 'right':
        return 'left-full top-1/2 -translate-y-1/2 ml-1'
      case 'left':
        return 'right-full top-1/2 -translate-y-1/2 mr-1'
      default:
        return 'bottom-full left-1/2 -translate-x-1/2 mb-1'
    }
  })()

  const colorCls =
    variant === 'warning'
      ? 'bg-amber-500 text-white'
      : 'bg-gray-800 text-white dark:bg-gray-700'

  return (
    <span
      ref={wrapRef}
      className="relative inline-flex items-center"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onFocus={() => setOpen(true)}
      onBlur={(e) => {
        // フォーカス子に移ったら閉じない
        if (
          !wrapRef.current ||
          !wrapRef.current.contains(e.relatedTarget as Node | null)
        ) {
          setOpen(false)
        }
      }}
    >
      <button
        type="button"
        aria-label={ariaLabel}
        aria-describedby={open ? tipId : undefined}
        onClick={onTriggerClick}
        className={`inline-flex h-4 w-4 cursor-help items-center justify-center rounded-full text-gray-400 transition hover:text-pastel-blue focus:text-pastel-blue focus:outline-none focus:ring-1 focus:ring-pastel-blue/60 ${
          variant === 'warning' ? 'text-amber-500 hover:text-amber-600' : ''
        }`}
      >
        {children ?? <Info size={12} />}
      </button>
      {open && (
        <span
          id={tipId}
          role="tooltip"
          className={`pointer-events-none absolute z-50 max-w-[min(85vw,260px)] whitespace-pre-line break-words rounded-lg px-2 py-1.5 text-[11px] font-normal leading-snug shadow-lg ${colorCls} ${placementCls}`}
        >
          {text}
          {example ? (
            <>
              <br />
              <span className="opacity-80">↳ {example}</span>
            </>
          ) : null}
        </span>
      )}
    </span>
  )
}
