'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Settings of the server being imported, shared by uploads and local folders. The type and version are detected
 *     where possible; values that already suit most servers are kept in the advanced section.
 * JA: 取り込むサーバーの設定。アップロードと、この端末の中のフォルダとで共有する。種別とバージョンは可能な範囲で
 *     自動判定され、多くの場合そのままでよい項目は「くわしい設定」にまとめる。
 */
import McVersionSelector from '@/components/server/McVersionSelector'
import ServerCategoryAppSelector from '@/components/server/ServerCategoryAppSelector'
import AdvancedSection from '@/components/ui/AdvancedSection'
import { useI18n } from '@/contexts/I18nContext'
import { SUPPORTED_JAVA_LTS_VERSIONS, getRecommendedJava, isProxyServerType } from '@/lib/serverTypes'

export const IMPORT_FIELD_CLASS =
  'min-h-11 w-full rounded-2xl border-2 border-pastel-blue/50 bg-white px-3.5 py-2 text-base font-semibold text-gray-800 dark:border-dream-border dark:bg-dream-surface dark:text-white'
export const IMPORT_LABEL_CLASS = 'mb-1.5 block text-sm font-bold text-gray-700 dark:text-gray-200'

export interface ImportServerValues {
  name: string
  display_name: string
  server_type: string
  mc_version: string
  java_version: string
  max_memory: string
  min_memory: string
  port: string
  port_secondary: string
}

interface ImportServerFieldsProps {
  values: ImportServerValues
  onChange: (patch: Partial<ImportServerValues>) => void
  showSnapshot: boolean
  setShowSnapshot: (value: boolean) => void
  onVersionsLoading: (loading: boolean) => void
}

export default function ImportServerFields({ values, onChange, showSnapshot, setShowSnapshot, onVersionsLoading }: ImportServerFieldsProps) {
  const { t } = useI18n()
  const bedrock = values.server_type === 'bedrock'
  const proxy = isProxyServerType(values.server_type)
  const recommendedJava = getRecommendedJava(values.mc_version, values.server_type)

  const text = (key: keyof ImportServerValues, label: string, options: { type?: string; placeholder?: string } = {}) => (
    <label key={key} className="block min-w-0">
      <span className={IMPORT_LABEL_CLASS}>{label}</span>
      <input type={options.type} value={values[key]} placeholder={options.placeholder} onChange={(event) => onChange({ [key]: event.target.value })} className={IMPORT_FIELD_CLASS} />
    </label>
  )

  return (
    <div className="space-y-4">
      {text('name', t('servers.server_name'), { placeholder: t('servers.server_name_placeholder') })}
      <ServerCategoryAppSelector
        value={values.server_type}
        onChange={(next) => onChange({ server_type: next, mc_version: '', java_version: String(getRecommendedJava('', next)) })}
      />
      <McVersionSelector
        value={values.mc_version}
        serverType={values.server_type}
        onChange={(version) => onChange({ mc_version: version, java_version: String(getRecommendedJava(version, values.server_type)) })}
        showSnapshot={showSnapshot}
        setShowSnapshot={setShowSnapshot}
        onLoadingChange={onVersionsLoading}
      />
      <AdvancedSection
        contents={[t('servers.display_name'), ...(bedrock ? [] : [t('server_settings.java_version'), t('servers.create.adv_memory')]), t('servers.create.adv_port')]}
      >
        {text('display_name', t('servers.display_name'), { placeholder: values.name || t('servers.display_name_placeholder') })}
        {!bedrock && (
          <label className="block">
            <span className={IMPORT_LABEL_CLASS}>{t('server_settings.java_version')}</span>
            <select value={values.java_version} onChange={(event) => onChange({ java_version: event.target.value })} className={IMPORT_FIELD_CLASS}>
              {SUPPORTED_JAVA_LTS_VERSIONS.map((version) => (
                <option key={version} value={String(version)}>
                  {version === 25 ? t('java.option_lts_latest', { version }) : t('java.option_lts', { version })}
                  {version === recommendedJava ? ` — ${t('servers.java_recommended')}` : ''}
                </option>
              ))}
            </select>
          </label>
        )}
        <div className="grid grid-cols-2 gap-3">
          {!bedrock && [text('min_memory', t('servers.min_memory'), { placeholder: '1G' }), text('max_memory', t('servers.max_memory'), { placeholder: '2G' })]}
          {text('port', t(bedrock ? 'servers.port_ipv4' : 'servers.port'), { type: 'number', placeholder: t('servers.port_auto') })}
          {!proxy && text('port_secondary', t(bedrock ? 'servers.port_ipv6' : 'servers.query_port'), { type: 'number', placeholder: t('servers.port_auto') })}
        </div>
      </AdvancedSection>
    </div>
  )
}
