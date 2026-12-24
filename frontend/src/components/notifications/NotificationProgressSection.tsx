// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Progress of a job that is still running: the whole job, and the step it is on when the backend reports one.
 * JA: 実行中の作業の進み具合。作業全体と、分かる場合は現在の手順を表示する。
 */
import { formatNotificationEta, type SubProgressShape } from './notificationHelpers'

const clamp = (value: number) => Math.max(0, Math.min(100, Math.round(value)))

function Bar({ value, tone, label }: { value: number; tone: string; label: string }) {
  return (
    <div role="progressbar" aria-label={label} aria-valuenow={value} aria-valuemin={0} aria-valuemax={100} className="h-2 w-full overflow-hidden rounded-full bg-pastel-blue/25 dark:bg-dream-bg">
      <div className={`h-full rounded-full bg-gradient-to-r transition-[width] duration-300 ${tone}`} style={{ width: `${value}%` }} />
    </div>
  )
}

interface NotificationProgressSectionProps {
  progress: number
  cancelling: boolean
  sub: SubProgressShape
  t: (k: string, p?: any) => string
}

export default function NotificationProgressSection({ progress, cancelling, sub, t }: NotificationProgressSectionProps) {
  const total = clamp(progress)
  const hasSub = typeof sub.sub_progress === 'number'
  const subValue = clamp(sub.sub_progress ?? 0)
  const stepLabel = sub.sub_label_key ? t(sub.sub_label_key, sub.sub_label_params || {}) || sub.sub_label_key : t('notifications.current_task')
  const eta = hasSub && typeof sub.sub_eta_seconds === 'number' ? formatNotificationEta(sub.sub_eta_seconds, t) : ''
  const showCount = typeof sub.task_index === 'number' && typeof sub.task_total === 'number' && sub.task_total > 0

  return (
    <div className="space-y-2.5">
      <div className="space-y-1">
        <p className="flex justify-between gap-3 text-xs font-bold text-gray-600 dark:text-gray-300">
          <span>
            {t('notifications.overall_progress')}
            {showCount && ` (${t('notifications.task_count', { current: sub.task_index, total: sub.task_total })})`}
          </span>
          <span className="tabular-nums">{total}%</span>
        </p>
        <Bar value={total} label={t('notifications.overall_progress')} tone={cancelling ? 'from-amber-300 to-amber-400' : 'from-pastel-blue to-pastel-pink'} />
      </div>
      {hasSub && (
        <div className="space-y-1">
          <p className="flex justify-between gap-3 text-xs text-gray-600 dark:text-gray-300">
            <span className="min-w-0 truncate">{stepLabel}</span>
            <span className="shrink-0 tabular-nums">{eta ? `${t('notifications.eta_label')} ${eta} ・ ` : ''}{subValue}%</span>
          </p>
          <Bar value={subValue} label={stepLabel} tone="from-pastel-pink to-pastel-blue" />
        </div>
      )}
    </div>
  )
}
