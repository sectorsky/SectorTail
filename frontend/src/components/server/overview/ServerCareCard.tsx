'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shows what SectorTail looks after on this server, whichever screen it was set up on, and turns on what is not.
 * JA: このサーバーで SectorTail に任せていることを、どの画面で設定したかにかかわらず表示し、まだのものを始められる。
 */
import { useState } from 'react'
import Link from 'next/link'
import { ArchiveRestore, CheckCircle2, CircleDashed, HeartHandshake, RotateCcw } from 'lucide-react'
import toast from 'react-hot-toast'
import AutoBackupDialog from '@/components/server/care/AutoBackupDialog'
import SectionCard from '@/components/ui/SectionCard'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useAutoBackups } from '@/hooks/useAutoBackups'
import { serverApi } from '@/lib/api'
import { PERM } from '@/lib/permissions'
import { extractErrorMessage } from '@/lib/utils'
import type { MinecraftServer } from '@/types'

interface ServerCareCardProps {
  server: MinecraftServer
  /** EN: Formatted time of the newest backup, or empty. JA: 最新のバックアップの日時。なければ空文字。 */
  lastBackup: string
  onServerChanged: () => void
}

const BUTTON = 'btn-plain inline-flex min-h-11 shrink-0 items-center px-4 text-sm'

export default function ServerCareCard({ server, lastBackup, onServerChanged }: ServerCareCardProps) {
  const { t } = useI18n()
  const { hasServerPermission } = useAuth()
  const can = (permission: string) => hasServerPermission(permission, server.id)
  const { automations: backups, canSetUp, reload } = useAutoBackups(server.id)
  const [asking, setAsking] = useState(false)
  const [saving, setSaving] = useState(false)

  const setAutoRestart = async (enabled: boolean) => {
    setSaving(true)
    try {
      await serverApi.update(server.id, { auto_restart_on_crash: enabled, auto_restart: enabled })
      toast.success(t(enabled ? 'care.restart_enabled' : 'care.restart_disabled'))
      onServerChanged()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setSaving(false)
    }
  }

  const restarting = Boolean(server.auto_restart_on_crash)
  const backingUp = Boolean(backups?.length)
  const rows = [
    {
      key: 'restart',
      icon: RotateCcw,
      on: restarting,
      title: t('care.restart_title'),
      detail: t(restarting ? 'care.restart_on' : 'care.restart_off'),
      action: can(PERM.SERVER_SETTINGS_WRITE) && (
        <button type="button" disabled={saving} onClick={() => void setAutoRestart(!restarting)} className={BUTTON}>{t(restarting ? 'care.turn_off' : 'care.turn_on')}</button>
      ),
    },
    ...(backups === null ? [] : [{
      key: 'backup',
      icon: ArchiveRestore,
      on: backingUp,
      title: t('care.backup_title'),
      detail: [
        backingUp ? backups.map((item) => item.name).join(t('ui.list_separator')) : t('care.backup_off'),
        lastBackup ? t('care.last_backup', { time: lastBackup }) : t('care.no_backup_yet'),
      ].join(' / '),
      action: backingUp
        ? <Link href={`/servers/${encodeURIComponent(server.id)}/automation`} className={BUTTON}>{t('care.change')}</Link>
        : canSetUp && <button type="button" onClick={() => setAsking(true)} className={BUTTON}>{t('care.turn_on')}</button>,
    }]),
  ]

  return (
    <SectionCard title={t('care.title')} icon={HeartHandshake} description={t('care.desc')}>
      <ul className="space-y-2.5">
        {rows.map(({ key, icon: Icon, on, title, detail, action }) => (
          <li key={key} className="flex flex-wrap items-center gap-3 rounded-3xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
            <Icon size={20} aria-hidden="true" className="shrink-0 text-blue-600 dark:text-dream-neon-blue" />
            <div className="min-w-0 flex-1 basis-48">
              <p className="flex flex-wrap items-center gap-x-2 text-base font-extrabold text-gray-800 dark:text-white">
                {title}
                <span className={`inline-flex items-center gap-1 text-sm ${on ? 'text-emerald-700 dark:text-dream-neon-green' : 'text-gray-500 dark:text-gray-300'}`}>
                  {on ? <CheckCircle2 size={15} aria-hidden="true" /> : <CircleDashed size={15} aria-hidden="true" />}
                  {t(on ? 'care.on' : 'care.off')}
                </span>
              </p>
              <p className="mt-0.5 text-sm text-gray-600 dark:text-gray-300">{detail}</p>
            </div>
            {action}
          </li>
        ))}
      </ul>
      {asking && <AutoBackupDialog serverId={server.id} serverType={server.server_type} onClose={() => setAsking(false)} onDone={() => void reload()} />}
    </SectionCard>
  )
}
