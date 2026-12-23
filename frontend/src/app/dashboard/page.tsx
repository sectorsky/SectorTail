'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Customizable operational cockpit dashboard page (/dashboard) uniting status attention, host trends, server status, and modular widgets.
 * JA: ステータス＆要確認・ホスト推移・サーバー稼働状況・各種運用ウィジェットをユーザー別にカスタマイズできるダッシュボード画面 (/dashboard)。
 */

import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import DashboardEditTray from '@/components/dashboard/DashboardEditTray'
import DashboardHeader from '@/components/dashboard/DashboardHeader'
import DashboardWidgetFrame from '@/components/dashboard/DashboardWidgetFrame'
import ActivityTimelineWidget from '@/components/dashboard/widgets/ActivityTimelineWidget'
import BackupScheduleWidget from '@/components/dashboard/widgets/BackupScheduleWidget'
import KpiHostWidget from '@/components/dashboard/widgets/KpiHostWidget'
import LiveServersWidget from '@/components/dashboard/widgets/LiveServersWidget'
import OnlinePlayersWidget from '@/components/dashboard/widgets/OnlinePlayersWidget'
import PortMapWidget from '@/components/dashboard/widgets/PortMapWidget'
import QuickActionsWidget from '@/components/dashboard/widgets/QuickActionsWidget'
import ServicesHostWidget from '@/components/dashboard/widgets/ServicesHostWidget'
import StorageBreakdownWidget from '@/components/dashboard/widgets/StorageBreakdownWidget'
import TriageWidget from '@/components/dashboard/widgets/TriageWidget'
import { useI18n } from '@/contexts/I18nContext'
import { useDashboard } from '@/hooks/useDashboard'
import { DashboardWidgetId, DashboardWidgetWidth } from '@/types'
import { LayoutGrid, SlidersHorizontal } from 'lucide-react'

/**
 * EN: Render the operational cockpit dashboard with per-user editable widget layout and inline actions.
 * JA: ユーザー別の編集可能ウィジェット配置とインライン運用操作を備えたダッシュボードを描画する。
 */
export default function DashboardPage() {
  const { t } = useI18n()
  const {
    presets,
    overview,
    loading,
    refreshing,
    lastUpdatedAt,
    refreshIntervalSec,
    setRefreshIntervalSec,
    isEditing,
    enabledWidgets,
    hiddenWidgets,
    savingLayout,
    draggedWidgetId,
    dragOverWidgetId,
    busyServerIds,
    busyConfirmIds,
    busyNotifIds,
    refresh,
    startEditing,
    cancelEditing,
    saveLayout,
    toggleWidget,
    toggleWidth,
    movePrev,
    moveNext,
    handleDragStart,
    handleDragOver,
    handleDrop,
    handleDragEnd,
    applyPresetDraft,
    runServerPowerAction,
    decideAutomationConfirmation,
    acknowledgeFailedNotification,
  } = useDashboard({ t })

  const renderWidget = (id: DashboardWidgetId, width: DashboardWidgetWidth) => {
    switch (id) {
      case 'triage':
        return (
          <TriageWidget
            data={overview?.triage}
            busyConfirmIds={busyConfirmIds}
            busyNotifIds={busyNotifIds}
            onDecideConfirmation={(cid, dec) => void decideAutomationConfirmation(cid, dec)}
            onAcknowledgeNotification={(nid) => void acknowledgeFailedNotification(nid)}
          />
        )
      case 'kpi_host':
        return <KpiHostWidget data={overview?.kpi_host} widgetWidth={width} />
      case 'live_servers':
        return (
          <LiveServersWidget
            servers={overview?.live_servers}
            busyServerIds={busyServerIds}
            widgetWidth={width}
            onPowerAction={(sid, action) => void runServerPowerAction(sid, action)}
          />
        )
      case 'online_players':
        return <OnlinePlayersWidget data={overview?.online_players} />
      case 'backup_schedule':
        return <BackupScheduleWidget data={overview?.backup_schedule} />
      case 'activity_timeline':
        return <ActivityTimelineWidget data={overview?.activity_timeline} />
      case 'storage_breakdown':
        return <StorageBreakdownWidget data={overview?.storage_breakdown} />
      case 'services_host':
        return <ServicesHostWidget data={overview?.services_host} />
      case 'port_map':
        return <PortMapWidget ports={overview?.port_map} />
      case 'quick_actions':
        return <QuickActionsWidget />
      default:
        return null
    }
  }

  return (
    <AppLayout requiredPermission="menu.dashboard.read" title={t('dashboard.title')} maxWidth="standard">
      <div className="space-y-5">
        <DashboardHeader
          lastUpdatedAt={lastUpdatedAt}
          refreshing={refreshing}
          refreshIntervalSec={refreshIntervalSec}
          isEditing={isEditing}
          savingLayout={savingLayout}
          presets={presets}
          onRefresh={refresh}
          onChangeRefreshInterval={setRefreshIntervalSec}
          onStartEditing={startEditing}
          onCancelEditing={cancelEditing}
          onSaveLayout={() => void saveLayout()}
          onApplyPreset={applyPresetDraft}
        />

        {isEditing && (
          <DashboardEditTray
            hiddenWidgets={hiddenWidgets}
            disabled={savingLayout}
            onAddWidget={toggleWidget}
          />
        )}

        {loading ? (
          <LoadingSpinner className="py-20" />
        ) : enabledWidgets.length === 0 ? (
          <div className="card-puffy p-14 text-center space-y-4">
            <LayoutGrid size={44} className="mx-auto text-gray-300 dark:text-dream-border" />
            <div className="space-y-1">
              <h3 className="text-lg font-black text-gray-700 dark:text-white">
                {t('dashboard.all_hidden_title')}
              </h3>
              <p className="text-sm text-gray-400">{t('dashboard.all_hidden_hint')}</p>
            </div>
            {!isEditing && (
              <button
                type="button"
                onClick={startEditing}
                className="inline-flex items-center gap-2 px-5 py-2.5 btn-puffy text-gray-700 font-bold text-sm"
              >
                <SlidersHorizontal size={15} /> {t('dashboard.edit_mode')}
              </button>
            )}
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-start">
            {enabledWidgets.map((item, idx) => (
              <DashboardWidgetFrame
                key={item.id}
                item={item}
                index={idx}
                totalEnabled={enabledWidgets.length}
                isEditing={isEditing}
                isDragging={draggedWidgetId === item.id}
                isDragOver={dragOverWidgetId === item.id}
                disabled={savingLayout}
                onMovePrev={movePrev}
                onMoveNext={moveNext}
                onToggleWidth={toggleWidth}
                onHide={toggleWidget}
                onDragStart={handleDragStart}
                onDragOver={handleDragOver}
                onDrop={handleDrop}
                onDragEnd={handleDragEnd}
              >
                {renderWidget(item.id, item.width)}
              </DashboardWidgetFrame>
            ))}
          </div>
        )}
      </div>
    </AppLayout>
  )
}
