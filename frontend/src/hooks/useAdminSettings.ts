'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing admin settings state, dirty-key diff saving, OAuth clients, language packs, and SFTP service controls.
 * JA: 管理者設定の読込・差分保存（変更キーのみPATCH）、OAuthクライアント、言語パック、SFTP制御を管理するカスタムフック。
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import toast from 'react-hot-toast'

import { toastWarning } from '@/components/icons/yumekawaToast'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { languageApi, settingsApi, sftpApi, userApi } from '@/lib/api'
import { PERM } from '@/lib/permissions'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage, translateI18nText } from '@/lib/utils'
import {
  computeSettingsDiff,
  DEFAULT_ADMIN_SETTINGS,
  type AdminSettingsValues,
  type EnvEntry,
  type OAuthClientInfo,
  type SftpStatusInfo,
} from './adminSettingsUtils'

export type { AdminSettingsValues, EnvEntry, OAuthClientInfo, SftpStatusInfo }

export function useAdminSettings() {
  const { hasPermission } = useAuth()
  const canWriteSettings = hasPermission(PERM.MENU_SETTINGS_WRITE)
  const { t, lang: appliedLang, applyLang } = useI18n()
  const { patchSettings, reload: reloadSettings } = useAppSettings()

  const [settings, setSettings] = useState<AdminSettingsValues>(DEFAULT_ADMIN_SETTINGS)
  const [baseline, setBaseline] = useState<AdminSettingsValues>(DEFAULT_ADMIN_SETTINGS)
  const [envList, setEnvList] = useState<EnvEntry[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [sftpStatus, setSftpStatus] = useState<SftpStatusInfo | null>(null)
  const [sftpRestarting, setSftpRestarting] = useState(false)
  const [pendingLang, setPendingLang] = useState<string | null>(null)
  const [langApplying, setLangApplying] = useState(false)
  const [languageFiles, setLanguageFiles] = useState<Array<{ code: string; label: string; is_standard?: boolean }>>([])
  const [languageBusy, setLanguageBusy] = useState(false)
  const [oauthClients, setOauthClients] = useState<OAuthClientInfo[]>([])
  const [oauthDrafts, setOauthDrafts] = useState<Record<string, { client_id: string; client_secret: string }>>({})
  const [oauthBusy, setOauthBusy] = useState('')
  const [confirmLangDelete, setConfirmLangDelete] = useState<string | null>(null)
  const [confirmOauthDelete, setConfirmOauthDelete] = useState<string | null>(null)
  const [confirmSftpRestart, setConfirmSftpRestart] = useState(false)

  const load = useCallback(async () => {
    try {
      const [sRes, envRes, oauthRes] = await Promise.all([
        settingsApi.get(),
        settingsApi.getEnv().catch(() => null),
        settingsApi.listOauthClients().catch(() => null),
      ])
      const loaded: AdminSettingsValues = {
        timezone: String(sRes.data?.timezone ?? DEFAULT_ADMIN_SETTINGS.timezone),
        language: String(sRes.data?.language ?? DEFAULT_ADMIN_SETTINGS.language),
        backup_max_count: String(sRes.data?.backup_max_count ?? DEFAULT_ADMIN_SETTINGS.backup_max_count),
        metrics_interval_seconds: String(sRes.data?.metrics_interval_seconds ?? DEFAULT_ADMIN_SETTINGS.metrics_interval_seconds),
        metrics_console_probe_interval_seconds: String(sRes.data?.metrics_console_probe_interval_seconds ?? DEFAULT_ADMIN_SETTINGS.metrics_console_probe_interval_seconds),
        metrics_player_probe_mode: String(sRes.data?.metrics_player_probe_mode ?? DEFAULT_ADMIN_SETTINGS.metrics_player_probe_mode),
        auto_restart_on_crash: String(sRes.data?.auto_restart_on_crash ?? DEFAULT_ADMIN_SETTINGS.auto_restart_on_crash),
        metrics_jmx_enabled: String(sRes.data?.metrics_jmx_enabled ?? DEFAULT_ADMIN_SETTINGS.metrics_jmx_enabled),
        metrics_jmx_url: String(sRes.data?.metrics_jmx_url ?? DEFAULT_ADMIN_SETTINGS.metrics_jmx_url),
      }
      setSettings(loaded)
      setBaseline(loaded)
      if (envRes) setEnvList(envRes.data.env ?? [])
      if (oauthRes) {
        const clients = (oauthRes.data.clients ?? []) as OAuthClientInfo[]
        setOauthClients(clients)
        setOauthDrafts((prev) => {
          const next = { ...prev }
          for (const c of clients) next[c.provider] = { client_id: c.client_id, client_secret: prev[c.provider]?.client_secret ?? '' }
          return next
        })
      }
    } catch {
      toast.error(t('settings.load_error'))
    } finally {
      setLoading(false)
    }
  }, [t])

  const reloadLanguageFiles = useCallback(async () => {
    try { setLanguageFiles((await languageApi.list()).data.languages || []) } catch {}
  }, [])

  const refreshSftpStatus = useCallback(async () => {
    try { setSftpStatus((await sftpApi.status()).data) } catch { setSftpStatus(null) }
  }, [])

  useEffect(() => { void load() }, [load])
  useEffect(() => { void reloadLanguageFiles() }, [reloadLanguageFiles])
  useEffect(() => {
    void refreshSftpStatus()
    const timer = window.setInterval(() => void refreshSftpStatus(), 15000)
    return () => window.clearInterval(timer)
  }, [refreshSftpStatus])

  const setField = useCallback((key: keyof AdminSettingsValues, val: string) => setSettings((p) => ({ ...p, [key]: val })), [])
  const dirtyPatch = useMemo(() => computeSettingsDiff(settings, baseline), [settings, baseline])
  const hasUnsavedChanges = useMemo(() => Object.keys(dirtyPatch).length > 0, [dirtyPatch])

  const handleLangSelect = useCallback((code: string) => {
    setPendingLang(code)
    setSettings((p) => ({ ...p, language: code }))
  }, [])

  const applyLanguage = useCallback(async () => {
    if (!canWriteSettings) return
    const target = pendingLang ?? settings.language
    if (target === appliedLang && target === settings.language) return
    setLangApplying(true)
    try {
      await settingsApi.update({ language: target })
      await userApi.updateMyLanguage(target).catch(() => {})
      applyLang(target)
      patchSettings({ language: target })
      setBaseline((p) => ({ ...p, language: target }))
      setPendingLang(null)
      toast.success(t('settings.language_applied'))
    } catch (e) {
      toast.error(extractErrorMessage(e, t('settings.save_error'), t))
    } finally {
      setLangApplying(false)
    }
  }, [canWriteSettings, pendingLang, settings.language, appliedLang, applyLang, patchSettings, t])

  const save = useCallback(async () => {
    if (!canWriteSettings || !hasUnsavedChanges) return
    setSaving(true)
    try {
      await settingsApi.update(dirtyPatch)
      if (dirtyPatch.language) {
        await userApi.updateMyLanguage(settings.language).catch(() => {})
        applyLang(settings.language)
      }
      patchSettings({ timezone: settings.timezone, language: settings.language })
      await reloadSettings()
      setBaseline(settings)
      setPendingLang(null)
      toast.success(t('settings.save_success'))
    } catch (e) {
      toast.error(extractErrorMessage(e, t('settings.save_error'), t))
    } finally {
      setSaving(false)
    }
  }, [canWriteSettings, hasUnsavedChanges, dirtyPatch, settings, applyLang, patchSettings, reloadSettings, t])

  const uploadLanguageFile = useCallback(async (file?: File) => {
    if (!canWriteSettings || !file) return
    setLanguageBusy(true)
    try {
      const res = await languageApi.upload(file)
      await reloadLanguageFiles()
      if (res.data.missing_count) toastWarning(`${t('language.missing_fallback')} (${res.data.missing_count})`)
      else toast.success(t('common.language_uploaded'))
    } catch (e) {
      toast.error(extractErrorMessage(e, t('common.upload_error'), t))
    } finally {
      setLanguageBusy(false)
    }
  }, [canWriteSettings, reloadLanguageFiles, t])

  const downloadLanguageFile = useCallback(async (code: string) => {
    try {
      const url = URL.createObjectURL((await languageApi.download(code)).data)
      try { const a = document.createElement('a'); a.href = url; a.download = `${code}.json`; a.click() }
      finally { URL.revokeObjectURL(url) }
    } catch (e) {
      toast.error(extractErrorMessage(e, t('common.download_error'), t))
    }
  }, [t])

  const confirmDeleteLanguageFile = useCallback(async () => {
    if (!canWriteSettings || !confirmLangDelete) return
    setLanguageBusy(true)
    try {
      await languageApi.remove(confirmLangDelete)
      await reloadLanguageFiles()
      toast.success(t('common.language_deleted'))
      setConfirmLangDelete(null)
    } catch (e) {
      toast.error(extractErrorMessage(e, t('common.delete_error'), t))
    } finally {
      setLanguageBusy(false)
    }
  }, [canWriteSettings, confirmLangDelete, reloadLanguageFiles, t])

  const confirmRestartSftp = useCallback(async () => {
    if (!canWriteSettings) return
    setSftpRestarting(true)
    try {
      const response = await sftpApi.restart()
      setSftpStatus(response.data)
      setConfirmSftpRestart(false)
      if (response.data.success) toast.success(t('settings.sftp_restart_success'))
      else toast.error(translateI18nText(response.data.last_error, t, t('settings.sftp_restart_failed')))
    } catch (err) {
      toast.error(extractErrorMessage(err, t('settings.sftp_restart_failed'), t))
    } finally {
      setSftpRestarting(false)
    }
  }, [canWriteSettings, t])

  const saveOauthClient = useCallback(async (provider: string) => {
    if (!canWriteSettings) return
    const draft = oauthDrafts[provider] || { client_id: '', client_secret: '' }
    if (!draft.client_id.trim()) { toast.error(t('api.oauth.client_id_required')); return }
    setOauthBusy(provider)
    try {
      await settingsApi.saveOauthClient({ provider, client_id: draft.client_id.trim(), client_secret: draft.client_secret })
      toast.success(t('settings.oauth_section.saved'))
      setOauthDrafts((prev) => ({ ...prev, [provider]: { ...draft, client_secret: '' } }))
      await load()
    } catch (err) {
      if (isReauthCancelled(err)) return
      toast.error(extractErrorMessage(err, t('settings.oauth_section.save_failed'), t))
    } finally {
      setOauthBusy('')
    }
  }, [canWriteSettings, oauthDrafts, t, load])

  const confirmDeleteOauthClient = useCallback(async () => {
    if (!canWriteSettings || !confirmOauthDelete) return
    setOauthBusy(confirmOauthDelete)
    try {
      await settingsApi.deleteOauthClient(confirmOauthDelete)
      toast.success(t('settings.oauth_section.deleted'))
      setOauthDrafts((prev) => ({ ...prev, [confirmOauthDelete]: { client_id: '', client_secret: '' } }))
      setConfirmOauthDelete(null)
      await load()
    } catch (err) {
      if (isReauthCancelled(err)) return
      toast.error(extractErrorMessage(err, t('settings.oauth_section.delete_failed'), t))
    } finally {
      setOauthBusy('')
    }
  }, [canWriteSettings, confirmOauthDelete, t, load])

  return {
    canWriteSettings, settings, setField, hasUnsavedChanges, loading, saving, save,
    pendingLang, appliedLang, langApplying, handleLangSelect, applyLanguage,
    languageFiles, languageBusy, uploadLanguageFile, downloadLanguageFile,
    confirmLangDelete, setConfirmLangDelete, confirmDeleteLanguageFile,
    envList, sftpStatus, sftpRestarting, refreshSftpStatus,
    confirmSftpRestart, setConfirmSftpRestart, confirmRestartSftp,
    oauthClients, oauthDrafts, setOauthDrafts, oauthBusy, saveOauthClient,
    confirmOauthDelete, setConfirmOauthDelete, confirmDeleteOauthClient,
  }
}
