'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Installs a Java version. Each choice says which Minecraft versions it runs, so nobody has to know the numbers.
 * JA: Java を入れるカード。選択肢ごとに対応する Minecraft のバージョンを示し、番号を知らなくても選べるようにする。
 */
import { Download } from 'lucide-react'
import ChoiceCard from '@/components/ui/ChoiceCard'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import type { useJavaManager } from '@/hooks/useJavaManager'
import { SUPPORTED_JAVA_LTS_VERSIONS } from '@/lib/serverTypes'
import { translateI18nText } from '@/lib/utils'

export default function JavaInstallCard({ java }: { java: ReturnType<typeof useJavaManager> }) {
  const { t } = useI18n()
  const { downloadVersion, setDownloadVersion, isCustomDownloadVersion, setIsCustomDownloadVersion, activeTask, downloading, isTermux } = java
  const installed = (major: number) => java.javas.some((item) => item.installed && item.major === major)

  if (isTermux) {
    return (
      <SectionCard title={t('java.download.title')} icon={Download}>
        <p className="text-sm font-semibold text-gray-700 dark:text-gray-200">{t('java.termux_hint')}</p>
      </SectionCard>
    )
  }

  return (
    <SectionCard title={t('java.download.title')} icon={Download} description={t('java.download.desc')}>
      <div role="radiogroup" aria-label={t('java.download.title')} className="grid gap-2.5 sm:grid-cols-2">
        {SUPPORTED_JAVA_LTS_VERSIONS.map((major) => (
          <ChoiceCard
            key={major}
            selected={!isCustomDownloadVersion && downloadVersion === String(major)}
            onSelect={() => { setIsCustomDownloadVersion(false); setDownloadVersion(String(major)) }}
            title={`Java ${major}`}
            description={t(`java.quick_ref.row_${major}`)}
            badge={installed(major) ? t('java.download.installed') : undefined}
          />
        ))}
        <ChoiceCard
          selected={isCustomDownloadVersion}
          onSelect={() => { if (!isCustomDownloadVersion) { setIsCustomDownloadVersion(true); setDownloadVersion('') } }}
          title={t('java.custom_input')}
          description={t('java.custom_input_desc')}
        />
      </div>
      {isCustomDownloadVersion && (
        <Field label={t('java.download.major_label')} className="max-w-xs">
          <input autoFocus inputMode="numeric" value={downloadVersion} onChange={(event) => setDownloadVersion(event.target.value)} className={INPUT_CLASS} placeholder="25" />
        </Field>
      )}
      {activeTask?.status === 'running' && (
        <div className="space-y-1.5" role="status">
          <p className="flex justify-between gap-3 text-sm font-bold text-gray-700 dark:text-gray-100">
            <span>{activeTask.detail ? translateI18nText(activeTask.detail, t) : t('tasks.phase_downloading')}</span>
            <span className="tabular-nums">{activeTask.progress}%</span>
          </p>
          <div className="h-2.5 overflow-hidden rounded-full bg-pastel-blue/30 dark:bg-dream-bg">
            <div className="h-full rounded-full bg-gradient-to-r from-pastel-blue to-pastel-pink transition-[width] duration-300" style={{ width: `${activeTask.progress}%` }} />
          </div>
        </div>
      )}
      <button type="button" onClick={() => void java.download()} disabled={downloading || !downloadVersion.trim()} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-6 text-sm disabled:opacity-50">
        <Download size={17} aria-hidden="true" /> {t(downloading ? 'java.download.working' : 'java.download.button')}
      </button>
    </SectionCard>
  )
}
