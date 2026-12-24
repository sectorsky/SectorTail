'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shown while the page content is loading, or when it could not be loaded.
 * JA: ページの内容を読み込んでいる間と、読み込めなかったときの表示。
 */
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'

export default function CommunityStatus({ error, onRetry }: { error: string | null; onRetry: () => void }) {
  const { t } = useI18n()
  if (!error) return <LoadingSpinner className="py-24" />
  return (
    <div className="card-puffy space-y-4 px-6 py-12 text-center">
      <p role="alert" className="text-sm font-bold text-red-700 dark:text-red-300">{error}</p>
      <button type="button" onClick={onRetry} className="btn-plain min-h-11 px-5 text-sm">{t('common.retry')}</button>
    </div>
  )
}
