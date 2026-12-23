'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server historical log archive (.log.gz / latest.log) and crash report inspection page (/servers/[id]/logs).
 * JA: サーバー過去ログアーカイブ（.log.gz / latest.log 等）およびクラッシュレポート確認画面 (/servers/[id]/logs)。
 */

import Link from 'next/link'
import { useParams, useSearchParams } from 'next/navigation'
import { FileText, Terminal } from 'lucide-react'

import BackButton from '@/components/BackButton'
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
      <div className="space-y-3 lg:flex lg:h-[calc(100vh-8.5rem)] lg:flex-col lg:space-y-3">
        <div className="flex shrink-0 flex-wrap items-center justify-between gap-2.5">
          <div className="flex flex-wrap items-center gap-2.5">
            <BackButton serverId={serverId} />
            <FileText size={20} className="text-blue-400" />
            <h2 className="font-black text-gray-800 dark:text-white">{t('server_logs.title')}</h2>
            <span className="hidden text-xs font-semibold text-gray-500 dark:text-gray-400 sm:inline">
              {t('server_logs.subtitle')}
            </span>
          </div>
          <Link
            href={`/servers/${serverId}/console`}
            className="flex items-center gap-1.5 rounded-2xl border border-pastel-blue/50 bg-white px-3.5 py-2 text-xs font-bold text-gray-700 shadow-btn transition-all hover:-translate-y-0.5 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
          >
            <Terminal size={14} className="text-blue-400" />
            <span>{t('server_logs.go_to_live_console')}</span>
          </Link>
        </div>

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
