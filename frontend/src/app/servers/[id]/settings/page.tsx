'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Categorized 6-tab server settings page (/servers/[id]/settings) with per-tab dirty tracking and independent saving.
 * JA: 設定カテゴリ別の6タブ構成とタブ単位保存・未保存検知を備えたサーバー個別設定画面 (/servers/[id]/settings)。
 */

import { Suspense, useEffect, useState } from 'react'
import { useParams } from 'next/navigation'
import LoadingSpinner from '@/components/LoadingSpinner'
import AppLayout from '@/components/layout/AppLayout'
import ServerCloneModal from '@/components/server/ServerCloneModal'
import ServerGamePropertiesCard from '@/components/server/ServerGamePropertiesCard'
import ServerVersionUpgradeModal from '@/components/server/ServerVersionUpgradeModal'
import ServerWorldManagementCard from '@/components/server/ServerWorldManagementCard'
import ServerGeneralSettingsTab from '@/components/server/settings/ServerGeneralSettingsTab'
import ServerIntegrationsSettingsTab from '@/components/server/settings/ServerIntegrationsSettingsTab'
import ServerMaintenanceSettingsTab from '@/components/server/settings/ServerMaintenanceSettingsTab'
import ServerNetworkExposureCard from '@/components/server/ServerNetworkExposureCard'
import ServerRuntimeSettingsTab from '@/components/server/settings/ServerRuntimeSettingsTab'
import ServerSettingsTabBar from '@/components/server/settings/ServerSettingsTabBar'
import { Setting, SettingFocusProvider } from '@/components/server/settings/SettingFocus'
import SettingsSearch from '@/components/server/settings/SettingsSearch'
import { useI18n } from '@/contexts/I18nContext'
import { useServerSettings } from '@/hooks/useServerSettings'
import { isProxyServerType } from '@/lib/serverTypes'

