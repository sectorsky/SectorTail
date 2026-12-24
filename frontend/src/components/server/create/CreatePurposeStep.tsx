'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: First question of server creation: how do you want to play? Every server type stays available below.
 * JA: サーバー作成の最初の質問「どう遊びますか？」。その下で、すべての種別から選ぶこともできる。
 */
import { useState } from 'react'
import { CREATE_SERVER_PRESETS } from '@/components/server/createServerPresets'
import ServerCategoryAppSelector from '@/components/server/ServerCategoryAppSelector'
import type { useCreateServerForm } from '@/components/server/useCreateServerForm'
import ChoiceCard from '@/components/ui/ChoiceCard'
import { useI18n } from '@/contexts/I18nContext'
import { getDefaultServerIcon } from '@/lib/serverIcon'

export default function CreatePurposeStep({ form: s, showAllTypes }: { form: ReturnType<typeof useCreateServerForm>; showAllTypes: boolean }) {
  const { t } = useI18n()
  const [othersOpen, setOthersOpen] = useState(false)
  const typesVisible = showAllTypes || othersOpen
  return (
    <div className="space-y-4">
      <div role="radiogroup" aria-label={t('servers.create.purpose_question')} className="grid gap-3 sm:grid-cols-2">
        {CREATE_SERVER_PRESETS.map((preset) => (
          <ChoiceCard
            key={preset.id}
            selected={s.activePresetId === preset.id}
            disabled={s.isTermux && preset.serverType === 'bedrock'}
            onSelect={() => s.handleSelectPreset(preset)}
            title={t(preset.labelKey)}
            description={t(preset.descKey)}
            icon={<img src={getDefaultServerIcon(preset.serverType)} alt="" width={44} height={44} className="h-11 w-11 rounded-2xl object-contain" />}
          />
        ))}
      </div>
      {s.isTermux && (
        <p className="rounded-2xl bg-amber-50 px-4 py-3 text-sm font-semibold text-amber-800 dark:bg-amber-900/20 dark:text-amber-200">{t('servers.bedrock_not_on_termux_hint')}</p>
      )}
      {typesVisible ? (
        <ServerCategoryAppSelector value={s.form.server_type} onChange={s.handleServerTypeChange} isTermux={s.isTermux} />
      ) : (
        <button type="button" onClick={() => setOthersOpen(true)} className="min-h-11 text-sm font-bold text-blue-700 underline underline-offset-4 dark:text-dream-neon-blue">
          {t('servers.create.other_types')}
        </button>
      )}
    </div>
  )
}
