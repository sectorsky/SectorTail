'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One role, group, or delegation in a list: its name, a few facts, and the actions the reader may take.
 * JA: ロール・グループ・委任の一覧の 1 件。名前、いくつかの情報、閲覧者に許された操作を並べる。
 */
import type { ReactNode } from 'react'
import { Pencil } from 'lucide-react'
import ActionMenu, { type ActionMenuItem } from '@/components/ui/ActionMenu'
import { useI18n } from '@/contexts/I18nContext'
import { cn } from '@/lib/utils'

interface AccessCardProps {
  name: string
  badge?: ReactNode
  description?: string
  facts: { label: string; value: ReactNode }[]
  muted?: boolean
  onEdit?: () => void
  menu: ActionMenuItem[]
}

export default function AccessCard({ name, badge, description, facts, muted = false, onEdit, menu }: AccessCardProps) {
  const { t } = useI18n()
  return (
    <li className="card-puffy space-y-3 p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className={cn('min-w-0 flex-1 basis-52', muted && 'opacity-60')}>
          <h2 className="flex flex-wrap items-center gap-2 text-lg font-extrabold text-gray-800 dark:text-white"><span className="break-words">{name}</span>{badge}</h2>
          {description && <p className="mt-0.5 break-words text-sm text-gray-600 dark:text-gray-300">{description}</p>}
        </div>
        <div className="flex items-center gap-2">
          {onEdit && (
            <button type="button" onClick={onEdit} aria-label={t('rbac.edit_name', { name })} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
              <Pencil size={16} aria-hidden="true" /> {t('common.edit')}
            </button>
          )}
          {menu.some((item) => !item.hidden) && <ActionMenu label={t('users.more_actions', { name })} items={menu} />}
        </div>
      </div>
      <dl className={cn('grid gap-x-6 gap-y-1.5 text-sm sm:grid-cols-2', muted && 'opacity-60')}>
        {facts.map(({ label, value }) => (
          <div key={label} className="flex gap-2">
            <dt className="shrink-0 text-gray-600 dark:text-gray-300">{label}</dt>
            <dd className="min-w-0 break-words font-bold text-gray-800 dark:text-gray-100">{value}</dd>
          </div>
        ))}
      </dl>
    </li>
  )
}
