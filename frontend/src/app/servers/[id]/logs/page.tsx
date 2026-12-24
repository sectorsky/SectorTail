'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server historical log archive (.log.gz / latest.log) and crash report inspection page (/servers/[id]/logs).
 * JA: サーバー過去ログアーカイブ（.log.gz / latest.log 等）およびクラッシュレポート確認画面 (/servers/[id]/logs)。
 */

import { useParams, useSearchParams } from 'next/navigation'

import ConsoleTabs from '@/components/console/ConsoleTabs'
import AppLayout from '@/components/layout/AppLayout'
import LogCrashAnalysisPanel from '@/components/logs/LogCrashAnalysisPanel'
import ServerLogsToolbar from '@/components/logs/ServerLogsToolbar'
import ServerLogViewerPanel from '@/components/logs/ServerLogViewerPanel'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { useServerLogs } from '@/hooks/useServerLogs'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'
import { langToBcp47 } from '@/lib/utils'

/**
 * EN: Server logs and crash reports viewer page component.
 * JA: サーバー過去ログ・クラッシュレポート閲覧ページコンポーネント。
 */
export default function ServerLogsPage() {
  const params = useParams()
  const serverId = params.id as string
  const requestedLogId = useSearchParams().get('log') ?? ''
  const { t, lang } = useI18n()
  const locale = langToBcp47(lang)
  const { timezone } = useAppSettings()
  const { title: pageTitle } = useServerPageTitle(serverId, 'server_logs.title')

  const {
    activeFiles,
    archiveFiles,
    crashReportFiles,
    selectedLogId,
    setSelectedLogId,
    logData,
    loadingFiles,
    loadingContent,
    downloading,
    levelFilter,
    setLevelFilter,
    levelCounts,
    searchQuery,
    setSearchQuery,
    caseSensitive,
    setCaseSensitive,
    useRegex,
    setUseRegex,
    regexError,
    searchRegex,
    viewMode,
    setViewMode,
    wordWrap,
    setWordWrap,
    maskIp,
    setMaskIp,
    tailLines,
    setTailLines,
    displayedLines,
    matchedLineNumbers,
    activeMatchIndex,
    activeMatchLineNumber,
    scrollRequestSeq,
    nextMatch,
    prevMatch,
    refreshCurrent,
    openLatestCrashReport,
    copyVisibleLogs,
    handleDownload,
  } = useServerLogs({ serverId, t, requestedLogId })

  return (
    <AppLayout requiredPermission="server.console.read" title={pageTitle} maxWidth="wide">
      <div className="space-y-3 lg:flex lg:h-[calc(100vh-var(--shell-offset))] lg:flex-col lg:space-y-3">
        <div className="flex shrink-0"><ConsoleTabs serverId={serverId} active="logs" /></div>

        <ServerLogsToolbar
          t={t}
          locale={locale}
          timezone={timezone}
          activeFiles={activeFiles}
          archiveFiles={archiveFiles}
          crashReportFiles={crashReportFiles}
          selectedLogId={selectedLogId}
          onSelectLogId={setSelectedLogId}
          loadingFiles={loadingFiles}
          loadingContent={loadingContent}
          downloading={downloading}
          onRefresh={() => void refreshCurrent()}
          onOpenLatestCrashReport={openLatestCrashReport}
          levelFilter={levelFilter}
          onChangeLevelFilter={setLevelFilter}
          levelCounts={levelCounts}
          searchQuery={searchQuery}
          onChangeSearchQuery={setSearchQuery}
          caseSensitive={caseSensitive}
          onToggleCaseSensitive={() => setCaseSensitive((v) => !v)}
          useRegex={useRegex}
          onToggleUseRegex={() => setUseRegex((v) => !v)}
          regexError={regexError}
          matchCount={matchedLineNumbers.length}
          activeMatchIndex={activeMatchIndex}
          onPrevMatch={prevMatch}
          onNextMatch={nextMatch}
          viewMode={viewMode}
          onChangeViewMode={setViewMode}
          wordWrap={wordWrap}
          onToggleWordWrap={() => setWordWrap((v) => !v)}
          maskIp={maskIp}
          onToggleMaskIp={() => setMaskIp((v) => !v)}
          tailLines={tailLines}
          onChangeTailLines={setTailLines}
          onCopyLogs={() => void copyVisibleLogs()}
          onDownloadLog={(decompress) => void handleDownload(decompress ?? true)}
          hasLines={displayedLines.length > 0}
        />

        <LogCrashAnalysisPanel serverId={serverId} logId={selectedLogId} />

        <ServerLogViewerPanel
          t={t}
          logData={logData}
          loading={loadingFiles || loadingContent}
          downloading={downloading}
          displayedLines={displayedLines}
          matchedLineNumbers={matchedLineNumbers}
          activeMatchLineNumber={activeMatchLineNumber}
          scrollRequestSeq={scrollRequestSeq}
          searchRegex={searchRegex}
          levelFilter={levelFilter}
          viewMode={viewMode}
          wordWrap={wordWrap}
          maskIp={maskIp}
          onDownloadLog={() => void handleDownload(true)}
        />
      </div>
    </AppLayout>
  )
}
