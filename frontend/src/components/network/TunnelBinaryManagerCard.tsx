'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Programs that run the tunnels, with where each one was found and how to install or update it.
 * JA: トンネルを動かすプログラムの一覧。どこで見つかったかと、導入・更新の操作を示す。
 */
import { Download, ExternalLink, RefreshCw } from 'lucide-react'
import AdvancedSection from '@/components/ui/AdvancedSection'
import { useI18n } from '@/contexts/I18nContext'
import type { TunnelBinaryStatus, TunnelProvider } from '@/lib/api/network'

interface TunnelBinaryManagerCardProps {
  programs: TunnelBinaryStatus[]
  installing: TunnelProvider | null
  onInstall: (provider: TunnelProvider) => void
  onRefresh: () => void
}

export default function TunnelBinaryManagerCard({ programs, installing, onInstall, onRefresh }: TunnelBinaryManagerCardProps) {
  const { t } = useI18n()
  return (
    <AdvancedSection title={t('network.tunnels.binaries_title')} contents={programs.map((item) => item.provider)}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="min-w-0 flex-1 basis-60 text-sm text-gray-600 dark:text-gray-300">{t('network.tunnels.binaries_desc')}</p>
        <button type="button" onClick={onRefresh} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
          <RefreshCw size={16} aria-hidden="true" /> {t('common.refresh')}
        </button>
      </div>
      <ul className="space-y-2.5">
        {programs.map((item) => (
          <li key={item.provider} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-white p-4 dark:bg-dream-surface/60">
            <div className="min-w-0 flex-1 basis-56">
              <p className="text-base font-extrabold text-gray-800 dark:text-white">{item.provider}</p>
              <p className="text-sm text-gray-600 dark:text-gray-300">{t(`network.tunnels.source_${item.source}`)}</p>
              {item.path && <p className="break-all font-mono text-xs text-gray-600 dark:text-gray-300">{item.path}</p>}
              {item.platform_note && <p className="text-sm font-bold text-amber-800 dark:text-amber-200">{t(item.platform_note)}</p>}
            </div>
            <div className="flex flex-wrap items-center gap-3">
              {/^https?:\/\//i.test(item.official_url) && (
                <a href={item.official_url} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center gap-1.5 text-sm font-bold text-blue-600 underline-offset-4 hover:underline dark:text-dream-neon-blue">
                  {t('network.tunnels.official_docs')} <ExternalLink size={16} aria-hidden="true" />
                </a>
              )}
              {item.installable && item.source !== 'system_path' && (
                <button type="button" disabled={installing !== null} onClick={() => onInstall(item.provider)} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
                  {installing === item.provider ? <RefreshCw size={16} aria-hidden="true" className="animate-spin" /> : <Download size={16} aria-hidden="true" />}
                  {t(item.installed ? 'network.tunnels.reinstall_binary' : 'network.tunnels.install_binary')}
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>
    </AdvancedSection>
  )
}
