'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Compact quick-reference card mapping Minecraft versions and proxies to recommended Java LTS releases.
 * JA: Minecraft バージョン・プロキシ種別と推奨 Java LTS の早見表カードコンポーネント。
 */

import { Coffee } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'

const JAVA_REF_ROWS: readonly { major: number; labelKey: string }[] = [
  { major: 25, labelKey: 'java.quick_ref.row_25' },
  { major: 21, labelKey: 'java.quick_ref.row_21' },
  { major: 17, labelKey: 'java.quick_ref.row_17' },
  { major: 8, labelKey: 'java.quick_ref.row_8' },
] as const

export default function JavaVersionQuickRefCard({
  onSelectMajor,
}: {
  onSelectMajor: (major: number) => void
}) {
  const { t } = useI18n()

  return (
    <section className="card-puffy space-y-3 p-5">
      <div className="flex items-center gap-2">
        <Coffee size={18} className="text-pastel-pink dark:text-dream-neon-pink" />
        <div>
          <h2 className="text-sm font-black text-gray-800 dark:text-white">{t('java.quick_ref.title')}</h2>
          <p className="text-xs text-gray-500 dark:text-gray-400">{t('java.quick_ref.subtitle')}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
        {JAVA_REF_ROWS.map((row) => (
          <div
            key={row.major}
            className="flex flex-col justify-between gap-2 rounded-2xl border border-pastel-blue/30 bg-pastel-blue/5 p-3 dark:border-dream-border dark:bg-dream-bg/50"
          >
            <div>
              <p className="text-sm font-black text-gray-800 dark:text-white">Java {row.major}</p>
              <p className="mt-0.5 text-[11px] leading-snug text-gray-600 dark:text-gray-300">
                {t(row.labelKey)}
              </p>
            </div>
            <button
              type="button"
              onClick={() => onSelectMajor(row.major)}
              className="rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 text-[11px] font-bold text-gray-700 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
            >
              {t('java.quick_ref.select_btn', { major: row.major })}
            </button>
          </div>
        ))}
      </div>
    </section>
  )
}
