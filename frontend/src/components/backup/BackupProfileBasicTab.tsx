'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Name and retention first; size and day limits, archive format, compression, and folder are advanced settings.
 * JA: 名前と残す回数を先に置く。容量や日数の上限、形式、圧縮、保存するフォルダは、くわしい設定に入れる。
 */
import AdvancedSection from '@/components/ui/AdvancedSection'
import Field, { INPUT_CLASS, NumberInput } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import type { BackupProfileForm } from '@/hooks/useBackupProfileForm'
import type { BackupCompressionPreset } from '@/types'

const PRESETS: BackupCompressionPreset[] = ['none', 'low', 'medium', 'high', 'max']

/** EN: Count, GB, and days. 0 follows the app-wide count, -1 has no count limit. JA: 回数・GB・日数。回数の 0 は全体設定に従い、-1 は回数で制限しない。 */
const RETENTION_PRESETS = [
  { key: 'backup.retention_preset_7', limits: [7, 0, 0] },
  { key: 'backup.retention_preset_30d_20gb', limits: [-1, 20, 30] },
  { key: 'backup.retention_preset_unlimited', limits: [-1, 0, 0] },
] as const

export default function BackupProfileBasicTab({ form }: { form: BackupProfileForm }) {
  const { t } = useI18n()
  const countMode = form.maxKeepCount > 0 ? 'count' : form.maxKeepCount === 0 ? 'shared' : 'none'

  return (
    <div className="space-y-5">
      <Field label={t('backup.profile_name')}>
        <input required value={form.name} onChange={(event) => form.setName(event.target.value)} className={INPUT_CLASS} placeholder={t('backup.profile_name_placeholder')} />
      </Field>

      <div className="space-y-3 rounded-3xl surface-inset p-4">
        <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_8rem]">
          <Field label={t('backup.max_count')}>
            <select
              value={countMode}
              onChange={(event) => form.setMaxKeepCount(event.target.value === 'count' ? 7 : event.target.value === 'shared' ? 0 : -1)}
              className={INPUT_CLASS}
            >
              <option value="count">{t('backup.keep_mode_count')}</option>
              <option value="shared">{t('backup.keep_mode_shared')}</option>
              <option value="none">{t('backup.keep_mode_none')}</option>
            </select>
          </Field>
          {countMode === 'count' && (
            <Field label={t('backup.keep_number')}>
              <NumberInput value={form.maxKeepCount} onCommit={(count) => { if (count > 0) form.setMaxKeepCount(count) }} fallback={7} min={1} />
            </Field>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm font-bold text-gray-600 dark:text-gray-300">{t('backup.retention_presets_title')}</span>
          {RETENTION_PRESETS.map(({ key, limits: [count, size, days] }) => (
            <button
              key={key}
              type="button"
              onClick={() => { form.setMaxKeepCount(count); form.setMaxKeepBytes(size); form.setMaxKeepDays(days) }}
              className="btn-plain min-h-10 px-3.5 text-sm"
            >
              {t(key)}
            </button>
          ))}
        </div>
      </div>

      <AdvancedSection contents={[t('backup.max_gb'), t('backup.max_days'), t('backup.format'), t('backup.compression'), ...(form.location === 'external' ? [] : [t('backup.local_storage_path')])]}>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t('backup.max_gb')} hint={t('backup.unlimited_helper')} tooltip={t('backup.tip_retention_rules')}>
            <NumberInput value={form.maxKeepBytes} onCommit={form.setMaxKeepBytes} min={0} />
          </Field>
          <Field label={t('backup.max_days')} hint={t('backup.unlimited_helper')}>
            <NumberInput value={form.maxKeepDays} onCommit={form.setMaxKeepDays} min={0} />
          </Field>
          <Field label={t('backup.format')} tooltip={t('backup.tip_archive_format')}>
            <select value={form.format} onChange={(event) => form.setFormat(event.target.value as typeof form.format)} className={INPUT_CLASS}>
              <option value="zip">ZIP</option>
              <option value="tar.gz">TAR.GZ</option>
              <option value="7z">7Z</option>
            </select>
          </Field>
          {form.location !== 'external' && (
            <Field label={t('backup.local_storage_path')} hint={t('backup.local_storage_path_hint')}>
              <input value={form.storagePath} onChange={(event) => form.setStoragePath(event.target.value)} className={INPUT_CLASS} placeholder={t('backup.default_destination')} />
            </Field>
          )}
          <Field label={t('backup.compression_mode')} tooltip={t('backup.tip_compression_level')}>
            <select value={form.compressionMode} onChange={(event) => form.setCompressionMode(event.target.value as typeof form.compressionMode)} className={INPUT_CLASS}>
              <option value="preset">{t('backup.compression_mode_preset')}</option>
              <option value="custom">{t('backup.compression_mode_custom')}</option>
            </select>
          </Field>
          {form.compressionMode === 'preset' ? (
            <Field label={t('backup.compression')}>
              <select value={form.compressionPreset} onChange={(event) => form.setCompressionPreset(event.target.value as BackupCompressionPreset)} className={INPUT_CLASS}>
                {PRESETS.map((preset) => <option key={preset} value={preset}>{t(`backup.compression_preset_${preset}`)}</option>)}
              </select>
            </Field>
          ) : (
            <Field label={`${t('backup.compression_level')}: ${form.compressionLevel}`}>
              <input type="range" min={0} max={9} value={form.compressionLevel} onChange={(event) => form.setCompressionLevel(Number(event.target.value))} className="min-h-11 w-full accent-pink-500" />
            </Field>
          )}
        </div>
      </AdvancedSection>
    </div>
  )
}
