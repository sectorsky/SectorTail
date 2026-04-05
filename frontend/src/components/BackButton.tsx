'use client'
import Link from 'next/link'
import { ChevronLeft } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  serverId: string
  label?: string
}

export default function BackButton({ serverId, label }: Props) {
  const { t } = useI18n()
  const displayLabel = label ?? t('common.back_to_server')

  return (
    <Link href={`/servers/${serverId}`}>
      <span className={[
        'inline-flex items-center gap-1.5 px-4 py-2 rounded-2xl font-bold text-sm cursor-pointer select-none',
        'bg-white dark:bg-dream-surface border-2 border-pastel-blue/40 dark:border-dream-border',
        'text-gray-600 dark:text-gray-300 shadow-btn',
        'hover:bg-pastel-blue/10 hover:-translate-y-0.5 active:translate-y-0 active:shadow-sm',
        'transition-all duration-150',
        'mb-4 sm:mb-0' // [Fix④] モバイル表示時の下部余白を追加
      ].join(' ')}>
        <ChevronLeft size={15} className="text-blue-400" />
        {displayLabel}
      </span>
    </Link>
  )
}
