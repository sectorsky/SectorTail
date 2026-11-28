'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server game properties (server.properties) GUI editor with quick presets, simple/all toggle, and validation.
 * JA: クイックプリセット、簡易/詳細切替、および数値検証を備えた server.properties GUI エディタカード。
 */

import { useState } from 'react'
import Link from 'next/link'
import {
  AlertTriangle,
  ExternalLink,
  FileCode2,
  Gamepad2,
  Globe,
  ShieldCheck,
  Sliders,
  Sparkles,
  Wrench,
} from 'lucide-react'

import LoadingSpinner from '@/components/LoadingSpinner'
import ServerPropertiesCustomKeysTab from '@/components/server/ServerPropertiesCustomKeysTab'
import {
  COMMON_SIMPLE_PROPERTY_KEYS,
  GAME_PROPERTY_PRESETS,
  sanitizePropertyEnumKey,
} from '@/components/server/gamePropertyPresets'
import ServerSettingsTabFooter from '@/components/server/settings/ServerSettingsTabFooter'
import { useI18n } from '@/contexts/I18nContext'
import { useServerGameProperties } from '@/hooks/useServerGameProperties'

interface Props {
  serverId: string | number
  serverType: string
  isProxy: boolean
  disabled?: boolean
  onDirtyChange?: (dirty: boolean) => void
}

type TabType = 'gameplay' | 'world' | 'network' | 'custom'

const INPUT_CLS =
  'w-full px-3 py-2 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white text-sm font-semibold'

/**
 * EN: Render beginner presets, simple/detailed mode switcher, offline-mode security alert, and schema inputs.
 * JA: 初心者プリセット、簡易/詳細モード切替、オフラインモード警告、およびスキーマ駆動入力フォームを描画する。
 */
