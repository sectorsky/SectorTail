'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Second step of server creation: the name and Minecraft version. Everything else already has a suitable value
 *     and is kept in the advanced section.
 * JA: サーバー作成の 2 番目の手順で、名前と Minecraft のバージョンを決める。ほかの項目には適切な値が入っているため、
 *     「くわしい設定」にまとめる。
 */
import CreateServerAdvancedAccordions from '@/components/server/CreateServerAdvancedAccordions'
import CreateServerBuildFields from '@/components/server/CreateServerBuildFields'
import CreateServerResourceFields from '@/components/server/CreateServerResourceFields'
import CreateServerVersionFields from '@/components/server/CreateServerVersionFields'
import CreateMemoryField from '@/components/server/create/CreateMemoryField'
import type { useCreateServerForm } from '@/components/server/useCreateServerForm'
import AdvancedSection from '@/components/ui/AdvancedSection'
import { useI18n } from '@/contexts/I18nContext'

export const CREATE_FIELD_CLASS =
  'min-h-11 w-full rounded-2xl border-2 border-pastel-blue/50 bg-white px-3.5 py-2 text-base font-semibold text-gray-800 dark:border-dream-border dark:bg-dream-surface dark:text-white'

interface CreateBasicsStepProps {
  form: ReturnType<typeof useCreateServerForm>
  nameError: string
  showEverything: boolean
}

export default function CreateBasicsStep({ form: s, nameError, showEverything }: CreateBasicsStepProps) {
  const { t } = useI18n()
  const contents = [
    ...(s.isBedrock ? [] : [`${t('servers.create.adv_memory')} ${s.form.max_memory}`, `Java ${s.form.java_version || s.recommendedJava}`]),
    t('servers.create.adv_port'),
    ...(s.isProxy ? [] : [t('servers.create.adv_world')]),
    t('servers.create.adv_launch'),
    'Discord',
  ]
  return (
    <div className="space-y-5">
      <label className="block">
        <span className="mb-1.5 block text-sm font-bold text-gray-700 dark:text-gray-200">{t('servers.server_name')}</span>
        <input
          value={s.form.name}
          onChange={(event) => s.setForm((current) => ({ ...current, name: event.target.value }))}
          placeholder={t('servers.server_name_placeholder')}
          maxLength={128}
          aria-invalid={Boolean(nameError)}
          aria-describedby="create-name-note"
          className={CREATE_FIELD_CLASS}
        />
        <span id="create-name-note" role={nameError ? 'alert' : undefined} className={`mt-1.5 block text-sm ${nameError ? 'font-bold text-red-600 dark:text-red-300' : 'text-gray-600 dark:text-gray-300'}`}>
          {nameError || t('servers.create.name_hint')}
        </span>
      </label>

      <CreateServerVersionFields
        serverType={s.form.server_type}
        mcVersion={s.form.mc_version}
        onChangeMcVersion={s.setMcVersion}
        verState={s.verState}
        inputClassName={CREATE_FIELD_CLASS}
      />

      <AdvancedSection contents={contents} forceOpen={showEverything || s.memoryRangeInvalid || s.verState.bedrockFetchFailed}>
        <label className="block">
          <span className="mb-1.5 block text-sm font-bold text-gray-700 dark:text-gray-200">{t('servers.display_name')}</span>
          <input
            value={s.form.display_name}
            onChange={(event) => s.setForm((current) => ({ ...current, display_name: event.target.value }))}
            placeholder={s.form.name || t('servers.display_name_placeholder')}
            className={CREATE_FIELD_CLASS}
          />
          <span className="mt-1.5 block text-sm text-gray-600 dark:text-gray-300">{t('servers.create.display_name_hint')}</span>
        </label>
        {!s.isBedrock && (
          <CreateMemoryField
            minMemory={s.form.min_memory}
            maxMemory={s.form.max_memory}
            hostMemoryTotalMb={s.hostMemoryTotalMb}
            inputClassName={CREATE_FIELD_CLASS}
            onChange={(patch) => s.setForm((current) => ({ ...current, ...patch }))}
          />
        )}
        <CreateServerBuildFields serverType={s.form.server_type} mcVersion={s.form.mc_version} verState={s.verState} inputClassName={CREATE_FIELD_CLASS} />
        <CreateServerResourceFields
          form={s.form}
          setForm={s.setForm}
          isBedrock={s.isBedrock}
          isProxy={s.isProxy}
          inputClassName={CREATE_FIELD_CLASS}
          existingServers={s.existingServers}
          recommendedJava={s.recommendedJava}
          javaManuallySelected={s.javaManuallySelected}
          onChangeJavaVersion={s.handleJavaVersionChange}
          onResetJavaAuto={s.handleResetJavaAuto}
        />
        <CreateServerAdvancedAccordions form={s.form} setForm={s.setForm} isBedrock={s.isBedrock} isProxy={s.isProxy} inputClassName={CREATE_FIELD_CLASS} />
      </AdvancedSection>
    </div>
  )
}
