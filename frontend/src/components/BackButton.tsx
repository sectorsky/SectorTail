'use client'
import Link from 'next/link'
import { ChevronLeft } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  serverId: string
  label?: string
}

/**
 * サーバー詳細に戻る共通ボタン。
 * Shared "Back to Server Detail" button.
 *
 * [今回改修 ①] 戻るボタンと直下の表示領域の余白の確保
 *   Ensure consistent spacing between the back button and the content below.
 *
 *   背景 / Background:
 *     - 旧実装の `mb-4 sm:mb-0` は「sm 以上で余白が 0」になる仕様だったため、
 *       デスクトップ表示でボタンと直下の表示領域が密着・一部重なって
 *       見えるケースがあった。
 *       The old `mb-4 sm:mb-0` removed the bottom margin on >=sm viewports,
 *       so on desktop the button could sit directly against (or visually
 *       overlap) the content area below it.
 *     - その後、ボタン側の mb-* は一度撤去され「親の space-y-* に委ねる」
 *       構成になったが、呼び出しページによって space-y-4 / space-y-6 の
 *       指定値が異なり、余白の最小値が保証されない状態だった。
 *       After that, the button-side margin was dropped in favor of the
 *       parents' `space-y-*`, but each page uses different values
 *       (space-y-4 / space-y-6), so no minimum gap was guaranteed.
 *
 *   対応 / Fix:
 *     - ボタンのラッパー <div> に `pb-2` (= 8px) を付与する。
 *       親側の space-y-4/6 (16〜24px) と加算され、全画面で
 *       24〜32px の「重ならず、密着しすぎない」余白が常に確保される。
 *       Add `pb-2` (8px) to the wrapper <div>. Combined with the parents'
 *       space-y-4/6 (16-24px), every screen now keeps a consistent
 *       24-32px gap — never overlapping, never cramped.
 *     - 余白はレイアウト (Tailwind CSS) のみで実現しており、
 *       Windows / Ubuntu / Termux (Chromium 系・Firefox 系ブラウザ) の
 *       すべてで同一の表示になる。
 *       The spacing is pure layout CSS, so it renders identically on
 *       Windows / Ubuntu / Termux (Chromium- and Firefox-based browsers).
 *
 *   i18n:
 *     - ボタンラベルは i18n キー `common.back_to_server` (ja/en) を使用。
 *       The label uses the i18n key `common.back_to_server` (ja/en).
 *     - アクセシビリティ用の `aria-label` / `title` には新規キー
 *       `common.back_to_server_hint` (ja/en 両言語に追加済み) を使用する。
 *       `aria-label` / `title` use the new key `common.back_to_server_hint`,
 *       added to both the ja and en dictionaries.
 */
export default function BackButton({ serverId, label }: Props) {
  const { t } = useI18n()
  const displayLabel = label ?? t('common.back_to_server')
  // [i18n] スクリーンリーダー / ツールチップ用の補助説明文 (ja/en 対応)
  // [i18n] Accessible hint for screen readers / tooltip (ja/en dictionaries)
  const hintLabel = t('common.back_to_server_hint')

  return (
    <Link href={`/servers/${serverId}`} aria-label={hintLabel} title={hintLabel}>
      {/*
        [今回改修 ①] pb-2 (8px) を追加。
          親の space-y-4/6 (16〜24px) と合わせて 24〜32px の余白を全画面で統一確保し、
          直下の表示領域との重なり・密着を解消する。
        [Change ①] Added pb-2 (8px).
          Together with the parents' space-y-4/6 (16-24px), a 24-32px gap is
          guaranteed on every screen, removing any overlap/cramping with the
          content area directly below.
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
