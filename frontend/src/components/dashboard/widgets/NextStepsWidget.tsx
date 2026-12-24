'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Suggests what to do next, one press away. A suggestion that does not suit the user can be put away for good.
 * JA: 次にするとよいことを、1 回押すだけで始められる形で勧める。合わない提案は、以後表示しないようにできる。
 */
import Link from 'next/link'
import { ArchiveRestore, ChevronRight, ListChecks, Play, Plus, Share2, X } from 'lucide-react'
import CastImage from '@/components/ui/CastImage'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { useUiPreferences } from '@/hooks/useUiPreferences'
import type { DashboardNextStep } from '@/types'

const STEPS = {
  create_server: { icon: Plus, href: () => '/servers?openCreate=1' },
  start_server: { icon: Play, href: (id: string) => `/servers/${id}` },
  auto_backup: { icon: ArchiveRestore, href: (id: string) => `/servers/${id}` },
  invite_friends: { icon: Share2, href: (id: string) => `/servers/${id}` },
} as const

/** EN: Suggestions about friends apply to every server at once. JA: 友達を呼ぶ提案は、全サーバーをまとめて 1 件として扱う。 */
export function stepId(step: DashboardNextStep): string {
  return `next.${step.kind}${step.server_id && step.kind !== 'invite_friends' ? `.${step.server_id}` : ''}`
}

export default function NextStepsWidget({ steps = [] }: { steps?: DashboardNextStep[] }) {
  const { t } = useI18n()
  const { preferences, dismissGuide } = useUiPreferences()
  const visible = steps.filter((step) => step.kind in STEPS && !preferences.dismissed_guides.includes(stepId(step))).slice(0, 3)
  return (
    <SectionCard title={t('dashboard.widget_next_steps')} icon={ListChecks}>
      {visible.length === 0 ? (
        <div className="flex items-center gap-4">
          <CastImage pose="carry" className="h-20 w-auto" />
          <p className="text-sm font-semibold text-gray-600 dark:text-gray-300">{t('home.steps_done')}</p>
        </div>
      ) : (
        <ul className="space-y-2.5">
          {visible.map((step) => {
            const { icon: Icon, href } = STEPS[step.kind]
            const params = { name: step.server_name }
            return (
              <li key={stepId(step)} className="flex items-center gap-1 rounded-3xl bg-pastel-yellow/45 pr-2 dark:bg-dream-neon-yellow/10">
                <Link href={href(step.server_id ?? '')} className="flex min-w-0 flex-1 items-center gap-3 rounded-3xl p-4">
                  <Icon size={21} aria-hidden="true" className="shrink-0 text-amber-700 dark:text-dream-neon-yellow" />
                  <span className="min-w-0 flex-1">
                    <span className="block text-base font-extrabold leading-snug text-gray-800 dark:text-white">{t(`home.step_${step.kind}`, params)}</span>
                    <span className="mt-0.5 block text-sm text-gray-600 dark:text-gray-300">{t(`home.step_${step.kind}_desc`, params)}</span>
                  </span>
                  <ChevronRight size={18} aria-hidden="true" className="shrink-0 text-gray-500" />
                </Link>
                {step.kind !== 'create_server' && (
                  <button
                    type="button"
                    onClick={() => void dismissGuide(stepId(step))}
                    aria-label={t('home.step_dismiss')}
                    title={t('home.step_dismiss')}
                    className="inline-flex min-h-10 min-w-10 shrink-0 items-center justify-center rounded-2xl text-gray-500 hover:bg-white/70 dark:text-gray-300 dark:hover:bg-dream-border/50"
                  >
                    <X size={17} aria-hidden="true" />
                  </button>
                )}
              </li>
            )
          })}
        </ul>
      )}
    </SectionCard>
  )
}
