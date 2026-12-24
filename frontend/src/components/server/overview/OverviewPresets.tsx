'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Layouts of the server overview that the user has named. Unlike the layout being arranged, they are saved at once.
 * JA: 利用者が名前を付けた「概要」の配置。編集中の配置とは違い、操作した時点で保存する。
 */
import { useMemo, useState, type FormEvent } from 'react'
import { Plus, Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import { ARRANGE_BUTTON } from '@/components/ui/ArrangeBar'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import { useUiPreferences } from '@/hooks/useUiPreferences'
import { MAX_OWN_PRESETS, MAX_PRESET_NAME, normalizeOwnPresets, type OverviewLayout, type OwnOverviewPreset } from '@/lib/overviewLayout'

interface OverviewPresetsProps {
  draft: OverviewLayout
  onApply: (layout: OverviewLayout) => void
}

export default function OverviewPresets({ draft, onApply }: OverviewPresetsProps) {
  const { t } = useI18n()
  const { preferences, update } = useUiPreferences()
  const own = useMemo(() => normalizeOwnPresets(preferences.overview_presets), [preferences.overview_presets])
  const [name, setName] = useState<string | null>(null)
  const [removing, setRemoving] = useState<OwnOverviewPreset | null>(null)

  const wanted = (name ?? '').trim()
  const replaces = own.some((item) => item.name === wanted)
  const full = !replaces && own.length >= MAX_OWN_PRESETS

  const store = async (presets: OwnOverviewPreset[], message: string) => {
    if (await update({ overview_presets: presets })) toast.success(message)
    else toast.error(t('common.error'))
  }
  const save = (event: FormEvent) => {
    event.preventDefault()
    // EN: The dialog sits inside the page, so its submit must not reach any form around it.
    // JA: ダイアログは画面の中にあるため、送信が外側のフォームへ伝わらないようにする。
    event.stopPropagation()
    if (!wanted || full) return
    const entry = { name: wanted, layout: draft }
    void store(replaces ? own.map((item) => (item.name === wanted ? entry : item)) : [...own, entry], t('overview.own_saved', { name: wanted }))
    setName(null)
  }

  return (
    <div role="group" aria-label={t('overview.own')} className="flex flex-wrap items-center gap-2">
      <span className="text-sm font-bold text-gray-600 dark:text-gray-300">{t('overview.own')}</span>
      {own.map((item) => (
        <span key={item.name} className="inline-flex max-w-full items-center rounded-2xl border border-line bg-white dark:bg-dream-surface">
          <button type="button" onClick={() => onApply(item.layout)} className="min-h-11 min-w-0 truncate rounded-l-2xl pl-4 pr-2 text-sm font-bold text-gray-800 hover:bg-pastel-blue/30 dark:text-white dark:hover:bg-dream-border/50">{item.name}</button>
          <button type="button" onClick={() => setRemoving(item)} aria-label={t('overview.own_delete_name', { name: item.name })} className="inline-flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-r-2xl text-gray-600 hover:bg-red-50 hover:text-red-700 dark:text-gray-300 dark:hover:bg-red-900/30 dark:hover:text-red-300">
            <Trash2 size={16} aria-hidden="true" />
          </button>
        </span>
      ))}
      <button type="button" onClick={() => setName('')} className={`btn-plain ${ARRANGE_BUTTON}`}>
        <Plus size={16} aria-hidden="true" /> {t('overview.own_add')}
      </button>

      {name !== null && (
        <Dialog
          open
          onClose={() => setName(null)}
          title={t('overview.own_add')}
          description={t('overview.own_hint', { max: MAX_OWN_PRESETS })}
          footer={(
            <>
              <button type="button" onClick={() => setName(null)} className="btn-plain ml-auto min-h-11 px-4 text-sm">{t('common.cancel')}</button>
              <button type="submit" form="overview-preset-form" disabled={!wanted || full} className="btn-puffy min-h-11 px-6 text-sm">{t(replaces ? 'overview.own_replace' : 'common.save')}</button>
            </>
          )}
        >
          <form id="overview-preset-form" onSubmit={save} className="space-y-3">
            <Field label={t('overview.own_name')}>
              <input autoFocus required maxLength={MAX_PRESET_NAME} value={name} onChange={(event) => setName(event.target.value)} placeholder={t('overview.own_name_placeholder')} className={INPUT_CLASS} />
            </Field>
            {wanted && (replaces || full) && (
              <p role="status" className="rounded-2xl bg-amber-50 px-4 py-3 text-sm font-medium text-amber-800 dark:bg-amber-900/30 dark:text-amber-200">
                {t(replaces ? 'overview.own_exists' : 'overview.own_full', { max: MAX_OWN_PRESETS })}
              </p>
            )}
          </form>
        </Dialog>
      )}
      <ConfirmActionModal
        open={removing !== null}
        tone="warning"
        title={t('overview.own_delete')}
        description={removing ? t('overview.own_delete_confirm', { name: removing.name }) : ''}
        confirmLabel={t('common.delete')}
        onCancel={() => setRemoving(null)}
        onConfirm={() => {
          if (removing) void store(own.filter((item) => item !== removing), t('overview.own_deleted', { name: removing.name }))
          setRemoving(null)
        }}
      />
    </div>
  )
}
