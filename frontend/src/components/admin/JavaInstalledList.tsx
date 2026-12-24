'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Java versions on this machine, with the servers that use each of them.
 * JA: この端末に入っている Java と、それぞれを使っているサーバーの一覧。
 */
import Link from 'next/link'
import { RefreshCw, Trash2 } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import type { JavaRuntime } from '@/hooks/useJavaManager'

interface JavaInstalledListProps {
  javas: JavaRuntime[]
  loading: boolean
  platform: string
  deletingVersion: string | null
  onRequestDelete: (item: JavaRuntime) => void
}

export default function JavaInstalledList({ javas, loading, platform, deletingVersion, onRequestDelete }: JavaInstalledListProps) {
  const { t } = useI18n()
  if (loading) return <LoadingSpinner size="sm" className="py-6" />
  if (javas.length === 0) return <p className="text-sm font-semibold text-gray-700 dark:text-gray-200">{t('java.installed.empty')}</p>

  return (
    <ul className="space-y-2.5">
      {javas.map((item, index) => {
        const count = item.server_count ?? 0
        const deleting = deletingVersion !== null && deletingVersion === item.version
        return (
          <li key={`${item.version ?? 'java'}-${index}`} className="space-y-3 rounded-2xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0 flex-1 basis-56">
                <p className="text-base font-extrabold text-gray-800 dark:text-white">Java {item.major ?? item.version ?? t('common.unknown')}</p>
                <p className="text-sm text-gray-600 dark:text-gray-300">{[item.version, item.vendor, item.arch, platform].filter(Boolean).join(' / ')}</p>
                {item.path && <p className="mt-1 break-all font-mono text-xs text-gray-600 dark:text-gray-300">{item.path}</p>}
              </div>
              <button
                type="button"
                onClick={() => onRequestDelete(item)}
                disabled={deleting || count > 0}
                className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm text-red-700 disabled:opacity-50 dark:text-red-300"
              >
                {deleting ? <RefreshCw size={16} aria-hidden="true" className="animate-spin" /> : <Trash2 size={16} aria-hidden="true" />}
                {t('java.action.delete')}
              </button>
            </div>
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
              <span className="font-bold text-gray-700 dark:text-gray-200">{count > 0 ? t('java.used_by', { count }) : t('java.unused')}</span>
              {(item.servers ?? []).map((server) => (
                <Link key={server.id} href={`/servers/${server.id}/settings?tab=runtime`} className="inline-flex min-h-9 items-center font-bold text-blue-600 underline-offset-4 hover:underline dark:text-dream-neon-blue">
                  {server.name}
                </Link>
              ))}
            </div>
          </li>
        )
      })}
    </ul>
  )
}
