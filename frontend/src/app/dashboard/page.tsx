'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Home screen (/dashboard): whether anything needs attention, the servers, what happened while away, and what to
 *     do next. Each account can rearrange it and add further widgets.
 * JA: ホーム画面 (/dashboard)。確認が必要なこと、サーバー、留守のあいだの記録、次にすることを順に示す。
 *     配置の変更やウィジェットの追加は、アカウントごとにできる。
 */

import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import DashboardEditTray from '@/components/dashboard/DashboardEditTray'
import DashboardHeader from '@/components/dashboard/DashboardHeader'
import ActivityTimelineWidget from '@/components/dashboard/widgets/ActivityTimelineWidget'
import AwayDigestWidget from '@/components/dashboard/widgets/AwayDigestWidget'
import BackupScheduleWidget from '@/components/dashboard/widgets/BackupScheduleWidget'
import KpiHostWidget from '@/components/dashboard/widgets/KpiHostWidget'
import LiveServersWidget from '@/components/dashboard/widgets/LiveServersWidget'
import NextStepsWidget from '@/components/dashboard/widgets/NextStepsWidget'
import OnlinePlayersWidget from '@/components/dashboard/widgets/OnlinePlayersWidget'
import PortMapWidget from '@/components/dashboard/widgets/PortMapWidget'
import QuickActionsWidget from '@/components/dashboard/widgets/QuickActionsWidget'
import ServicesHostWidget from '@/components/dashboard/widgets/ServicesHostWidget'
import StorageBreakdownWidget from '@/components/dashboard/widgets/StorageBreakdownWidget'
import TriageWidget from '@/components/dashboard/widgets/TriageWidget'
import { ArrangeActions } from '@/components/ui/ArrangeBar'
import ArrangeFrame, { arrangeCell } from '@/components/ui/ArrangeFrame'
import { useI18n } from '@/contexts/I18nContext'
import { useDashboard } from '@/hooks/useDashboard'
import { DashboardWidgetId, DashboardWidgetWidth } from '@/types'
import { EyeOff, LayoutGrid, SlidersHorizontal } from 'lucide-react'

function Home() {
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
      case 'away_digest':
        return <AwayDigestWidget data={overview?.away_digest} />
      case 'next_steps':
        return <NextStepsWidget steps={overview?.next_steps} />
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
    <div className="space-y-5">
      <DashboardHeader
        servers={overview?.live_servers}
        lastUpdatedAt={lastUpdatedAt}
        refreshing={refreshing}
        refreshIntervalSec={refreshIntervalSec}
        isEditing={isEditing}
        savingLayout={savingLayout}
        presets={presets}
        onRefresh={refresh}
        onChangeRefreshInterval={setRefreshIntervalSec}
        onStartEditing={startEditing}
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
            <h3 className="text-lg font-extrabold text-gray-700 dark:text-white">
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
            isEditing ? (
              <ArrangeFrame
                key={item.id}
                id={item.id}
                name={t(`dashboard.widget_${item.id}`)}
                index={idx}
                count={enabledWidgets.length}
                wide={item.width === 'full'}
                dragging={draggedWidgetId === item.id}
                over={dragOverWidgetId === item.id}
                disabled={savingLayout}
                onMove={(delta) => (delta < 0 ? movePrev(item.id) : moveNext(item.id))}
                onToggleWidth={() => toggleWidth(item.id)}
                exit={{ label: t('dashboard.hide_widget'), icon: EyeOff, onSelect: () => toggleWidget(item.id) }}
                onDragStart={() => handleDragStart(item.id)}
                onDragOver={() => handleDragOver(item.id)}
                onDrop={() => handleDrop(item.id)}
                onDragEnd={handleDragEnd}
              >
                {renderWidget(item.id, item.width)}
              </ArrangeFrame>
            ) : (
              <div key={item.id} className={arrangeCell(item.width === 'full')}>{renderWidget(item.id, item.width)}</div>
            )
          ))}
        </div>
      )}
      {isEditing && <ArrangeActions saving={savingLayout} onCancel={cancelEditing} onSave={() => void saveLayout()} />}
    </div>
  )
}

export default function DashboardPage() {
  const { t } = useI18n()
  return (
    <AppLayout requiredPermission="menu.dashboard.read" title={t('dashboard.title')} maxWidth="standard">
      <Home />
    </AppLayout>
  )
}
