'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unified pastel puffy loading spinner component with spinning ring and ping glow.
 * JA: パステルぷっくりデザインに統一された回転リングと背景グローを備えるローディングコンポーネント。
 */

import { motion } from 'framer-motion'
import { useI18n } from '@/contexts/I18nContext'

/**
 * EN: Props for LoadingSpinner component.
 * JA: LoadingSpinner コンポーネントのプロパティ定義。
 */
interface Props {
  /**
   * EN: When true, occupies the full viewport.
   * JA: 画面全体を占有する全画面ローディング表示とするかどうか。
   */
  fullPage?: boolean
  /**
   * EN: When true, hides the text label and displays only the spinner.
   * JA: テキストラベルを非表示にしてスピナーのみ描画するかどうか。
   */
  hideText?: boolean
  /**
   * EN: Optional custom status message overriding default localized text.
   * JA: 既定の翻訳テキストを上書きする任意のカスタムメッセージ。
   */
  message?: string
  /**
   * EN: Container height and padding CSS classes.
   * JA: 高さや余白を制御する任意の CSS クラス。
   */
  className?: string
  /**
   * EN: Spinner size variant: 'sm' (inline/list), 'md' (card), 'lg' (standard/page).
   * JA: スピナーのサイズバリエーション: 'sm' (インライン/リスト用), 'md' (カード内), 'lg' (通常/全画面)。
   */
  size?: 'sm' | 'md' | 'lg'
}

/**
 * EN: Visual spinner element shared between LoadingSpinner and navigation overlays.
 * JA: LoadingSpinner やナビゲーションオーバーレイで共通利用されるスピナー視覚要素。
 */
export function PuffySpinnerVisual({ sizeClass = 'w-14 h-14' }: { sizeClass?: string }) {
  const isSmall = sizeClass.includes('w-4') || sizeClass.includes('w-5') || sizeClass.includes('w-6')
  return (
    <div className={`relative ${sizeClass} flex-shrink-0`}>
      {/*
        EN: Pulsing background glow.
        JA: パルスする背景グロー。
      */}
      <div className="absolute inset-0 rounded-full bg-gradient-to-br from-pastel-blue to-pastel-pink opacity-20 animate-ping" />
      {/*
        EN: Spinning outer ring.
        JA: 回転する外周リング。
      */}
      <div
        className={`absolute rounded-full border-pastel-blue/30 border-t-pastel-pink animate-spin ${
          isSmall ? 'inset-0.5 border-2' : 'inset-1.5 border-4'
        }`}
      />
    </div>
  )
}

/**
 * EN: LoadingSpinner renders a centered loading animation with animated dot indicator.
 * JA: 中央配置のスピナーとアニメーション付きドットインジケーターを描画するローディング表示。
 */
export default function LoadingSpinner({
  fullPage = false,
  hideText = false,
  message,
  className = '',
  size = 'lg',
}: Props) {
  const { t } = useI18n()
  const displayMessage = message ?? t('common.loading')

  const sizeClasses = {
    sm: 'w-5 h-5',
    md: 'w-9 h-9',
    lg: 'w-14 h-14',
  }[size]

  if (size === 'sm') {
    return (
      <div className={`flex items-center gap-2 ${className}`}>
        <PuffySpinnerVisual sizeClass={sizeClasses} />
        {!hideText && (
          <p className="text-xs font-bold text-gray-400 flex items-center whitespace-nowrap">
            <span>{displayMessage}</span>
            <span className="inline-flex ml-0.5 text-pastel-pink font-extrabold" aria-hidden="true">
              <span className="loading-dot loading-dot--1">.</span>
              <span className="loading-dot loading-dot--2">.</span>
              <span className="loading-dot loading-dot--3">.</span>
            </span>
          </p>
        )}
      </div>
    )
  }

  const containerPadding = className || (size === 'md' ? 'py-10' : 'py-20')

  return (
    <div
      role="status"
      aria-live="polite"
      className={`flex flex-col items-center justify-center gap-4 ${containerPadding} ${
        fullPage ? 'min-h-[60vh]' : ''
      }`}
    >
      <PuffySpinnerVisual sizeClass={sizeClasses} />
      {!hideText && (
        <motion.p
          initial={{ opacity: 0, y: 4 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3 }}
          className="text-sm font-bold text-gray-500 dark:text-gray-400 tracking-wide flex items-center"
        >
          <span>{displayMessage}</span>
          <span className="inline-flex ml-0.5 text-pastel-pink font-extrabold text-base" aria-hidden="true">
            <span className="loading-dot loading-dot--1">.</span>
            <span className="loading-dot loading-dot--2">.</span>
            <span className="loading-dot loading-dot--3">.</span>
          </span>
        </motion.p>
      )}
    </div>
  )
}
