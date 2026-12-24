'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Collapsible analysis panel shown above the log viewer while a crash report or JVM error log is selected.
 * JA: クラッシュレポートまたは JVM エラーログの選択中に、ログ表示の上へ解析結果を示す折りたたみパネル。
 */

import { useEffect, useState } from 'react'
import { Stethoscope } from 'lucide-react'

import CrashAnalysisDetails from '@/components/crash/CrashAnalysisDetails'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { logger } from '@/lib/logger'
import type { CrashAnalysis } from '@/types'

function isCrashLog(logId: string): boolean {
  return logId.startsWith('crash-reports/') || logId.startsWith('hs_err_pid')
}

type AnalysisState = { logId: string; analysis: CrashAnalysis | null; failed: boolean }

export default function LogCrashAnalysisPanel({ serverId, logId }: { serverId: string; logId: string }) {
  const { t } = useI18n()
  const [state, setState] = useState<AnalysisState | null>(null)
  const enabled = isCrashLog(logId)

  useEffect(() => {
    if (!enabled) return
    let active = true
    serverApi
      .analyzeLog(serverId, logId)
      .then((res) => {
        if (active) setState({ logId, analysis: res.data, failed: false })
      })
      .catch((err: unknown) => {
        logger.warn('[server_logs] crash analysis failed', err)
        if (active) setState({ logId, analysis: null, failed: true })
      })
    return () => {
      active = false
    }
  }, [enabled, logId, serverId])

  if (!enabled) return null
  // EN: Ignore a result that belongs to the previously selected file while the next one is loading.
  // JA: 次のファイルを読み込んでいる間は、直前に選択していたファイルの結果を表示しない。
  const current = state?.logId === logId ? state : null

  return (
    <details open className="card-puffy max-h-72 shrink-0 overflow-y-auto p-4">
      <summary className="flex cursor-pointer items-center gap-2 text-sm font-extrabold text-gray-800 dark:text-white">
        <Stethoscope size={16} className="text-blue-500 dark:text-blue-400" />
        {t('crash.analysis_title')}
      </summary>
      <div className="mt-3">
        {current?.analysis ? (
          <CrashAnalysisDetails analysis={current.analysis} />
        ) : (
          <p className="text-sm text-gray-500 dark:text-gray-400">
            {t(current?.failed ? 'crash.analysis_error' : 'crash.analyzing')}
          </p>
        )}
      </div>
    </details>
  )
}
