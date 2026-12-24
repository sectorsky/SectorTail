'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: What is shown while a page is being arranged: a panel with ready-made layouts at the top, and the buttons to save
 *     or cancel. Shared by the home screen and the server overview.
 * JA: 画面の配置を変えている間に表示する部品。先頭には用意された配置を並べたパネルを、下には保存とキャンセルの
 *     ボタンを置く。ホームとサーバーの「概要」で共用する。
 */
import { useEffect, useRef, type ReactNode } from 'react'
import { Check, X } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

export const ARRANGE_BUTTON = 'inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50'

interface ArrangeBarProps {
  label: string
  hint: string
  disabled?: boolean
  presets: { key: string; label: string; onSelect: () => void }[]
  children?: ReactNode
}

export default function ArrangeBar({ label, hint, disabled = false, presets, children }: ArrangeBarProps) {
  const { t } = useI18n()
  const ref = useRef<HTMLElement>(null)
  // EN: The button that opens this may be far down the page. JA: 編集を始めるボタンは、画面のずっと下にある場合がある。
  useEffect(() => { ref.current?.scrollIntoView?.({ block: 'nearest' }) }, [])

  return (
    <section ref={ref} aria-label={label} className="card-puffy scroll-mt-36 space-y-4 p-5">
      <p className="text-sm font-medium text-gray-700 dark:text-gray-200">{hint}</p>
      <div role="group" aria-label={t('arrange.presets')} className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-bold text-gray-600 dark:text-gray-300">{t('arrange.presets')}</span>
        {presets.map((preset) => (
          <button key={preset.key} type="button" onClick={preset.onSelect} disabled={disabled} className={`btn-plain ${ARRANGE_BUTTON}`}>{preset.label}</button>
        ))}
      </div>
      {children}
    </section>
  )
}

interface ArrangeActionsProps {
  saving?: boolean
  onCancel: () => void
  onSave: () => void
}

/**
 * EN: Saves or cancels the arrangement. Put it last on the page: it stays in view while the cards scroll by.
 * JA: 配置を保存、または取り消す。画面の最後に置くと、カードをスクロールしている間も表示し続ける。
 */
export function ArrangeActions({ saving = false, onCancel, onSave }: ArrangeActionsProps) {
  const { t } = useI18n()
  return (
    <div className="bottom-tabbar pointer-events-none sticky z-20 flex justify-end lg:bottom-4">
      <div className="card-puffy pointer-events-auto flex items-center gap-2.5 rounded-3xl p-2.5">
        <button type="button" onClick={onCancel} disabled={saving} className={`btn-plain ${ARRANGE_BUTTON}`}>
          <X size={16} aria-hidden="true" /> {t('common.cancel')}
        </button>
        <button type="button" onClick={onSave} disabled={saving} className={`btn-puffy ${ARRANGE_BUTTON}`}>
          <Check size={16} aria-hidden="true" /> {t(saving ? 'arrange.saving' : 'common.save')}
        </button>
      </div>
    </div>
  )
}
