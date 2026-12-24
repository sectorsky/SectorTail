'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Disclaimer, trademark, and artwork notices in the display language.
 * JA: 免責事項・商標・画像の利用条件を、表示言語に合わせて表示する。
 */
import { useI18n } from '@/contexts/I18nContext'
import { resolveLocalizedText, type LegalInfo } from '@/lib/appInfo'

const CARD = 'rounded-2xl border border-pastel-blue/20 bg-white/60 p-4 shadow-sm dark:border-dream-border dark:bg-dream-surface/60'
const HEADING = 'mb-1.5 text-xs font-black text-gray-700 dark:text-gray-200'
const BODY = 'whitespace-pre-line text-xs leading-relaxed text-gray-600 dark:text-gray-300'

export default function LegalNotices({ legal, lang }: { legal: LegalInfo | undefined; lang: string }) {
  const { t } = useI18n()
  const artwork = resolveLocalizedText(legal?.artwork, lang)
  return (
    <>
      <div className={CARD}>
        <h4 className={HEADING}>{t('about.disclaimer_heading')}</h4>
        <p className={BODY}>{resolveLocalizedText(legal?.disclaimer, lang, t('about.mojang_disclaimer'))}</p>
        <p className={`mt-1.5 ${BODY}`}>{resolveLocalizedText(legal?.trademarks, lang, t('about.trademark_notice'))}</p>
      </div>
      {artwork && (
        <div className={CARD}>
          <h4 className={HEADING}>{t('about.artwork_heading')}</h4>
          <p className={BODY}>{artwork}</p>
        </div>
      )}
    </>
  )
}
