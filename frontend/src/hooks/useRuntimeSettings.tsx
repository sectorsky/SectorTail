'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Holds the settings that start from .env, together with unsaved edits, for every field on a page.
 * JA: .env を初期値とする設定と未保存の編集を、画面内のすべての入力欄のためにまとめて保持する。
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import toast from 'react-hot-toast'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { settingsApi } from '@/lib/api'
import { PERM } from '@/lib/permissions'
import { isReauthCancelled } from '@/lib/reauth'
import type { RuntimeSetting, SettingDraft, SettingValue } from '@/lib/runtimeSettings'
import { extractErrorMessage } from '@/lib/utils'

interface RuntimeSettingsValue {
  find: (name: string) => RuntimeSetting | undefined
  draftOf: (name: string) => SettingDraft | undefined
  canEdit: (setting: RuntimeSetting) => boolean
  setValue: (name: string, value: SettingValue) => void
  resetValue: (name: string) => void
  loading: boolean
  saving: boolean
  dirty: boolean
  /** EN: Resolves to whether everything was saved. JA: すべて保存できたかどうかを返す。 */
  save: (options?: { quiet?: boolean }) => Promise<boolean>
}

const RuntimeSettingsContext = createContext<RuntimeSettingsValue | null>(null)

export function RuntimeSettingsProvider({ children }: { children: ReactNode }) {
  const { t } = useI18n()
  const { user, hasPermission } = useAuth()
  const [settings, setSettings] = useState<Record<string, RuntimeSetting>>({})
  const [drafts, setDrafts] = useState<Record<string, SettingDraft>>({})
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)

  const accept = useCallback((items: RuntimeSetting[]) => setSettings(Object.fromEntries(items.map((item) => [item.name, item]))), [])

  useEffect(() => {
    settingsApi.getRuntime()
      .then((response) => accept(response.data.settings))
      .catch((err) => toast.error(extractErrorMessage(err, t('settings.load_error'), t)))
      .finally(() => setLoading(false))
  }, [accept, t])

  const setDraft = useCallback((name: string, draft: SettingDraft | null) => setDrafts((current) => {
    const next = { ...current }
    if (draft === null) delete next[name]
    else next[name] = draft
    return next
  }), [])

  const setValue = useCallback((name: string, value: SettingValue) => {
    const setting = settings[name]
    if (!setting) return
    setDraft(name, value === (setting.kind === 'secret' ? '' : setting.value) ? null : { value })
  }, [settings, setDraft])

  const resetValue = useCallback((name: string) => setDraft(name, settings[name]?.changed ? 'reset' : null), [settings, setDraft])

  const save = useCallback(async ({ quiet = false }: { quiet?: boolean } = {}) => {
    const entries = Object.entries(drafts)
    if (entries.length === 0) return true
    setSaving(true)
    try {
      const { data } = await settingsApi.updateRuntime({
        values: Object.fromEntries(entries.flatMap(([name, draft]) => (draft === 'reset' ? [] : [[name, draft.value]]))),
        reset: entries.filter(([, draft]) => draft === 'reset').map(([name]) => name),
      })
      accept(data.settings)
      setDrafts({})
      if (!quiet) toast.success(t('settings.save_success'))
      return true
    } catch (err) {
      if (!isReauthCancelled(err)) toast.error(extractErrorMessage(err, t('settings.save_error'), t))
      return false
    } finally {
      setSaving(false)
    }
  }, [accept, drafts, t])

  const isAdmin = user?.role === 'admin'
  const canWrite = hasPermission(PERM.MENU_SETTINGS_WRITE)
  const value = useMemo<RuntimeSettingsValue>(() => ({
    find: (name) => settings[name],
    draftOf: (name) => drafts[name],
    canEdit: (setting) => canWrite && (isAdmin || !setting.protected),
    setValue,
    resetValue,
    loading,
    saving,
    dirty: Object.keys(drafts).length > 0,
    save,
  }), [settings, drafts, canWrite, isAdmin, setValue, resetValue, loading, saving, save])

  return <RuntimeSettingsContext.Provider value={value}>{children}</RuntimeSettingsContext.Provider>
}

export function useRuntimeSettings(): RuntimeSettingsValue {
  const value = useContext(RuntimeSettingsContext)
  if (!value) throw new Error('useRuntimeSettings must be used inside RuntimeSettingsProvider')
  return value
}