export default function ServerGamePropertiesCard({
  serverId,
  isProxy,
  disabled = false,
  onDirtyChange,
}: Props) {
  const { t } = useI18n()
  const [viewMode, setViewMode] = useState<'simple' | 'detailed'>('simple')
  const [activeTab, setActiveTab] = useState<TabType>('gameplay')
  const propsState = useServerGameProperties(serverId, isProxy, onDirtyChange)
  const { data, values, setValues, customKeys, setCustomKeys, baseline, setDeletedCustomKeys } =
    propsState

  const tryT = (key: string, fallback: string) => {
    const val = t(key)
    return val !== key ? val : fallback
  }

  if (isProxy) {
    return (
      <div className="card-puffy p-6 space-y-4">
        <h2 className="font-black text-gray-800 dark:text-white text-xl flex items-center gap-2">
          <Sliders size={20} className="text-pastel-blue" />
          {t('server_properties.title')}
        </h2>
        <div className="rounded-2xl border-2 border-pastel-blue/30 dark:border-dream-border bg-pastel-blue/10 dark:bg-dream-surface/50 p-4 text-sm text-gray-700 dark:text-gray-300 space-y-3">
          <p>{t('server_properties.proxy_notice')}</p>
          <Link
            href={`/servers/${serverId}/files`}
            className="inline-flex items-center gap-1.5 btn-puffy px-4 py-2 text-xs font-bold text-gray-700 dark:text-white"
          >
            <ExternalLink size={14} />
            {t('server_properties.proxy_open_files')}
          </Link>
        </div>
      </div>
    )
  }

  const allSchema = data?.schema || []
  const specs =
    viewMode === 'simple'
      ? allSchema.filter((s) => COMMON_SIMPLE_PROPERTY_KEYS.has(s.key))
      : allSchema.filter((s) => s.category === activeTab)

  const isOfflineMode = values['online-mode'] === false || values['online-mode'] === 'false'

  const tabItems = [
    { id: 'gameplay', label: t('server_properties.tab_gameplay'), icon: Gamepad2 },
    { id: 'world', label: t('server_properties.tab_world'), icon: Globe },
    { id: 'network', label: t('server_properties.tab_network'), icon: ShieldCheck },
    { id: 'custom', label: t('server_properties.tab_custom'), icon: Wrench },
  ] as const

  return (
    <div className="space-y-6">
      <div className="card-puffy p-6 space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="font-black text-gray-800 dark:text-white text-xl flex items-center gap-2">
              <Sliders size={20} className="text-pastel-blue" />
              {t('server_properties.title')}
            </h2>
            <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">{t('server_properties.subtitle')}</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-xl border border-pastel-blue/40 dark:border-dream-border bg-white/70 dark:bg-dream-bg p-0.5">
              {(['simple', 'detailed'] as const).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  onClick={() => setViewMode(mode)}
                  className={`px-3 py-1 rounded-lg text-xs font-bold transition-all ${
                    viewMode === mode
                      ? 'bg-pastel-blue text-gray-800 dark:bg-dream-neon-blue dark:text-dream-bg shadow-sm'
                      : 'text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/15'
                  }`}
                >
                  {mode === 'simple' ? t('server_properties.mode_simple') : t('server_properties.mode_detailed')}
                </button>
              ))}
            </div>
            <Link
              href={`/servers/${serverId}/edit?file=server.properties`}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-pastel-blue/40 dark:border-dream-border bg-white/80 dark:bg-dream-surface text-xs font-bold text-gray-700 dark:text-gray-200 hover:bg-pastel-blue/20 transition-colors"
            >
              <FileCode2 size={14} className="text-pastel-blue dark:text-dream-neon-blue" />
              <span>{t('server_properties.open_code_editor')}</span>
            </Link>
          </div>
        </div>

        {/* EN: Quick configuration presets for common server playstyles. / JA: 代表的な遊び方に応じたクイック設定プリセット。 */}
        <div className="space-y-1.5">
          <div className="flex items-center gap-1.5 text-xs font-bold text-gray-600 dark:text-gray-300">
            <Sparkles size={13} className="text-pastel-pink dark:text-dream-neon-pink" />
            <span>{t('server_properties.presets_title')}</span>
          </div>
          <div className="flex flex-wrap gap-2">
            {GAME_PROPERTY_PRESETS.map((preset) => (
              <button
                key={preset.id}
                type="button"
                disabled={disabled || propsState.loading}
                onClick={() => propsState.applyPreset(preset.values)}
                title={t(preset.descKey)}
                className="px-3.5 py-1.5 rounded-xl border border-pastel-blue/40 dark:border-dream-border bg-white/80 dark:bg-dream-surface hover:border-pastel-pink dark:hover:border-dream-neon-pink hover:bg-pastel-pink/15 text-xs font-bold text-gray-700 dark:text-gray-200 transition-all disabled:opacity-50"
              >
                {t(preset.labelKey)}
              </button>
            ))}
          </div>
        </div>

        {isOfflineMode && (
          <div className="p-3.5 rounded-2xl border-2 border-red-300/70 bg-red-50 dark:border-red-700/50 dark:bg-red-900/25 flex items-start gap-2.5 text-xs font-semibold text-red-700 dark:text-red-300">
            <AlertTriangle size={16} className="shrink-0 mt-0.5" />
            <span>{t('server_properties.online_mode_off_warning')}</span>
          </div>
        )}

        {viewMode === 'detailed' && (
          <div className="flex flex-wrap gap-2 border-b border-pastel-blue/20 dark:border-dream-border/50 pb-3">
            {tabItems.map((tab) => {
              const Icon = tab.icon
              const active = activeTab === tab.id
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  className={`px-3 py-1.5 rounded-xl text-xs font-bold transition flex items-center gap-1.5 ${
                    active
                      ? 'bg-pastel-blue text-gray-800 dark:text-dream-bg shadow-sm'
                      : 'bg-pastel-blue/10 dark:bg-dream-surface text-gray-700 dark:text-gray-300 hover:bg-pastel-blue/20'
                  }`}
                >
                  <Icon size={14} />
                  {tab.label}
                </button>
              )
            })}
          </div>
        )}

        {propsState.loading ? (
          <LoadingSpinner className="py-10" />
        ) : viewMode === 'detailed' && activeTab === 'custom' ? (
          <ServerPropertiesCustomKeysTab
            customKeys={customKeys}
            onAdd={(key, val) => {
              setCustomKeys((prev) => ({ ...prev, [key]: val }))
              setDeletedCustomKeys((prev) => prev.filter((item) => item !== key))
            }}
            onDelete={(k) => {
              setCustomKeys((prev) => {
                const next = { ...prev }
                delete next[k]
                return next
              })
              if (Object.prototype.hasOwnProperty.call(baseline.custom, k)) {
                setDeletedCustomKeys((prev) => (prev.includes(k) ? prev : [...prev, k]))
              }
            }}
            inputCls={INPUT_CLS}
            disabled={disabled}
          />
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
            {specs.map((prop) => {
              const curVal = values[prop.key]
              const isBool = prop.type === 'bool' || prop.type === 'boolean'
              const isInt = prop.type === 'int' || prop.type === 'integer'
              const isEnum = prop.type === 'enum' && Array.isArray(prop.options)
              const labelText = tryT(`server_properties_fields.${prop.key}.label`, prop.key)
              const descText = tryT(`server_properties_fields.${prop.key}.desc`, '')
              const fieldError = propsState.validationErrors[prop.key]
              const boolChecked = curVal === true || curVal === 'true'

              return (
                <div
                  key={prop.key}
                  className="p-3.5 rounded-2xl border border-pastel-blue/20 dark:border-dream-border/50 bg-pastel-blue/5 dark:bg-dream-surface/30 space-y-1.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="min-w-0 truncate text-xs font-black text-gray-800 dark:text-white" title={labelText}>{labelText}</span>
                    <span className="shrink-0 text-[10px] font-mono text-gray-400 dark:text-gray-500">{prop.key}</span>
                  </div>
                  {descText && <p className="text-[11px] text-gray-500 dark:text-gray-400 leading-snug">{descText}</p>}

                  <div className="pt-1">
                    {isBool ? (
                      <label className="inline-flex items-center gap-2 cursor-pointer text-xs font-bold text-gray-700 dark:text-gray-300">
                        <input
                          type="checkbox"
                          checked={boolChecked}
                          onChange={(e) => setValues((prev) => ({ ...prev, [prop.key]: e.target.checked }))}
                          disabled={disabled}
                          className="w-4 h-4 rounded cursor-pointer disabled:opacity-60"
                        />
                        <span>{boolChecked ? t('server_properties.bool_true') : t('server_properties.bool_false')}</span>
                      </label>
                    ) : isEnum && prop.options ? (
                      <select
                        value={String(curVal ?? prop.options[0])}
                        onChange={(e) => setValues((prev) => ({ ...prev, [prop.key]: e.target.value }))}
                        disabled={disabled}
                        className={INPUT_CLS + ' disabled:opacity-60'}
                      >
                        {prop.options.map((opt) => (
                          <option key={opt} value={opt}>{tryT(sanitizePropertyEnumKey(prop.key, opt), opt)}</option>
                        ))}
                      </select>
                    ) : (
                      <>
                        <input
                          type={isInt ? 'number' : 'text'}
                          min={isInt ? prop.min : undefined}
                          max={isInt ? prop.max : undefined}
                          value={curVal === undefined || curVal === null ? '' : String(curVal)}
                          onChange={(e) => setValues((prev) => ({ ...prev, [prop.key]: e.target.value }))}
                          disabled={disabled}
                          className={`${INPUT_CLS} disabled:opacity-60 ${fieldError ? 'border-red-400 dark:border-red-500' : ''}`}
                        />
                        {fieldError && <p className="text-[11px] font-bold text-red-600 dark:text-red-400 mt-1">{fieldError}</p>}
                      </>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>

      <ServerSettingsTabFooter
        isDirty={propsState.isDirty}
        saving={propsState.saving || propsState.loading}
        canSave={!disabled && !propsState.hasValidationError}
        saveLabel={t('server_settings.save_changes_btn')}
        permissionMessageKey="server_settings.permission_settings_write_required"
        onSave={propsState.handleSave}
        onDiscard={propsState.handleDiscard}
      />
    </div>
  )
}
