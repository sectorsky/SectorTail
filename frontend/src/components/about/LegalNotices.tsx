'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Disclaimer, trademark, and artwork notices in the display language.
 * JA: 免責事項・商標・画像の利用条件を、表示言語に合わせて表示する。
 */
import { useI18n } from '@/contexts/I18nContext'
import { resolveLocalizedText, type LegalInfo } from '@/lib/appInfo'

const HEADING = 'text-base font-extrabold text-gray-800 dark:text-white'
const BODY = 'whitespace-pre-line text-sm leading-relaxed text-gray-700 dark:text-gray-200'

export default function LegalNotices({ legal, lang }: { legal: LegalInfo | undefined; lang: string }) {
  const { t } = useI18n()
  const artwork = resolveLocalizedText(legal?.artwork, lang)
  return (
    <>
      <section className="space-y-1.5">
        <h3 className={HEADING}>{t('about.disclaimer_heading')}</h3>
        <p className={BODY}>{resolveLocalizedText(legal?.disclaimer, lang, t('about.mojang_disclaimer'))}</p>
        <p className={BODY}>{resolveLocalizedText(legal?.trademarks, lang, t('about.trademark_notice'))}</p>
      </section>
      {artwork && (
        <section className="space-y-1.5">
          <h3 className={HEADING}>{t('about.artwork_heading')}</h3>
          <p className={BODY}>{artwork}</p>
        </section>
      )}
    </>
  )
}
