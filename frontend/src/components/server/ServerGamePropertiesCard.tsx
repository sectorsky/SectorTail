'use client'

/**
 * EN: Server game properties (server.properties) GUI editor card supporting Java, Bedrock, and Proxy modes.
 * JA: Java、Bedrock、Proxy に対応した server.properties GUI エディタ設定カードコンポーネント。
 */

import React, { useEffect, useState, useCallback } from 'react'
import Link from 'next/link'
import { Sliders, ExternalLink, ShieldCheck, Globe, Gamepad2, Wrench } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { areFlatRecordsEqual } from '@/lib/serverSettings'
import { extractErrorMessage } from '@/lib/utils'
import ServerPropertiesCustomKeysTab from '@/components/server/ServerPropertiesCustomKeysTab'
import ServerSettingsTabFooter from '@/components/server/settings/ServerSettingsTabFooter'

interface PropertySpec {
  key: string
  category: 'gameplay' | 'world' | 'network'
  type: 'bool' | 'enum' | 'int' | 'string' | 'boolean' | 'integer'
  options?: string[]
  default?: any
  min?: number
  max?: number
}

interface PropertiesResponse {
  edition: string
  server_type: string
  has_game_properties: boolean
  is_proxy: boolean
  config_file?: string
  properties: Record<string, string>
  schema: PropertySpec[]
  custom_properties: Record<string, string>
}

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

