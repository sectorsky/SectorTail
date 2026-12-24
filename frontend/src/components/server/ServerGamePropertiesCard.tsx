'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Game rules from server.properties. Common ones come first; the full list and free-form keys are advanced settings.
 * JA: server.properties にあるゲームの設定。よく使うものを先に置き、すべての項目と自由なキーは「くわしい設定」に入れる。
 */
import Link from 'next/link'
import { AlertTriangle, FileCode2, Gamepad2 } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import ServerPropertiesCustomKeysTab from '@/components/server/ServerPropertiesCustomKeysTab'
import { COMMON_SIMPLE_PROPERTY_KEYS, GAME_PROPERTY_PRESETS, sanitizePropertyEnumKey } from '@/components/server/gamePropertyPresets'
import ServerSettingsTabFooter from '@/components/server/settings/ServerSettingsTabFooter'
import { AdvancedSettings, Setting } from '@/components/server/settings/SettingFocus'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { useServerGameProperties } from '@/hooks/useServerGameProperties'
import { PROPERTY_PREFIX } from '@/lib/serverSettingsIndex'
import { translateKeySafe } from '@/lib/utils'

interface Props {
  serverId: string
  isProxy: boolean
  disabled?: boolean
  onDirtyChange?: (dirty: boolean) => void
}

const CATEGORIES = ['gameplay', 'world', 'network'] as const

export default function ServerGamePropertiesCard({ serverId, isProxy, disabled = false, onDirtyChange }: Props) {
  const { t } = useI18n()
  const state = useServerGameProperties(serverId, isProxy, onDirtyChange)
  const { values, setValues, customKeys, setCustomKeys, baseline, setDeletedCustomKeys } = state

  if (isProxy) {
    return (
      <SectionCard title={t('server_properties.title')} icon={Gamepad2} description={t('server_properties.proxy_notice')}>
        <Link href={`/servers/${serverId}/files`} className="btn-plain inline-flex min-h-11 items-center px-4 text-sm">{t('server_properties.proxy_open_files')}</Link>
      </SectionCard>
    )
  }

  const schema = state.data?.schema ?? []
  const common = schema.filter((spec) => COMMON_SIMPLE_PROPERTY_KEYS.has(spec.key))
  const others = schema.filter((spec) => !COMMON_SIMPLE_PROPERTY_KEYS.has(spec.key))
  const change = (key: string, value: unknown) => setValues((current) => ({ ...current, [key]: value }))

  const renderField = (spec: (typeof schema)[number]) => {
    const value = values[spec.key]
    const label = translateKeySafe(t, `server_properties_fields.${spec.key}.label`, spec.key)
    const hint = translateKeySafe(t, `server_properties_fields.${spec.key}.desc`, '')
    const isNumber = spec.type === 'int' || spec.type === 'integer'
    return (
      <Setting key={spec.key} id={`${PROPERTY_PREFIX}${spec.key}`}>
        {spec.type === 'bool' || spec.type === 'boolean' ? (
          <Switch checked={value === true || value === 'true'} onChange={(checked) => change(spec.key, checked)} disabled={disabled} label={label} description={hint} />
        ) : (
          <Field label={label} hint={hint} error={state.validationErrors[spec.key]}>
            {spec.type === 'enum' && spec.options ? (
              <select value={String(value ?? spec.options[0])} onChange={(e) => change(spec.key, e.target.value)} disabled={disabled} className={INPUT_CLASS}>
                {spec.options.map((option) => <option key={option} value={option}>{translateKeySafe(t, sanitizePropertyEnumKey(spec.key, option), option)}</option>)}
              </select>
            ) : (
              <input
                type={isNumber ? 'number' : 'text'}
                min={isNumber ? spec.min : undefined}
                max={isNumber ? spec.max : undefined}
                value={value === undefined || value === null ? '' : String(value)}
                onChange={(e) => change(spec.key, e.target.value)}
                disabled={disabled}
                className={INPUT_CLASS}
              />
            )}
          </Field>
        )}
      </Setting>
    )
  }

  return (
    <div className="space-y-6">
      <SectionCard
        title={t('server_properties.title')}
        icon={Gamepad2}
        description={t('server_properties.subtitle')}
        actions={(
          <Link href={`/servers/${serverId}/edit?file=server.properties`} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
            <FileCode2 size={17} aria-hidden="true" /> {t('server_properties.open_code_editor')}
          </Link>
        )}
      >
        {state.loading ? <LoadingSpinner className="py-10" /> : (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-bold text-gray-600 dark:text-gray-300">{t('server_properties.presets_title')}</span>
              {GAME_PROPERTY_PRESETS.map((preset) => (
                <button key={preset.id} type="button" disabled={disabled} onClick={() => state.applyPreset(preset.values)} title={t(preset.descKey)} className="btn-plain min-h-10 px-3.5 text-sm disabled:opacity-50">{t(preset.labelKey)}</button>
              ))}
            </div>
            {String(values['online-mode']) === 'false' && (
              <p role="alert" className="flex items-start gap-2.5 rounded-2xl bg-red-50 px-4 py-3 text-sm font-semibold text-red-700 dark:bg-red-500/10 dark:text-red-200">
                <AlertTriangle size={18} aria-hidden="true" className="mt-0.5 shrink-0" /> {t('server_properties.online_mode_off_warning')}
              </p>
            )}
            <div className="grid gap-x-8 gap-y-5 md:grid-cols-2">{common.map(renderField)}</div>
            <AdvancedSettings
              ids={others.map((spec) => `${PROPERTY_PREFIX}${spec.key}`)}
              contents={[...CATEGORIES.map((category) => t(`server_properties.tab_${category}`)), t('server_properties.tab_custom')]}
              forceOpen={others.some((spec) => state.validationErrors[spec.key])}
            >
              {CATEGORIES.map((category) => {
                const fields = others.filter((spec) => spec.category === category)
                return fields.length > 0 && (
                  <section key={category} className="space-y-4 border-b border-pastel-blue/40 pb-5 dark:border-dream-border">
                    <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t(`server_properties.tab_${category}`)}</h3>
                    <div className="grid gap-x-8 gap-y-5 md:grid-cols-2">{fields.map(renderField)}</div>
                  </section>
                )
              })}
              <section className="space-y-3">
                <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('server_properties.tab_custom')}</h3>
                <ServerPropertiesCustomKeysTab
                  customKeys={customKeys}
                  onAdd={(key, value) => {
                    setCustomKeys((current) => ({ ...current, [key]: value }))
                    setDeletedCustomKeys((current) => current.filter((item) => item !== key))
                  }}
                  onDelete={(key) => {
                    setCustomKeys((current) => Object.fromEntries(Object.entries(current).filter(([name]) => name !== key)))
                    if (Object.hasOwn(baseline.custom, key)) setDeletedCustomKeys((current) => (current.includes(key) ? current : [...current, key]))
                  }}
                  disabled={disabled}
                />
              </section>
            </AdvancedSettings>
          </div>
        )}
      </SectionCard>
      <ServerSettingsTabFooter
        isDirty={state.isDirty}
        saving={state.saving || state.loading}
        canSave={!disabled}
        invalid={state.hasValidationError}
        saveLabel={t('server_settings.save_changes_btn')}
        permissionMessageKey="server_settings.permission_settings_write_required"
        onSave={state.handleSave}
        onDiscard={state.handleDiscard}
      />
    </div>
  )
}
