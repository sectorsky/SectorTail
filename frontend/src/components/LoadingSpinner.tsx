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
  /** 高さクラス (inline モード時) デフォルト: "py-20" */
  className?: string
}

// ── ロゴなしスピナー視覚要素（共通サブコンポーネント） ────────────────
// [TSK-01] ページ遷移時 (NavigationOverlay) とページロード時 (PuffySpinner) で
// 同一デザイン言語とするため、グロー + 回転リングの視覚要素のみを切り出した。
// sizeClass のみ外側から受け取り、グロー / リングのクラス指定は完全に固定する。
export function PuffySpinnerVisual({ sizeClass = 'w-14 h-14' }: { sizeClass?: string }) {
  return (
    <div className={`relative ${sizeClass}`}>
      {/* 背景グロー */}
      <div className="absolute inset-0 rounded-full bg-gradient-to-br from-pastel-blue to-pastel-pink opacity-20 animate-ping" />
      {/* 回転リング */}
      <div className="absolute inset-1.5 rounded-full border-4 border-pastel-blue/30 border-t-pastel-pink animate-spin" />
    </div>
  )
}

// ── スピナー本体（トップレベルで定義して hooks 違反を回避） ────────────
// [TSK-01] 中央ロゴ (icon-pwa.svg) の描画ブロックと logoAlt prop を廃止。
// ロゴなしの PuffySpinnerVisual を共通利用する。
function PuffySpinner({ label, hideText }: { label: string; hideText: boolean }) {
  return (
    <div className="flex flex-col items-center gap-3">
      <PuffySpinnerVisual sizeClass="w-14 h-14" />
      {!hideText && (
        <p className="text-sm font-bold text-gray-500 dark:text-gray-400">{label}</p>
      )}
    </div>
  )
}

export default function LoadingSpinner({
  fullPage = false,
  hideText = false,
  message,
  className = 'py-20',
}: Props) {
  const { t } = useI18n()
  const label = message ?? t('common.loading')

  if (fullPage) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50 dark:bg-dream-bg">
        <motion.div
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.2 }}
        >
          <PuffySpinner label={label} hideText={hideText} />
        </motion.div>
      </div>
    )
  }

  return (
    <div className={`flex items-center justify-center ${className}`}>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.2 }}
      >
        <PuffySpinner label={label} hideText={hideText} />
      </motion.div>
    </div>
  )
}
