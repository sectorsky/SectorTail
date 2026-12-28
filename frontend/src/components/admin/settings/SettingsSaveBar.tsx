'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Bar that stays at the bottom of the screen while a settings page has unsaved changes.
 * JA: 設定の画面に未保存の変更がある間、画面の下に表示し続ける保存用のバー。
 */
import { Save } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

export default function SettingsSaveBar({ saving, onSave }: { saving: boolean; onSave: () => void }) {
  const { t } = useI18n()
  return (
    <div className="sticky bottom-tabbar z-20 flex flex-wrap items-center justify-end gap-3 rounded-3xl border border-line bg-white/95 px-4 py-3 shadow-lg backdrop-blur dark:bg-dream-surface lg:bottom-4">
      <span role="status" className="text-sm font-bold text-gray-700 dark:text-gray-200">{t('server_settings.tab_unsaved_badge')}</span>
      <button type="button" onClick={onSave} disabled={saving} className="btn-puffy inline-flex min-h-11 items-center justify-center gap-2 px-6 text-sm disabled:opacity-50">
        <Save size={17} aria-hidden="true" /> {saving ? t('settings.saving_button') : t('settings.save_button')}
      </button>
    </div>
  )
}
