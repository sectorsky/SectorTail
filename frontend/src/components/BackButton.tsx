'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shared "Back to Server Detail" navigation button with consistent spacing.
 * JA: サーバー詳細画面へ戻る一貫した余白付きの共通ナビゲーションボタン。
 */

import Link from 'next/link'
import { ChevronLeft } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

/**
 * EN: Props for the BackButton component.
 * JA: BackButton コンポーネントのプロパティ定義。
 */
interface Props {
  /**
   * EN: Target server ID to navigate back to.
   * JA: 戻り先となる対象サーバーの ID。
   */
  serverId: string
  /**
   * EN: Optional custom label overriding the default back text.
   * JA: 既定の戻る文言を上書きする任意のカスタムラベル。
   */
  label?: string
}

/**
 * EN: Renders a styled button linking back to the server details page.
 * JA: サーバー詳細ページへ戻るリンクを提供するスタイル付きボタンを描画します。
 */
export default function BackButton({ serverId, label }: Props) {
  const { t } = useI18n()
  const displayLabel = label ?? t('common.back_to_server')
  // EN: Accessible hint for screen readers and tooltips.
  // JA: スクリーンリーダーおよびツールチップ用の補助アクセシビリティ文言。
  const hintLabel = t('common.back_to_server_hint')

  return (
    <Link href={`/servers/${serverId}`} aria-label={hintLabel} title={hintLabel}>
      {/*
        EN: Wrapper div with pb-2 (8px) ensures consistent spacing combined with parent space-y rules.
        JA: ラッパー div の pb-2 (8px) により親要素の space-y 指定と合わせて一貫した余白を確保します。
      */}
      <div className="pb-2">
        <span className={[
          'inline-flex items-center gap-1.5 px-4 py-2 rounded-2xl font-bold text-sm cursor-pointer select-none',
          'bg-white dark:bg-dream-surface border-2 border-pastel-blue/40 dark:border-dream-border',
          'text-gray-600 dark:text-gray-300 shadow-btn',
          'hover:bg-pastel-blue/10 hover:-translate-y-0.5 active:translate-y-0 active:shadow-sm',
          'transition-all duration-150',
        ].join(' ')}>
          <ChevronLeft size={15} className="text-blue-400" aria-hidden="true" />
          {displayLabel}
        </span>
      </div>
    </Link>
  )
}
