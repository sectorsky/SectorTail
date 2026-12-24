'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tells which Java a Minecraft version needs, and installs it when it is missing.
 * JA: Minecraft のバージョンに必要な Java を調べ、入っていなければその場で入れられるカード。
 */
import { Download, Search } from 'lucide-react'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import type { useJavaManager } from '@/hooks/useJavaManager'
import { ALL_SERVER_TYPES } from '@/lib/serverTypes'

const COMMON_VERSIONS = ['26.1', '1.21.4', '1.21.1', '1.20.6', '1.20.4', '1.20.1', '1.19.4', '1.18.2', '1.17.1', '1.16.5', '1.12.2', '1.8.8', '1.7.10']

export default function JavaFinderCard({ java }: { java: ReturnType<typeof useJavaManager> }) {
  const { t } = useI18n()
  const { mcVersion, setMcVersion, requiredMajor } = java

  return (
    <SectionCard title={t('java.required.title')} icon={Search}>
      <form
        className="grid items-end gap-4 sm:grid-cols-[1fr_1fr_auto]"
        onSubmit={(event) => {
          event.preventDefault()
          void java.checkRequiredJava()
        }}
      >
        <Field label={t('java.required.server_type_label')}>
          <select value={java.serverType} onChange={(event) => java.setServerType(event.target.value)} className={INPUT_CLASS}>
            <option value="">{t('java.required.server_type_any')}</option>
            {ALL_SERVER_TYPES.filter((type) => type !== 'bedrock').map((type) => <option key={type} value={type}>{t(`server.type.${type}`)}</option>)}
          </select>
        </Field>
        <Field label={t('java.required.input_label')}>
          <input list="java-minecraft-versions" value={mcVersion} onChange={(event) => setMcVersion(event.target.value)} className={INPUT_CLASS} placeholder="1.21.4" />
          <datalist id="java-minecraft-versions">
            {COMMON_VERSIONS.map((version) => <option key={version} value={version} />)}
          </datalist>
        </Field>
        <button type="submit" disabled={java.requiredLoading || !mcVersion.trim()} className="btn-plain min-h-11 px-6 text-sm disabled:opacity-50">{t('java.required.check_button')}</button>
      </form>
      {requiredMajor !== null && (
        <div role="status" className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
          <p className="text-base font-extrabold text-gray-800 dark:text-white">
            {t(java.isRequiredInstalled ? 'java.required.already_installed' : 'java.required.result', { major: requiredMajor })}
          </p>
          {!java.isRequiredInstalled && !java.isTermux && (
            <button type="button" disabled={java.downloading} onClick={() => void java.downloadMajor(requiredMajor)} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-5 text-sm disabled:opacity-50">
              <Download size={17} aria-hidden="true" /> {t('java.required.install_cta', { major: requiredMajor })}
            </button>
          )}
        </div>
      )}
    </SectionCard>
  )
}
