'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Explains what changes when there is no local room for the backup: it is restored straight from its place, or it
 *     cannot be restored until space is freed.
 * JA: ローカルにバックアップを置く空きがない場合の違いを説明する。保存先から直接戻すか、空きを作るまで戻せない。
 */
import { AlertTriangle } from 'lucide-react'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { formatBytes } from '@/lib/utils'
import type { RestorePlan } from '@/types'

interface Props {
  plan: RestorePlan
  keepsCopy: boolean
  canKeepCopy: boolean
  discardCopy: boolean
  onDiscardCopyChange: (discard: boolean) => void
}

export default function RestoreDirectNotice({ plan, keepsCopy, canKeepCopy, discardCopy, onDiscardCopyChange }: Props) {
  const { t } = useI18n()
  const sizes = { needed: formatBytes(plan.needed_bytes), free: formatBytes(plan.free_bytes) }
  const impossible = plan.mode === 'impossible'
  const lines = impossible
    ? [t('backup.restore_impossible_desc', { ...sizes, reason: plan.reason ? t(plan.reason) : '' })]
    : [t('backup.direct_restore_desc', sizes), t('backup.direct_restore_warning'), t(canKeepCopy ? 'backup.direct_restore_safety' : 'backup.direct_restore_safety_impossible')]
  return (
    <section role="status" className="space-y-3 rounded-3xl bg-amber-50 p-4 dark:bg-amber-500/10">
      <h3 className="flex items-center gap-2 text-base font-extrabold text-amber-800 dark:text-amber-200">
        <AlertTriangle size={18} aria-hidden="true" className="shrink-0" /> {t(impossible ? 'backup.restore_impossible_title' : 'backup.direct_restore_title')}
      </h3>
      {lines.map((line) => <p key={line} className="text-sm font-medium text-amber-800 dark:text-amber-200">{line}</p>)}
      {!impossible && keepsCopy && <Switch checked={discardCopy} onChange={onDiscardCopyChange} label={t('backup.direct_restore_discard')} description={t('backup.direct_restore_discard_desc')} />}
    </section>
  )
}
