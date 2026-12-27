'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Settings of the server being imported, shared by uploads and local folders. The version and Java stay automatic
 *     until the user picks one; values that already suit most servers are kept in the advanced section.
 * JA: 取り込むサーバーの設定。アップロードと、この端末の中のフォルダとで共有する。バージョンと Java は、利用者が
 *     選ぶまで自動判定のままとし、多くの場合そのままでよい項目は「くわしい設定」にまとめる。
 */
import McVersionSelector from '@/components/server/McVersionSelector'
import ServerCategoryAppSelector from '@/components/server/ServerCategoryAppSelector'
import AdvancedSection from '@/components/ui/AdvancedSection'
import { useI18n } from '@/contexts/I18nContext'
import { SUPPORTED_JAVA_LTS_VERSIONS, getRecommendedJava, isProxyServerType } from '@/lib/serverTypes'

export const IMPORT_FIELD_CLASS =
  'min-h-11 w-full rounded-2xl border-2 border-line bg-white px-3.5 py-2 text-base font-medium text-gray-800 dark:bg-dream-surface dark:text-white'
export const IMPORT_LABEL_CLASS = 'mb-1.5 block text-sm font-bold text-gray-700 dark:text-gray-200'

/** EN: Value of a field that is left to detection. JA: 自動判定に任せる項目の値。 */
export const AUTO_DETECTED = ''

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
  /** EN: Version found in the files, once they have been examined. JA: ファイルを調べた後に分かる、判定されたバージョン。 */
  detectedVersion?: string
}

export default function ImportServerFields({ values, onChange, showSnapshot, setShowSnapshot, detectedVersion }: ImportServerFieldsProps) {
  const { t } = useI18n()
  const bedrock = values.server_type === 'bedrock'
  const proxy = isProxyServerType(values.server_type)
  const version = values.mc_version || detectedVersion
  const recommendedJava = version ? getRecommendedJava(version, values.server_type) : null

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
        onChange={(next) => onChange({ server_type: next, mc_version: AUTO_DETECTED, java_version: AUTO_DETECTED })}
      />
      <McVersionSelector
        value={values.mc_version}
        serverType={values.server_type}
        emptyLabel={detectedVersion ? t('import.auto_detected', { version: detectedVersion }) : t('import.auto_detect')}
        onChange={(mc_version) => onChange({ mc_version })}
        showSnapshot={showSnapshot}
        setShowSnapshot={setShowSnapshot}
      />
      <p className="text-sm text-gray-600 dark:text-gray-300">{t('import.auto_detect_hint')}</p>
      <AdvancedSection
        contents={[t('servers.display_name'), ...(bedrock ? [] : [t('server_settings.java_version'), t('servers.create.adv_memory')]), t('servers.create.adv_port')]}
      >
        {text('display_name', t('servers.display_name'), { placeholder: values.name || t('servers.display_name_placeholder') })}
        {!bedrock && (
          <label className="block">
            <span className={IMPORT_LABEL_CLASS}>{t('server_settings.java_version')}</span>
            <select value={values.java_version} onChange={(event) => onChange({ java_version: event.target.value })} className={IMPORT_FIELD_CLASS}>
              <option value={AUTO_DETECTED}>{t('import.auto_java')}</option>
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
