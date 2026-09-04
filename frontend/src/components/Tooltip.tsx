/**
 * クロスプラットフォームなツールチップ (portal + 動的配置版)。
 *
 * - PC      : hover / focus で表示
 * - モバイル : タップでトグル表示 (タップ外しで閉じる)
 * - キーボード: Tab フォーカスで開く / Esc で閉じる
 *
 * [既存修正の継続]
 *  ・本体を `document.body` に portal でレンダリングし、祖先の
 *    overflow-hidden / transform / sticky / z-index に干渉されないようにする。
 *  ・トリガーの getBoundingClientRect から動的に位置を計算し、
 *    画面端 (左/右/上/下) で自動的に flip させてはみ出しを防ぐ。
 *  ・改行は whitespace-normal + word-break。元の text に \n が混ざっていても
 *    縦長になりすぎないよう改行を空白に正規化する。
 *  ・最大幅 min(92vw, 320px)。長文でも読める。
 *  ・z-index を 9999 にして常に最前面。
 *
 * [位置計算ちらつき対策]
 *  ・初回 open 時、useLayoutEffect が走るまでは pos が {top:0,left:0} の
 *    初期値のままで一瞬画面左上に描画されるのを防ぐため、位置計算が
 *    完了するまで visibility:hidden で隠す `positioned` フラグを使用。
 *  ・上下スペースが両方狭い場合 (狭いビューポート / モバイル) は
 *    placement を bottom にフォールバックする。
 *
 * [今回修正 — nested button hydration error 対応]
 *  ・従来はトリガーとして無条件に `<button type="button">` を描画していたが、
 *    Tooltip を `<button>` の内側に置く呼び出し箇所 (例: TaskDynamicForm の
 *    advanced セクション開閉トリガー) で `<button> cannot be a descendant of
 *    <button>` という validateDOMNesting エラー / hydration error が
 *    発生していた。
 *  ・トリガーを `<span role="button" tabIndex={0}>` ベースに変更し、
 *    キーボード操作 (Enter / Space) と aria 属性は手動で実装することで、
 *    親が button であっても DOM の入れ子問題を発生させずに済むようにした。
 *  ・span をフォーカス可能にすることで、Tab フォーカスでの開閉 / Esc で閉じる /
 *    aria-describedby 連携といったアクセシビリティ要件はそのまま満たす。
 *  ・実 DOM 上 button 要素が無くなるため、submit を巻き込む心配も無くなる
 *    (元々 type="button" だが、外側 button が submit の場合の安全マージン)。
 */
'use client'
import { Info } from 'lucide-react'
import {
  KeyboardEvent as ReactKeyboardEvent,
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
  // 位置計算が完了するまで描画を visibility:hidden で隠すフラグ。
  //   open 切替時には毎回 false に戻し、再計算後に true へ。
  const [positioned, setPositioned] = useState(false)
  // [今回修正] トリガーを span 化したので、ref は HTMLSpanElement のまま。
  //   ただし内側のフォーカス対象 span (role=button) 自体を ref として使う。
  const triggerRef = useRef<HTMLSpanElement | null>(null)
  const tipRef = useRef<HTMLDivElement | null>(null)
  const tipId = useId()

  useEffect(() => {
    setMounted(true)
  }, [])

  // open が変わるたびに、いったん「未配置」状態に戻す。
  useEffect(() => {
    if (!open) setPositioned(false)
  }, [open])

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

    // 上下のスペースを判定して flip
    const spaceAbove = trigger.top
    const spaceBelow = vh - trigger.bottom
    let actual: PositionState['placement'] = placement
    if (placement === 'top') {
      if (spaceAbove < tip.height + margin && spaceBelow > spaceAbove) {
        actual = 'bottom'
      }
    } else if (placement === 'bottom') {
      if (spaceBelow < tip.height + margin && spaceAbove > spaceBelow) {
        actual = 'top'
      }
    }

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
    // 縦方向のはみ出し防止 (左右配置時 / 上下どちらも足りない場合)
    top = Math.max(margin, Math.min(top, vh - tip.height - margin))

    setPos({ top, left, placement: actual })
    setPositioned(true)
  }, [open, placement, text, example])

  // クリック (タップ) でトグル。親 button の submit / onClick を巻き込まない。
  const onTriggerClick = useCallback((e: React.MouseEvent) => {
    e.preventDefault()
    e.stopPropagation()
    setOpen((o) => !o)
  }, [])

  // [今回修正] role="button" + tabIndex=0 では Enter / Space を手動で
  //   ハンドリングする必要がある (ネイティブ button のように自動で
  //   クリックが発火しないため)。a11y 維持に必須。
  const onTriggerKeyDown = useCallback(
    (e: ReactKeyboardEvent<HTMLSpanElement>) => {
      if (e.key === 'Enter' || e.key === ' ' || e.key === 'Spacebar') {
        e.preventDefault()
        e.stopPropagation()
        setOpen((o) => !o)
      } else if (e.key === 'Escape') {
        if (open) {
          e.preventDefault()
          e.stopPropagation()
          setOpen(false)
        }
      }
    },
    [open],
  )

  if (!text) return null

  const colorCls =
    variant === 'warning'
      ? 'bg-amber-500 text-white'
      : 'bg-gray-800 text-white dark:bg-gray-700'

  const cleanText = normalizeText(text)
  const cleanExample = example ? normalizeText(example) : ''

  return (
    <>
      {/*
        [今回修正]
        従来: 外側 <span> + 内側 <button type="button"> の二段構造。
        変更: 外側 <span> を残しつつ、内側のフォーカス可能要素も <span>
              にして role="button" + tabIndex=0 で擬似ボタン化する。
              これにより、Tooltip をどんな button の中に置いても
              「button の子孫に button」が DOM 上発生しなくなる。

        a11y:
        - role="button" によりスクリーンリーダーには「ボタン」として通知される
        - tabIndex=0 で Tab フォーカス可能
        - aria-label / aria-describedby は従来どおり付与
        - onKeyDown で Enter / Space をクリック等価に変換、Esc で閉じる
      */}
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
        <span
          role="button"
          tabIndex={0}
          aria-label={ariaLabel}
          aria-describedby={open ? tipId : undefined}
          aria-expanded={open}
          onClick={onTriggerClick}
          onKeyDown={onTriggerKeyDown}
          className={`inline-flex h-4 w-4 shrink-0 cursor-help select-none items-center justify-center rounded-full text-gray-400 transition hover:text-pastel-blue focus:text-pastel-blue focus:outline-none focus:ring-1 focus:ring-pastel-blue/60 ${
            variant === 'warning' ? 'text-amber-500 hover:text-amber-600' : ''
          }`}
        >
          {children ?? <Info size={12} />}
        </span>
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
              // 位置計算が終わるまでは visibility:hidden で隠す。
              visibility: positioned ? 'visible' : 'hidden',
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
