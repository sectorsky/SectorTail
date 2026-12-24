'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: System settings administration page (/admin/settings) organized into 3 clean tabs with dirty-key saving.
 * JA: 基本・外部連携・詳細の3タブ構成と差分保存・確認モーダルを備えたシステム設定画面 (/admin/settings)。
 */

import { useState } from 'react'
import { Link2, Save, Settings as SettingsIcon, SlidersHorizontal } from 'lucide-react'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import AdminAdvancedSettingsTab from '@/components/admin/settings/AdminAdvancedSettingsTab'
import AdminGeneralSettingsTab from '@/components/admin/settings/AdminGeneralSettingsTab'
import AdminIntegrationsSettingsTab from '@/components/admin/settings/AdminIntegrationsSettingsTab'
import AppLayout from '@/components/layout/AppLayout'
import TabNav from '@/components/ui/TabNav'
import { useI18n } from '@/contexts/I18nContext'
import { useAdminSettings } from '@/hooks/useAdminSettings'

type SettingsTab = 'general' | 'integrations' | 'advanced'

const TABS = [
  { key: 'general', labelKey: 'settings.tab_general', icon: SettingsIcon },
  { key: 'integrations', labelKey: 'settings.tab_integrations', icon: Link2 },
  { key: 'advanced', labelKey: 'settings.tab_advanced', icon: SlidersHorizontal },
] as const

export default function AdminSettingsPage() {
  const { t } = useI18n()
  const state = useAdminSettings()
  const [tab, setTab] = useState<SettingsTab>('general')

  return (
    <AppLayout requiredPermission="menu.settings.read" title={t('settings.title')} maxWidth="form">
      {state.loading ? (
        <LoadingSpinner className="py-20" />
      ) : (
        <div className="space-y-5">
          <TabNav label={t('settings.title')} active={tab} onSelect={(key) => setTab(key as SettingsTab)} items={TABS.map((item) => ({ key: item.key, label: t(item.labelKey), icon: item.icon }))} />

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

          {state.canWriteSettings && state.hasUnsavedChanges && (
            <div className="sticky bottom-tabbar z-20 flex flex-wrap items-center justify-end gap-3 rounded-3xl border border-pastel-blue/50 bg-white/95 px-4 py-3 shadow-lg backdrop-blur dark:border-dream-border dark:bg-dream-surface/95 lg:bottom-4">
              <span role="status" className="text-sm font-bold text-gray-700 dark:text-gray-200">{t('server_settings.tab_unsaved_badge')}</span>
              <button type="button" onClick={() => void state.save()} disabled={state.saving} className="btn-puffy inline-flex min-h-11 items-center justify-center gap-2 px-6 text-sm disabled:opacity-50">
                <Save size={17} aria-hidden="true" /> {state.saving ? t('settings.saving_button') : t('settings.save_button')}
              </button>
            </div>
          )}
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
    </AppLayout>
  )
}