export default function ServerGamePropertiesCard({
  serverId,
  isProxy,
  disabled = false,
  onDirtyChange,
}: Props) {
  const { t } = useI18n()
  const [data, setData] = useState<PropertiesResponse | null>(null)
  const [values, setValues] = useState<Record<string, any>>({})
  const [customKeys, setCustomKeys] = useState<Record<string, string>>({})
  const [baseline, setBaseline] = useState<{
    props: Record<string, any>
    custom: Record<string, string>
  }>({ props: {}, custom: {} })
  const [activeTab, setActiveTab] = useState<TabType>('gameplay')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)

  const loadProperties = useCallback(async () => {
    if (isProxy) {
      setLoading(false)
      return
    }
    setLoading(true)
    try {
      const res = await serverApi.getProperties(serverId)
      const props = res.data.properties || {}
      const custom = res.data.custom_properties || {}
      setData(res.data)
      setValues(props)
      setCustomKeys(custom)
      setBaseline({ props, custom })
    } catch (err) {
      toast.error(extractErrorMessage(err, t('server_properties.save_failed')))
    } finally {
      setLoading(false)
    }
  }, [serverId, isProxy, t])

  useEffect(() => {
    void loadProperties()
  }, [loadProperties])

  const isDirty =
    !isProxy &&
    (!areFlatRecordsEqual(values, baseline.props) ||
      !areFlatRecordsEqual(customKeys, baseline.custom))

  useEffect(() => {
    onDirtyChange?.(isDirty)
  }, [isDirty, onDirtyChange])

  const handleSave = async () => {
    setSaving(true)
    try {
      await serverApi.updateProperties(serverId, { ...values, ...customKeys })
      setBaseline({ props: { ...values }, custom: { ...customKeys } })
      toast.success(t('server_properties.saved'))
    } catch (err) {
      toast.error(extractErrorMessage(err, t('server_properties.save_failed')))
    } finally {
      setSaving(false)
    }
  }

  const handleDiscard = () => {
    setValues({ ...baseline.props })
    setCustomKeys({ ...baseline.custom })
    toast.success(t('server_settings.discard_done'))
  }

  const resolvePropText = (key: string, suffix: 'label' | 'desc', fallback = '') => {
    const i18nKey = `server_properties_fields.${key}.${suffix}`
    const val = t(i18nKey)
    return val !== i18nKey ? val : fallback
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

  const specs = (data?.schema || []).filter((s) => s.category === activeTab)
  const tabItems = [
    { id: 'gameplay', label: t('server_properties.tab_gameplay'), icon: Gamepad2 },
    { id: 'world', label: t('server_properties.tab_world'), icon: Globe },
    { id: 'network', label: t('server_properties.tab_network'), icon: ShieldCheck },
    { id: 'custom', label: t('server_properties.tab_custom'), icon: Wrench },
  ] as const

  return (
    <div className="space-y-6">
      <div className="card-puffy p-6 space-y-6">
        <div>
          <h2 className="font-black text-gray-800 dark:text-white text-xl flex items-center gap-2">
            <Sliders size={20} className="text-pastel-blue" />
            {t('server_properties.title')}
          </h2>
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
            {t('server_properties.subtitle')}
          </p>
        </div>

        {/* EN: Category Tabs / JA: カテゴリ別タブ */}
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
                    ? 'bg-pastel-blue text-white shadow-sm'
                    : 'bg-pastel-blue/10 dark:bg-dream-surface text-gray-700 dark:text-gray-300 hover:bg-pastel-blue/20'
                }`}
              >
                <Icon size={14} />
                {tab.label}
              </button>
            )
          })}
        </div>

        {loading ? (
          <div className="py-8 text-center text-sm text-gray-500 dark:text-gray-400">
            {t('common.loading')}
          </div>
        ) : activeTab === 'custom' ? (
          <ServerPropertiesCustomKeysTab
            customKeys={customKeys}
            onAdd={(key, val) => setCustomKeys((prev) => ({ ...prev, [key]: val }))}
            onDelete={(k) =>
              setCustomKeys((prev) => {
                const next = { ...prev }
                delete next[k]
                return next
              })
            }
            inputCls={INPUT_CLS}
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {specs.map((prop) => {
              const curVal = values[prop.key]
              const isBool = prop.type === 'bool' || prop.type === 'boolean'
              const isInt = prop.type === 'int' || prop.type === 'integer'
              const isEnum = prop.type === 'enum' && Array.isArray(prop.options)
              const labelText = resolvePropText(prop.key, 'label', prop.key)
              const descText = resolvePropText(prop.key, 'desc')

              return (
                <div
                  key={prop.key}
                  className="p-3.5 rounded-2xl border border-pastel-blue/20 dark:border-dream-border/50 bg-pastel-blue/5 dark:bg-dream-surface/30 space-y-1.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-black text-gray-800 dark:text-white">{labelText}</span>
                    <span className="text-[10px] font-mono text-gray-400 dark:text-gray-500">{prop.key}</span>
                  </div>
                  {descText && (
                    <p className="text-[11px] text-gray-500 dark:text-gray-400 leading-snug">{descText}</p>
                  )}

                  <div className="pt-1">
                    {isBool ? (
                      <label className="inline-flex items-center gap-2 cursor-pointer text-xs font-bold text-gray-700 dark:text-gray-300">
                        <input
                          type="checkbox"
                          checked={curVal === true || curVal === 'true'}
                          onChange={(e) => setValues((prev) => ({ ...prev, [prop.key]: e.target.checked }))}
                          disabled={disabled}
                          className="w-4 h-4 rounded accent-pastel-blue cursor-pointer disabled:opacity-60"
                        />
                        <span>{curVal === true || curVal === 'true' ? 'true' : 'false'}</span>
                      </label>
                    ) : isEnum && prop.options ? (
                      <select
                        value={curVal ?? prop.options[0]}
                        onChange={(e) => setValues((prev) => ({ ...prev, [prop.key]: e.target.value }))}
                        disabled={disabled}
                        className={INPUT_CLS + ' disabled:opacity-60'}
                      >
                        {prop.options.map((opt) => (
                          <option key={opt} value={opt}>
                            {opt}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <input
                        type={isInt ? 'number' : 'text'}
                        value={curVal ?? ''}
                        onChange={(e) =>
                          setValues((prev) => ({
                            ...prev,
                            [prop.key]: isInt ? Number(e.target.value) : e.target.value,
                          }))
                        }
                        disabled={disabled}
                        className={INPUT_CLS + ' disabled:opacity-60'}
                      />
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>

      <ServerSettingsTabFooter
        isDirty={isDirty}
        saving={saving || loading}
        canSave={!disabled}
        saveLabel={t('server_settings.save_changes_btn')}
        permissionMessageKey="server_settings.permission_settings_write_required"
        onSave={handleSave}
        onDiscard={handleDiscard}
      />
    </div>
  )
}
