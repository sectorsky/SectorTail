'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Compact right-aligned floating action bar for tab saving, dirty badge, discard control, and permission hint.
 * JA: 余白カードを廃した、保存・未保存バッジ・破棄ボタン・権限案内のコンパクト右寄せアクションバー。
 */

import { Lock, RotateCcw, Save } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { cn } from '@/lib/utils'

interface Props {
  isDirty: boolean
  saving: boolean
  canSave: boolean
  /** EN: A field holds a value that cannot be saved. JA: 保存できない値が入っている欄がある。 */
  invalid?: boolean
  saveLabel: string
  permissionMessageKey?: string
  onSave: () => void
  onDiscard: () => void
}

export default function ServerSettingsTabFooter({
  isDirty,
  saving,
  canSave,
  invalid = false,
  saveLabel,
  permissionMessageKey = 'server_settings.permission_update_required',
  onSave,
  onDiscard,
}: Props) {
  const { t } = useI18n()

  if (!canSave) {
    return (
      <p className="flex items-center gap-2 text-sm font-semibold text-gray-600 dark:text-gray-300">
        <Lock size={17} aria-hidden="true" className="shrink-0" /> {t(permissionMessageKey)}
      </p>
    )
  }

  return (
    // EN: Follows the scroll only while there is something to save, so it does not cover the fields otherwise.
    // JA: 保存するものがあるときだけ画面に追従させる。それ以外で入力欄に重ならないようにするため。
    <div className={cn('pointer-events-none flex justify-end', isDirty && 'bottom-tabbar sticky z-20 lg:bottom-4')}>
      <div className={cn('pointer-events-auto flex max-w-full flex-wrap items-center justify-end gap-2.5', isDirty && 'card-puffy rounded-3xl p-2.5')}>
        {isDirty && (
          <>
            <span role="status" className="flex items-center gap-2 px-2 text-sm font-bold text-gray-700 dark:text-gray-100">
              <span aria-hidden="true" className="h-2.5 w-2.5 rounded-full bg-rose-500 dark:bg-dream-neon-pink" /> {t('server_settings.tab_unsaved_badge')}
            </span>
            <button type="button" onClick={onDiscard} disabled={saving} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
              <RotateCcw size={17} aria-hidden="true" /> {t('server_settings.discard_changes')}
            </button>
          </>
        )}
        <button type="button" onClick={onSave} disabled={saving || !isDirty || invalid} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-5 text-sm disabled:opacity-50">
          <Save size={17} aria-hidden="true" /> {saving ? t('server_settings.saving') : saveLabel}
        </button>
      </div>
    </div>
  )
}
