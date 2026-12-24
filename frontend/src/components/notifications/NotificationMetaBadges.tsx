// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Icon tile that tells a notification's kind by its shape and its outcome by its color.
 * JA: 通知の種類を形で、結果を色で示すアイコン。
 */
import { AlertCircle, Archive, ArchiveRestore, Bell, BellRing, Boxes, FileText, Globe, Loader2, PackageOpen, RefreshCw, Server, ShieldAlert, Zap, type LucideIcon } from 'lucide-react'
import { cn } from '@/lib/utils'
import { getNotificationTone } from './notificationHelpers'

const TYPE_ICONS: Record<string, LucideIcon> = {
  backup: Archive,
  restore: ArchiveRestore,
  automation: Zap,
  automation_skipped: Zap,
  automation_confirmation: Zap,
  automation_message: Zap,
  server: Server,
  server_auto_start: Server,
  server_group: Boxes,
  server_crash: AlertCircle,
  world_reset: Globe,
  file: FileText,
  transfer: FileText,
  security: ShieldAlert,
  alert: BellRing,
  import: PackageOpen,
  system_update: RefreshCw,
  system_rollback: RefreshCw,
}

const TONE_CLASSES = {
  running: 'bg-pastel-blue/40 text-blue-700 dark:bg-blue-900/40 dark:text-dream-neon-blue',
  good: 'bg-green-100 text-green-700 dark:bg-green-900/40 dark:text-green-300',
  warning: 'bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-dream-neon-yellow',
  bad: 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300',
  quiet: 'bg-panel text-gray-600 dark:text-gray-300',
} as const

export function NotificationTypeIcon({ notif, rest }: { notif: { type: string; status: string }; rest: Record<string, any> }) {
  const tone = getNotificationTone(notif, rest)
  const Icon = tone === 'running' ? Loader2 : TYPE_ICONS[notif.type] ?? Bell
  return (
    <span aria-hidden="true" className={cn('flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl', TONE_CLASSES[tone])}>
      <Icon size={19} className={tone === 'running' ? 'animate-spin' : undefined} />
    </span>
  )
}
