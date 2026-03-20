'use client'
/**
 * LoadingSpinner.tsx
 *
 * ぷっくりパステルデザインに統一されたローディングコンポーネント。
 * 全ページで「読み込み中…」テキストの代わりに使用する。
 *
 * 使い方:
 *   import LoadingSpinner from '@/components/LoadingSpinner'
 *
 *   // インラインローディング（ページ内の一部エリア）
 *   {loading && <LoadingSpinner />}
 *
 *   // ページ全体ローディング（コンテンツ置換）
 *   if (loading) return <LoadingSpinner fullPage />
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

export default function LoadingSpinner({
  fullPage = false,
  hideText = false,
  message,
  className = 'py-20',
}: Props) {
  const { t } = useI18n()
  const label = message ?? t('common.loading')

  const Spinner = () => (
    <div className="flex flex-col items-center gap-3">
      {/* ぷっくりスピナー */}
      <div className="relative w-14 h-14">
        {/* 背景グロー */}
        <div className="absolute inset-0 rounded-full bg-gradient-to-br from-pastel-blue to-pastel-pink opacity-20 animate-ping" />
        {/* 回転リング */}
        <div className="absolute inset-1.5 rounded-full border-4 border-pastel-blue/30 border-t-pastel-pink animate-spin" />
        {/* 中心アイコン */}
        <div className="absolute inset-3 rounded-full bg-gradient-to-br from-pastel-blue to-pastel-pink opacity-60 flex items-center justify-center">
          <span className="text-sm">🌿</span>
        </div>
      </div>
      {!hideText && (
        <p className="text-sm font-bold text-gray-500 dark:text-gray-400">{label}</p>
      )}
    </div>
  )

  if (fullPage) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50 dark:bg-dream-bg">
        <motion.div
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.2 }}
        >
          <Spinner />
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
        <Spinner />
      </motion.div>
    </div>
  )
}
