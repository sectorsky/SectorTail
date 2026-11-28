'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Progressive disclosure accordion wrapping advanced JVM heap, GC pause, and world chunk telemetry.
 * JA: JVM ヒープ・GC・ワールドチャンクなどの詳細テレメトリを既定で折りたたみ表示するアコーディオン。
 */
import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { ChevronDown, Cpu } from 'lucide-react'
import JvmWorldPanel from '@/components/metrics/JvmWorldPanel'
import type { Metric, MetricsCapabilities } from '@/types'

interface AdvancedTelemetryAccordionProps {
  metrics: (Metric & { time?: string })[]
  caps: MetricsCapabilities | null
  t: (key: string, params?: Record<string, string | number>) => string
}

/**
 * EN: Keeps overview uncluttered for beginners while allowing advanced operators one-click access to JVM metrics.
 * JA: 通常画面の視覚密度を保ちつつ、上級者が 1 クリックで詳細メトリクスを展開できるアコーディオン。
 */
export default function AdvancedTelemetryAccordion({
  metrics,
  caps,
  t,
}: AdvancedTelemetryAccordionProps) {
  const [expanded, setExpanded] = useState(false)

  return (
    <div className="space-y-3">
      <button
        type="button"
        onClick={() => setExpanded(prev => !prev)}
        aria-expanded={expanded}
        className="card-puffy w-full flex items-center justify-between gap-3 px-5 py-3.5 text-left transition-colors hover:bg-pastel-blue/10 dark:hover:bg-dream-surface"
      >
        <div className="flex items-center gap-2.5 min-w-0">
          <Cpu size={17} className="text-blue-500 dark:text-dream-neon-blue flex-shrink-0" />
          <div className="min-w-0">
            <p className="text-sm font-black text-gray-800 dark:text-white truncate">
              {t('server_detail.advanced_telemetry_title')}
            </p>
            <p className="text-[11px] font-semibold text-gray-400 truncate">
              {t('server_detail.advanced_telemetry_desc')}
            </p>
          </div>
        </div>
        <ChevronDown
          size={16}
          className={`text-gray-400 flex-shrink-0 transition-transform duration-200 ${expanded ? 'rotate-180' : ''}`}
        />
      </button>

      <AnimatePresence initial={false}>
        {expanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="overflow-hidden"
          >
            <JvmWorldPanel data={metrics} caps={caps} t={t} height={180} />
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
