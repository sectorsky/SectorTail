'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shared settings (/admin/settings) in three tabs, with a search box and one save bar for all of them.
 * JA: 全体の設定 (/admin/settings)。3 つのタブに分け、検索欄と、全タブ共通の保存バーを備える。
 */

import { useState } from 'react'
import { Link2, Settings as SettingsIcon, SlidersHorizontal } from 'lucide-react'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import AdminAdvancedSettingsTab from '@/components/admin/settings/AdminAdvancedSettingsTab'
import AdminGeneralSettingsTab from '@/components/admin/settings/AdminGeneralSettingsTab'
import AdminIntegrationsSettingsTab from '@/components/admin/settings/AdminIntegrationsSettingsTab'
import AdminSettingsSearch from '@/components/admin/settings/AdminSettingsSearch'
import SettingsSaveBar from '@/components/admin/settings/SettingsSaveBar'
import AppLayout from '@/components/layout/AppLayout'
import { SettingFocusProvider } from '@/components/server/settings/SettingFocus'
import TabNav from '@/components/ui/TabNav'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { useAdminSettings } from '@/hooks/useAdminSettings'
import { RuntimeSettingsProvider, useRuntimeSettings } from '@/hooks/useRuntimeSettings'
import { TAB_LABEL_KEYS, type AdminSettingsTab } from '@/lib/adminSettingsIndex'

const TABS = [
  { key: 'general', labelKey: TAB_LABEL_KEYS.general, icon: SettingsIcon },
  { key: 'integrations', labelKey: TAB_LABEL_KEYS.integrations, icon: Link2 },
  { key: 'advanced', labelKey: TAB_LABEL_KEYS.advanced, icon: SlidersHorizontal },
] as const

function AdminSettings() {
  const { t } = useI18n()
  const state = useAdminSettings()
  const runtime = useRuntimeSettings()
  const { reload } = useAppSettings()
  const [tab, setTab] = useState<AdminSettingsTab>('general')

  const saveAll = async () => {
    const both = runtime.dirty && state.hasUnsavedChanges
    if (!(await runtime.save({ quiet: both }))) return
    if (state.hasUnsavedChanges) await state.save()
    else await reload()
    await state.refreshSftpStatus()
  }

  return (
    <>
      {state.loading || runtime.loading ? (
        <LoadingSpinner className="py-20" />
      ) : (
        <div className="space-y-5">
          <AdminSettingsSearch onOpenTab={setTab} />
          <TabNav label={t('settings.title')} active={tab} onSelect={(key) => setTab(key as AdminSettingsTab)} items={TABS.map((item) => ({ key: item.key, label: t(item.labelKey), icon: item.icon }))} />

          <p className="text-sm text-gray-600 dark:text-gray-300">{t('settings.source_note')}</p>

          {tab === 'general' && (
            <AdminGeneralSettingsTab
              canWriteSettings={state.canWriteSettings}
              settings={state.settings}
              onChangeField={state.setField}
              pendingLang={state.pendingLang}
              appliedLang={state.appliedLang}
              langApplying={state.langApplying}
              onSelectLang={state.handleLangSelect}
              onApplyLang={state.applyLanguage}
              languageFiles={state.languageFiles}
              languageBusy={state.languageBusy}
              onUploadLanguage={state.uploadLanguageFile}
              onDownloadLanguage={state.downloadLanguageFile}
              onRequestDeleteLanguage={state.setConfirmLangDelete}
            />
          )}

          {tab === 'integrations' && (
            <AdminIntegrationsSettingsTab
              canWriteSettings={state.canWriteSettings}
              oauthClients={state.oauthClients}
              oauthDrafts={state.oauthDrafts}
              setOauthDrafts={state.setOauthDrafts}
              oauthBusy={state.oauthBusy}
              onSaveOauthClient={state.saveOauthClient}
              onRequestDeleteOauthClient={state.setConfirmOauthDelete}
              sftpStatus={state.sftpStatus}
              sftpRestarting={state.sftpRestarting}
              onRefreshSftpStatus={state.refreshSftpStatus}
              onRequestRestartSftp={() => state.setConfirmSftpRestart(true)}
            />
          )}

          {tab === 'advanced' && (
            <AdminAdvancedSettingsTab
              canWriteSettings={state.canWriteSettings}
              settings={state.settings}
              onChangeField={state.setField}
              envList={state.envList}
            />
          )}

          {(runtime.dirty || (state.canWriteSettings && state.hasUnsavedChanges)) && <SettingsSaveBar saving={runtime.saving || state.saving} onSave={() => void saveAll()} />}
        </div>
      )}

      <ConfirmActionModal
        open={Boolean(state.confirmLangDelete)}
        tone="danger"
        title={t('settings.language_delete_title')}
        description={state.confirmLangDelete ? t('common.delete_confirm', { code: state.confirmLangDelete }) : ''}
        confirmLabel={t('common.delete')}
        loading={state.languageBusy}
        onCancel={() => state.setConfirmLangDelete(null)}
        onConfirm={state.confirmDeleteLanguageFile}
      />

      <ConfirmActionModal
        open={Boolean(state.confirmOauthDelete)}
        tone="danger"
        title={t('settings.oauth_section.delete_title')}
        description={state.confirmOauthDelete ? t('settings.oauth_section.delete_confirm', { provider: state.confirmOauthDelete }) : ''}
        confirmLabel={t('settings.oauth_section.delete')}
        loading={Boolean(state.oauthBusy)}
        onCancel={() => state.setConfirmOauthDelete(null)}
        onConfirm={state.confirmDeleteOauthClient}
      />

      <ConfirmActionModal
        open={state.confirmSftpRestart}
        tone="warning"
        title={t('settings.sftp_restart')}
        description={t('settings.sftp_restart_confirm')}
        confirmLabel={t('settings.sftp_restart')}
        loading={state.sftpRestarting}
        onCancel={() => state.setConfirmSftpRestart(false)}
        onConfirm={state.confirmRestartSftp}
      />
    </>
  )
}

export default function AdminSettingsPage() {
  const { t } = useI18n()
  return (
    <AppLayout requiredPermission="menu.settings.read" title={t('settings.title')} maxWidth="form">
      <RuntimeSettingsProvider>
        <SettingFocusProvider>
          <AdminSettings />
        </SettingFocusProvider>
      </RuntimeSettingsProvider>
    </AppLayout>
  )
}
