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

// ── スピナー本体（トップレベルで定義して hooks 違反を回避） ────────────
// [i18n] logoAlt: alt のハードコード英語を廃止し、親から t('common.logo_alt') を受け取る
function PuffySpinner({ label, hideText, logoAlt }: { label: string; hideText: boolean; logoAlt: string }) {
  return (
    <div className="flex flex-col items-center gap-3">
      <div className="relative w-14 h-14">
        {/* 背景グロー */}
        <div className="absolute inset-0 rounded-full bg-gradient-to-br from-pastel-blue to-pastel-pink opacity-20 animate-ping" />
        {/* 回転リング */}
        <div className="absolute inset-1.5 rounded-full border-4 border-pastel-blue/30 border-t-pastel-pink animate-spin" />
        {/* 中心アイコン */}
        {/* [改修①] ロゴ背後の円形グラデーション背景 (rounded-full + gradient +
            opacity-60) の表示領域を削除し、icon-pwa.svg をその領域 (inset-3)
            いっぱいに表示する。外側の回転リング / グローはスピナー演出であり
            ロゴ背景ではないため維持する。 */}
        <div className="absolute inset-3 flex items-center justify-center">
          <img src="/images/icon-pwa.svg" alt={logoAlt} className="h-full w-full" />
        </div>
      </div>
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
  // [i18n] ロゴ画像の alt 文言を i18n キーから取得
  const logoAlt = t('common.logo_alt')

  if (fullPage) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50 dark:bg-dream-bg">
        <motion.div
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.2 }}
        >
          <PuffySpinner label={label} hideText={hideText} logoAlt={logoAlt} />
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
        <PuffySpinner label={label} hideText={hideText} logoAlt={logoAlt} />
      </motion.div>
    </div>
  )
}