function ServerSettingsContent() {
  const { t } = useI18n()
  const params = useParams()
  const serverId = params.id as string

  const settings = useServerSettings(serverId)
  const { server, form, loading, activeTab } = settings

  const [showCloneModal, setShowCloneModal] = useState(false)
  const [showUpgradeModal, setShowUpgradeModal] = useState(false)
  const [upgradeEpoch, setUpgradeEpoch] = useState(0)

  // EN: Lazy-mount Properties and World tabs on first visit, then retain state across tab switches.
  // JA: Properties / World タブは初回表示時にマウントし、以降は非表示保持で編集中状態を維持する。
  const [mountedProperties, setMountedProperties] = useState(false)
  const [mountedWorld, setMountedWorld] = useState(false)

  useEffect(() => {
    if (activeTab === 'properties') setMountedProperties(true)
    if (activeTab === 'world') setMountedWorld(true)
  }, [activeTab])

  const pageTitle = server
    ? t('common.server_page_title', {
        server: server.display_name || server.name,
        page: t('server_settings.title'),
      })
    : t('server_settings.title')

  if (loading) {
    return (
      <AppLayout requiredPermission="server.settings.read" title={t('server_settings.title')} maxWidth="form">
        <LoadingSpinner className="py-20" />
      </AppLayout>
    )
  }

  if (!server || !form) {
    return (
      <AppLayout requiredPermission="server.settings.read" title={t('server_settings.title')} maxWidth="form">
        <p className="py-20 text-center text-base font-bold text-gray-700 dark:text-gray-100">{t('server_settings.not_found')}</p>
      </AppLayout>
    )
  }

  const isSavedProxy = isProxyServerType(settings.savedServerType)

  return (
    <AppLayout requiredPermission="server.settings.read" title={pageTitle} maxWidth="form">
      <div className="space-y-6">
        <SettingsSearch serverType={settings.savedServerType} onOpenTab={settings.setActiveTab} />
        <ServerSettingsTabBar
          activeTab={activeTab}
          dirtyMap={settings.dirtyMap}
          onSelectTab={settings.setActiveTab}
        />

        <div role="tabpanel" className="space-y-6">
          {activeTab === 'general' && (
            <ServerGeneralSettingsTab
              server={server}
              form={form}
              savedServerType={settings.savedServerType}
              conflictingPortServerNames={settings.conflictingPortServerNames}
              hasCustomIcon={settings.hasCustomIcon}
              canUpdateServer={settings.canUpdateServer}
              canWriteSettings={settings.canWriteSettings}
              isDirty={settings.dirtyMap.general}
              saving={settings.savingTab === 'general'}
              onChangeForm={settings.updateForm}
              onSave={() => void settings.saveTab('general')}
              onDiscard={() => settings.discardTab('general')}
              onNavigateToMaintenance={() => settings.setActiveTab('maintenance')}
              onIconChanged={settings.handleIconChanged}
            />
          )}

          {activeTab === 'runtime' && (
            <ServerRuntimeSettingsTab
              form={form}
              savedServerType={settings.savedServerType}
              effectiveServerType={settings.effectiveServerType}
              installedJavas={settings.installedJavas}
              cpuQuotaMode={settings.cpuQuotaMode}
              hostMemoryTotalMb={settings.hostMemoryTotalMb}
              recommendedMajor={settings.recommendedMajor}
              javaSelectOptions={settings.javaSelectOptions}
              launchPreview={settings.launchPreview}
              launchFileExists={settings.launchFileExists}
              canUpdateServer={settings.canUpdateServer}
              isDirty={settings.dirtyMap.runtime}
              saving={settings.savingTab === 'runtime'}
              onChangeForm={settings.updateForm}
              onSave={() => void settings.saveTab('runtime')}
              onDiscard={() => settings.discardTab('runtime')}
            />
          )}

          {mountedProperties && (
            <div className={activeTab === 'properties' ? '' : 'hidden'} aria-hidden={activeTab !== 'properties'}>
              <ServerGamePropertiesCard
                key={`props-${upgradeEpoch}`}
                serverId={serverId}
                isProxy={isSavedProxy}
                disabled={!settings.canWriteSettings}
                onDirtyChange={settings.setPropertiesDirty}
              />
            </div>
          )}

          {mountedWorld && (
            <div className={activeTab === 'world' ? '' : 'hidden'} aria-hidden={activeTab !== 'world'}>
              <Setting id="world">
                <ServerWorldManagementCard
                  key={`world-${upgradeEpoch}`}
                  serverId={serverId}
                  serverStatus={server.status}
                  isProxy={isSavedProxy}
                  canWrite={settings.canWriteSettings}
                />
              </Setting>
            </div>
          )}

          {activeTab === 'integrations' && (
            <>
              <ServerIntegrationsSettingsTab
                server={server}
                form={form}
                savedServerType={settings.savedServerType}
                rconPasswordSet={settings.rconPasswordSet}
                rconRegenerating={settings.rconRegenerating}
                webhookTesting={settings.webhookTesting}
                canUpdateServer={settings.canUpdateServer}
                canManageDiscord={settings.canManageDiscord}
                isDirty={settings.dirtyMap.integrations}
                saving={settings.savingTab === 'integrations'}
                onChangeForm={settings.updateForm}
                onRegenerateRcon={() => void settings.regenerateRcon()}
                onTestWebhook={() => void settings.testWebhook()}
                onSave={() => void settings.saveTab('integrations')}
                onDiscard={() => settings.discardTab('integrations')}
                onCredentialsMutated={() => void settings.reloadAfterExternalAction()}
              />
              <Setting id="network">
                <ServerNetworkExposureCard serverId={serverId} server={server} canWriteSettings={settings.canWriteSettings} />
              </Setting>
            </>
          )}

          {activeTab === 'maintenance' && (
            <ServerMaintenanceSettingsTab
              server={server}
              form={form}
              savedServerType={settings.savedServerType}
              canUpdateServer={settings.canUpdateServer}
              canWriteSettings={settings.canWriteSettings}
              canCloneServer={settings.canCloneServer}
              canDeleteServer={settings.canDeleteServer}
              isDirty={settings.dirtyMap.maintenance}
              saving={settings.savingTab === 'maintenance'}
              onChangeForm={settings.updateForm}
              onSave={() => void settings.saveTab('maintenance')}
              onDiscard={() => settings.discardTab('maintenance')}
              onOpenUpgradeModal={() => setShowUpgradeModal(true)}
              onOpenCloneModal={() => setShowCloneModal(true)}
            />
          )}
        </div>
      </div>

      {showCloneModal && (
        <ServerCloneModal sourceServer={server} onClose={() => setShowCloneModal(false)} />
      )}

      {showUpgradeModal && (
        <ServerVersionUpgradeModal
          onClose={() => setShowUpgradeModal(false)}
          serverId={serverId}
          currentVersion={
            settings.savedServerType === 'bedrock'
              ? server.bedrock_version || server.mc_version
              : server.mc_version
          }
          currentServerType={settings.savedServerType}
          currentJavaVersion={server.java_version}
          installedJavas={settings.installedJavas}
          serverStatus={server.status}
          onUpgraded={() => {
            void settings.reloadAfterExternalAction()
            setUpgradeEpoch((epoch) => epoch + 1)
          }}
        />
      )}
    </AppLayout>
  )
}

export default function ServerSettingsPage() {
  const { t } = useI18n()
  return (
    <Suspense
      fallback={
        <AppLayout requiredPermission="server.settings.read" title={t('server_settings.title')} maxWidth="form">
          <LoadingSpinner className="py-20" />
        </AppLayout>
      }
    >
      <SettingFocusProvider>
        <ServerSettingsContent />
      </SettingFocusProvider>
    </Suspense>
  )
}
