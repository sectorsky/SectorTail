'use client'
/**
 * LoadingSpinner.tsx
 *
 * ぷっくりパステルデザインに統一されたローディングコンポーネント。
 *
 * [クラッシュ修正]
 *   旧実装では LoadingSpinner の render 関数内に
 *   `const Spinner = () => (...)` というインライン関数コンポーネントを
 *   定義していた。React はこれを「render のたびに生成される新しいコンポーネント」
 *   として扱い、マウント/アンマウントを繰り返す。
 *   さらに Spinner が useI18n() を呼ぶ LoadingSpinner のスコープ変数を
 *   参照するため、React の Rules of Hooks 違反として検出され
 *   "LoadingSpinner is not defined" エラーが発生していた。
 *   → Spinner を LoadingSpinner の外側のトップレベルコンポーネントとして分離。
 *
 * [TSK-01 ローリングアニメーション統一]
 *   PuffySpinner 中央に表示していたロゴ画像 (icon-pwa.svg) を廃止し、
 *   「背景グロー (animate-ping) + 回転リング (animate-spin)」のみの
 *   ロゴなしデザインに統一した。
 *   ロゴなしスピナーの視覚要素は PuffySpinnerVisual として切り出し、
 *   Sidebar.tsx の NavigationOverlay (ページ遷移時ローリング) からも
 *   再利用することで、両者のデザイン言語を完全一致させている。
 *   なお初回読み込み系のバウンスロゴスプラッシュ (I18nLoadingSplash /
 *   layout.tsx PageSkeleton / ログイン画面) は本改修の対象外であり維持。
 *
 * [サイズバリエーション対応]
 *   `size?: 'sm' | 'md' | 'lg'` を追加。デフォルトは 'lg'（従来の py-20 + w-14 h-14）。
 *   'sm' ではリストフッターやインライン用の横並びコンパクト表示（w-5 h-5 + whitespace-nowrap）に対応。
 */
import { motion } from 'framer-motion'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  /** true にすると画面全体を占有するローディング表示 */
  fullPage?: boolean
  /** テキストを非表示にしてスピナーのみ表示 */
  hideText?: boolean
  /** カスタムメッセージ（未指定時は t('common.loading')） */
  message?: string
  /** 高さ・余白クラス (未指定時は size に応じたデフォルト値) */
  className?: string
  /** サイズバリエーション: 'sm' (インライン/リスト用), 'md' (カード内用), 'lg' (通常/全画面用) */
  size?: 'sm' | 'md' | 'lg'
}

// ── ロゴなしスピナー視覚要素（共通サブコンポーネント） ────────────────
export function PuffySpinnerVisual({ sizeClass = 'w-14 h-14' }: { sizeClass?: string }) {
  const isSmall = sizeClass.includes('w-4') || sizeClass.includes('w-5') || sizeClass.includes('w-6')
  return (
    <div className={`relative ${sizeClass} flex-shrink-0`}>
      {/* 背景グロー */}
      <div className="absolute inset-0 rounded-full bg-gradient-to-br from-pastel-blue to-pastel-pink opacity-20 animate-ping" />
      {/* 回転リング */}
      <div
        className={`absolute rounded-full border-pastel-blue/30 border-t-pastel-pink animate-spin ${
          isSmall ? 'inset-0.5 border-2' : 'inset-1.5 border-4'
        }`}
      />
    </div>
  )
}

// ── スピナー本体（トップレベルで定義して hooks 違反を回避） ────────────
function PuffySpinner({
  label,
  hideText,
  size = 'lg',
}: {
  label: string
  hideText: boolean
  size?: 'sm' | 'md' | 'lg'
}) {
  const isSm = size === 'sm'
  const isMd = size === 'md'
  const sizeClass = isSm ? 'w-5 h-5' : isMd ? 'w-8 h-8' : 'w-14 h-14'

  return (
    <div
      className={`flex ${
        isSm ? 'flex-row items-center justify-center gap-2' : 'flex-col items-center gap-3'
      }`}
    >
      <PuffySpinnerVisual sizeClass={sizeClass} />
      {!hideText && (
        <p
          className={`${
            isSm ? 'text-xs' : 'text-sm'
          } font-bold text-gray-500 dark:text-gray-400 whitespace-nowrap select-none`}
        >
          {label}
        </p>
      )}
    </div>
  )
}

export default function LoadingSpinner({
  fullPage = false,
  hideText = false,
  message,
  className,
  size = 'lg',
}: Props) {
  const { t } = useI18n()
  const label = message ?? t('common.loading')

  const defaultClass = size === 'sm' ? 'py-1' : size === 'md' ? 'py-8' : 'py-20'
  const containerClass = className ?? defaultClass

  if (fullPage) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50 dark:bg-dream-bg">
        <motion.div
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.2 }}
        >
          <PuffySpinner label={label} hideText={hideText} size={size} />
        </motion.div>
      </div>
    )
  }

  return (
    <div className={`flex items-center justify-center ${containerClass}`}>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.2 }}
      >
        <PuffySpinner label={label} hideText={hideText} size={size} />
      </motion.div>
    </div>
  )
}
