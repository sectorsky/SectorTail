'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Provider-specific tunnel setup guidance banner and one-click target port presets for TunnelFormModal.
 * JA: TunnelFormModal 向けのプロバイダ別セットアップ案内バナーおよびターゲット・ポート 1 クリックプリセット。
 */

import { Info, Sparkles } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import type { TunnelProvider } from '@/lib/api/network'

interface TargetPreset {
  id: 'java' | 'bedrock' | 'panel'
  labelKey: string
  targetType: 'server' | 'panel'
  protocol: 'tcp' | 'udp' | 'https'
  port: number
}

const TARGET_PRESETS: readonly TargetPreset[] = [
  { id: 'java', labelKey: 'network.tunnels.preset_java', targetType: 'server', protocol: 'tcp', port: 25565 },
  { id: 'bedrock', labelKey: 'network.tunnels.preset_bedrock', targetType: 'server', protocol: 'udp', port: 19132 },
  { id: 'panel', labelKey: 'network.tunnels.preset_panel', targetType: 'panel', protocol: 'https', port: 11443 },
]

export default function TunnelProviderGuidance({
  provider,
  onApplyPreset,
}: {
  provider: TunnelProvider
  onApplyPreset: (preset: TargetPreset) => void
}) {
  const { t } = useI18n()

  return (
    <div className="space-y-2">
      <div className="flex items-start gap-2 rounded-xl border border-pastel-blue/35 bg-pastel-blue/10 p-2.5 text-[11px] font-semibold leading-relaxed text-gray-700 dark:border-dream-border dark:bg-dream-bg/60 dark:text-gray-200">
        <Info size={14} className="mt-0.5 shrink-0 text-pastel-blue dark:text-dream-neon-blue" />
        <span>{t(`network.tunnels.guide_${provider}`)}</span>
      </div>

      <div className="rounded-xl border border-pastel-pink/30 bg-pastel-pink/5 p-2 dark:border-dream-border dark:bg-dream-bg/40">
        <p className="mb-1 flex items-center gap-1 text-[10.5px] font-black text-gray-600 dark:text-gray-300">
          <Sparkles size={11} className="text-pastel-pink dark:text-dream-neon-pink" />
          <span>{t('network.tunnels.presets_title')}</span>
        </p>
        <div className="flex flex-wrap gap-1.5">
          {TARGET_PRESETS.map((preset) => (
            <button
              key={preset.id}
              type="button"
              onClick={() => onApplyPreset(preset)}
              className="rounded-xl border border-pastel-blue/40 bg-white px-2 py-1 text-[10.5px] font-bold text-gray-700 hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
            >
              {t(preset.labelKey)}
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}
