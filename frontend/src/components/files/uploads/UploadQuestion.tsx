'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One question about everything at the destination that stands in the way: files of the same name, and files that
 *     cannot be sent there at all.
 * JA: 送り先で支障になるものについて、まとめて 1 回だけ尋ねる。同じ名前のファイルと、そもそも送れないファイルを扱う。
 */
import { useState } from 'react'
import ChoiceCard from '@/components/ui/ChoiceCard'
import { useI18n } from '@/contexts/I18nContext'
import type { ConflictPolicy, UploadReview } from '@/lib/upload/fileUploads'

const POLICIES: ConflictPolicy[] = ['overwrite', 'skip', 'keep_both']
const LIST_CLASS = 'custom-scrollbar max-h-36 space-y-1 overflow-y-auto rounded-2xl border border-line bg-white p-3 text-sm text-gray-700 dark:bg-dream-surface dark:text-gray-200'

interface Props {
  review: UploadReview
  /** EN: Files in this upload. JA: このアップロードのファイル数。 */
  files: number
  busy: boolean
  onDecide: (policy: ConflictPolicy) => void
  onCancel: () => void
}

export default function UploadQuestion({ review, files, busy, onDecide, onCancel }: Props) {
  const { t } = useI18n()
  const [policy, setPolicy] = useState<ConflictPolicy | null>(null)
  const { conflicts, blocked } = review
  const more = (total: number, shown: number) => total > shown && <li className="font-bold">{t('import.unsent_more', { count: (total - shown).toLocaleString() })}</li>
  const nothingToSend = conflicts === 0 && blocked >= files

  return (
    <div className="space-y-4">
      {conflicts > 0 && (
        <div className="space-y-3">
          <p className="text-base font-extrabold text-gray-800 dark:text-white">{t('files.upload_conflict_title', { count: conflicts.toLocaleString() })}</p>
          <ul className={LIST_CLASS}>
            {review.conflict_names.map((name) => <li key={name} className="break-all">{name}</li>)}
            {more(conflicts, review.conflict_names.length)}
          </ul>
          <div role="radiogroup" aria-label={t('files.upload_conflict_title', { count: conflicts.toLocaleString() })} className="grid gap-2.5 lg:grid-cols-3">
            {POLICIES.map((key) => (
              <ChoiceCard key={key} selected={policy === key} onSelect={() => setPolicy(key)} title={t(`files.upload_policy_${key}`)} description={t(`files.upload_policy_${key}_desc`)} />
            ))}
          </div>
        </div>
      )}
      {blocked > 0 && (
        <div className="space-y-3">
          <p className="text-base font-extrabold text-gray-800 dark:text-white">{t('files.upload_blocked_title', { count: blocked.toLocaleString() })}</p>
          <ul className={LIST_CLASS}>
            {review.blocked_names.map(([name, reason]) => (
              <li key={name} className="break-all">{name}<span className="block text-xs text-gray-600 dark:text-gray-300">{t(`files.upload_blocked_${reason}`)}</span></li>
            ))}
            {more(blocked, review.blocked_names.length)}
          </ul>
        </div>
      )}
      <div className="flex flex-wrap gap-3">
        {!nothingToSend && (
          <button type="button" disabled={busy || (conflicts > 0 && !policy)} onClick={() => onDecide(policy ?? 'skip')} className="btn-puffy min-h-11 px-5 text-sm disabled:cursor-not-allowed disabled:opacity-50">
            {t(blocked > 0 ? 'files.upload_go_on_without' : 'files.upload_go_on')}
          </button>
        )}
        <button type="button" disabled={busy} onClick={onCancel} className="btn-plain min-h-11 px-4 text-sm disabled:opacity-50">{t('files.upload_cancel')}</button>
      </div>
    </div>
  )
}
