'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: System settings administration page (/admin/settings) organized into 3 clean tabs with dirty-key saving.
 * JA: 基本・外部連携・詳細の3タブ構成と差分保存・確認モーダルを備えたシステム設定画面 (/admin/settings)。
 */

import { useState } from 'react'
import { motion } from 'framer-motion'
import { Link2, Save, Settings as SettingsIcon, SlidersHorizontal } from 'lucide-react'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import AdminAdvancedSettingsTab from '@/components/admin/settings/AdminAdvancedSettingsTab'
import AdminGeneralSettingsTab from '@/components/admin/settings/AdminGeneralSettingsTab'
import AdminIntegrationsSettingsTab from '@/components/admin/settings/AdminIntegrationsSettingsTab'
import AppLayout from '@/components/layout/AppLayout'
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
        <div className="space-y-6 pb-20">
          <div className="flex flex-wrap gap-2">
            {TABS.map((item) => {
              const Icon = item.icon
              const active = tab === item.key
              return (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => setTab(item.key)}
                  className={`flex items-center gap-2 rounded-2xl px-4 py-2 text-sm font-black transition ${
                    active
                      ? 'bg-pastel-blue text-gray-800 shadow-btn dark:bg-dream-neon-blue dark:text-gray-900'
                      : 'bg-white text-gray-600 hover:bg-pastel-blue/15 dark:bg-dream-surface dark:text-gray-300 dark:hover:bg-dream-bg'
                  }`}
                >
                  <Icon size={15} />
                  <span>{t(item.labelKey)}</span>
                </button>
              )
            })}
          </div>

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
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              className="pointer-events-none sticky bottom-tabbar z-30 lg:bottom-4 flex justify-end"
            >
              <div className="pointer-events-auto flex w-fit max-w-full flex-wrap items-center gap-3 rounded-2xl border-2 border-pastel-pink/55 bg-white/95 px-4 py-2.5 shadow-puffy-pink backdrop-blur-md dark:border-dream-neon-pink/45 dark:bg-dream-surface/95 dark:shadow-puffy-dark">
                <span className="inline-flex items-center gap-2 text-xs font-bold text-gray-600 dark:text-gray-200">
                  <span className="h-2 w-2 animate-pulse rounded-full bg-pastel-pink dark:bg-dream-neon-pink" />
                  {t('server_settings.tab_unsaved_badge')}
                </span>
                <button
                  type="button"
                  onClick={() => void state.save()}
                  disabled={state.saving}
                  className="btn-puffy inline-flex items-center justify-center gap-2 px-5 py-2 text-sm font-black text-gray-800 disabled:opacity-50"
                >
                  <Save size={15} />
                  {state.saving ? t('settings.saving_button') : t('settings.save_button')}
                </button>
              </div>
            </motion.div>
          )}
        </div>
      )}

      <ConfirmActionModal
        open={Boolean(state.confirmLangDelete)}
        tone="danger"
        title={t('common.delete')}
        description={state.confirmLangDelete ? t('common.delete_confirm', { code: state.confirmLangDelete }) : ''}
        confirmLabel={t('common.delete')}
        loading={state.languageBusy}
        onCancel={() => state.setConfirmLangDelete(null)}
        onConfirm={state.confirmDeleteLanguageFile}
      />

      <ConfirmActionModal
        open={Boolean(state.confirmOauthDelete)}
        tone="danger"
        title={t('settings.oauth_section.delete')}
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
