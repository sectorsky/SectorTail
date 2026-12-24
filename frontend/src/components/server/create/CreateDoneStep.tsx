'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shown once a server has been created: whether its files are still downloading, and where to go next.
 * JA: サーバーの作成後に表示する画面。ファイルのダウンロード状況と、次に開く画面を示す。
 */
import { useEffect, useState } from 'react'
import { CheckCircle2, CircleAlert } from 'lucide-react'
import type { CreatedServer } from '@/components/server/useCreateServerForm'
import CastImage from '@/components/ui/CastImage'
import { useI18n } from '@/contexts/I18nContext'
import { useTaskPoller } from '@/hooks/useTaskPoller'
import { serverApi } from '@/lib/api'

const READY_CHECK_MS = 2000

export default function CreateDoneStep({ server }: { server: CreatedServer }) {
  const { t } = useI18n()
  const { tasks } = useTaskPoller()
  const [ready, setReady] = useState(false)
  const task = tasks.find((item) => item.server_id === server.id && ['download', 'install'].includes(item.type))
  const failed = !ready && task?.status === 'error'

  useEffect(() => {
    if (ready) return
    const check = () => serverApi.get(server.id).then(({ data }) => setReady(Boolean(data.jar_ready))).catch(() => undefined)
    void check()
    const timer = window.setInterval(() => void check(), READY_CHECK_MS)
    return () => window.clearInterval(timer)
  }, [ready, server.id])

  return (
    <div className="flex flex-col items-center gap-4 pb-2 text-center">
      <CastImage pose="finale" className="w-full max-w-md" />
      <div aria-live="polite" className="w-full max-w-md space-y-3">
        {ready ? (
          <p className="flex items-center justify-center gap-2 text-base font-bold text-emerald-700 dark:text-dream-neon-green">
            <CheckCircle2 size={20} aria-hidden="true" /> {t('servers.create.done_hint')}
          </p>
        ) : failed ? (
          <p className="flex items-center justify-center gap-2 text-base font-bold text-red-600 dark:text-red-300">
            <CircleAlert size={20} aria-hidden="true" /> {t('servers.create.download_failed')}
          </p>
        ) : (
          <>
            <p className="text-base font-bold text-gray-700 dark:text-gray-100">{t('servers.create.downloading')}</p>
            <div className="h-3 overflow-hidden rounded-full bg-pastel-blue/30 dark:bg-dream-border">
              <div className="h-full rounded-full bg-gradient-to-r from-pastel-blue to-pastel-pink transition-[width] duration-500" style={{ width: `${Math.max(4, Math.min(100, task?.progress ?? 0))}%` }} />
            </div>
          </>
        )}
        {!server.backupReady && (
          <p role="alert" className="rounded-2xl bg-amber-50 px-4 py-3 text-left text-sm font-semibold text-amber-800 dark:bg-amber-900/20 dark:text-amber-200">{t('care.backup_setup_failed')}</p>
        )}
      </div>
    </div>
  )
}
