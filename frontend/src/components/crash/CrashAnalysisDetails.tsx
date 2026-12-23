'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Presentational view of one crash analysis: probable cause, advice, suspected mods, and supporting log lines.
 * JA: 1 件のクラッシュ解析結果（推定原因、対処、候補の Mod、根拠の行）を表示するコンポーネント。
 */

import { useI18n } from '@/contexts/I18nContext'
import { cn } from '@/lib/utils'
import type { CrashAnalysis, CrashSuspect } from '@/types'

const CONFIDENCE_CLS: Record<CrashSuspect['confidence'], string> = {
  high: 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300',
  medium: 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-200',
  low: 'bg-gray-100 text-gray-600 dark:bg-dream-bg dark:text-gray-300',
}

function javaVersionText(params: CrashAnalysis['params'], t: ReturnType<typeof useI18n>['t']): string {
  if (params.required_java == null) return ''
  return params.current_java == null
    ? t('crash.java_required', { required: params.required_java })
    : t('crash.java_versions', { required: params.required_java, current: params.current_java })
}

export default function CrashAnalysisDetails({ analysis }: { analysis: CrashAnalysis }) {
  const { t } = useI18n()
  const { category, params, suspects, evidence } = analysis
  const javaText = javaVersionText(params, t)

  return (
    <div className="space-y-3 text-sm">
      <div>
        <p className="text-xs font-bold text-gray-500 dark:text-gray-400">{t('crash.probable_cause')}</p>
        <p className="font-black text-gray-800 dark:text-white">{t(`crash.category.${category}`)}</p>
        {javaText && <p className="font-bold text-gray-700 dark:text-gray-200">{javaText}</p>}
        <p className="mt-0.5 text-gray-600 dark:text-gray-300">{t(`crash.advice.${category}`)}</p>
        {params.exception && (
          <p className="mt-1 break-all text-xs text-gray-500 dark:text-gray-400">
            {t('crash.detected_exception')}: <code>{params.exception}</code>
          </p>
        )}
      </div>

      {suspects.length > 0 && (
        <div>
          <p className="text-xs font-bold text-gray-500 dark:text-gray-400">{t('crash.suspects')}</p>
          <ul className="mt-1 space-y-1.5">
            {suspects.map((item) => (
              <li
                key={item.file || item.id || item.name}
                className="rounded-2xl border border-pastel-blue/30 bg-white/70 px-3 py-2 shadow-xs dark:border-dream-border dark:bg-dream-bg/60"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="break-all font-bold text-gray-800 dark:text-white">
                    {item.name} {item.version}
                  </span>
                  <span className={cn('rounded-full px-2 py-0.5 text-[11px] font-black', CONFIDENCE_CLS[item.confidence])}>
                    {t(`crash.confidence.${item.confidence}`)}
                  </span>
                  {item.file && (
                    <span className="break-all text-xs text-gray-500 dark:text-gray-400">{item.file}</span>
                  )}
                </div>
                <code className="mt-1 block break-all text-[11px] text-gray-500 dark:text-gray-400">{item.evidence}</code>
              </li>
            ))}
          </ul>
          <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">{t('crash.suspects_note')}</p>
        </div>
      )}

      {evidence.length > 0 && (
        <div>
          <p className="text-xs font-bold text-gray-500 dark:text-gray-400">{t('crash.evidence')}</p>
          <div className="mt-1 space-y-0.5 rounded-2xl bg-white/70 px-3 py-2 font-mono text-[11px] text-gray-600 shadow-inner dark:bg-dream-bg/60 dark:text-gray-300">
            {evidence.map((line) => (
              <p key={line} className="break-all">{line}</p>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
