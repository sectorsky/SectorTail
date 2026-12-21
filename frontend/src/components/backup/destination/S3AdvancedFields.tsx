'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Advanced S3-compatible provider presets and connection configuration fields (Path-Style, SSL, storage class, multipart).
 * JA: S3 互換プロバイダプリセット（AWS / R2 / MinIO / Wasabi / Backblaze B2）および詳細接続設定フォーム。
 */

import { useState } from 'react'
import { ChevronDown, ChevronRight, SlidersHorizontal } from 'lucide-react'

import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import { INPUT } from './DestinationFormPrimitives'

interface S3AdvancedFieldsProps {
  credentials: Record<string, any>
  onCredentialsChange: (patch: Record<string, any>) => void
}

const S3_PROVIDERS = [
  { id: 'aws', endpoint: '', region: 'us-east-1', pathStyle: false, labelKey: 's3.preset_aws' },
  { id: 'r2', endpoint: 'https://<account_id>.r2.cloudflarestorage.com', region: 'auto', pathStyle: true, labelKey: 's3.preset_r2' },
  { id: 'minio', endpoint: 'https://minio.example.local:9000', region: 'us-east-1', pathStyle: true, labelKey: 's3.preset_minio' },
  { id: 'wasabi', endpoint: 'https://s3.wasabisys.com', region: 'us-east-1', pathStyle: false, labelKey: 's3.preset_wasabi' },
  { id: 'b2', endpoint: 'https://s3.us-west-004.backblazeb2.com', region: 'us-west-004', pathStyle: false, labelKey: 's3.preset_b2' },
] as const

const STORAGE_CLASSES = ['', 'STANDARD', 'STANDARD_IA', 'ONEZONE_IA', 'GLACIER_IR'] as const

export default function S3AdvancedFields({ credentials, onCredentialsChange }: S3AdvancedFieldsProps) {
  const { t } = useI18n()
  const [open, setOpen] = useState<boolean>(() =>
    Boolean(
      credentials.force_path_style ||
        credentials.addressing_style === 'path' ||
        credentials.verify_ssl === false ||
        credentials.storage_class ||
        credentials.multipart_threshold_mb,
    ),
  )

  const applyPreset = (preset: (typeof S3_PROVIDERS)[number]) => {
    onCredentialsChange({
      endpoint_url: preset.endpoint,
      region: preset.region,
      force_path_style: preset.pathStyle,
      addressing_style: preset.pathStyle ? 'path' : 'auto',
    })
  }

  return (
    <div className="md:col-span-2 overflow-hidden rounded-2xl border border-pastel-blue/30 bg-white/60 dark:border-dream-border dark:bg-dream-surface/40">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between px-3.5 py-2.5 text-xs font-bold text-gray-600 transition-colors hover:bg-pastel-blue/10 dark:text-gray-200"
      >
        <span className="flex items-center gap-1.5">
          <SlidersHorizontal size={13} className="text-pastel-blue dark:text-dream-neon-blue" />
          <span>{t('s3.advanced_options')}</span>
        </span>
        {open ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
      </button>

      {open && (
        <div className="space-y-3 border-t border-pastel-blue/20 p-3.5 dark:border-dream-border">
          <div>
            <p className="mb-1.5 text-[11px] font-bold text-gray-500 dark:text-gray-400">{t('s3.provider_presets')}</p>
            <div className="flex flex-wrap gap-1.5">
              {S3_PROVIDERS.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => applyPreset(p)}
                  className="rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 text-[11px] font-bold text-gray-700 hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200"
                >
                  {t(p.labelKey)}
                </button>
              ))}
            </div>
          </div>

          <div className="grid gap-3 md:grid-cols-2">
            <div>
              <span className="mb-1 flex items-center gap-1 text-xs font-bold text-gray-500 dark:text-gray-300">
                <span>{t('s3.storage_class')}</span>
                <Tooltip text={t('s3.tip_storage_class')} />
              </span>
              <select
                value={credentials.storage_class || ''}
                onChange={(e) => onCredentialsChange({ storage_class: e.target.value })}
                className={INPUT}
              >
                {STORAGE_CLASSES.map((sc) => (
                  <option key={sc || 'default'} value={sc}>
                    {sc || t('s3.storage_class_default')}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <span className="mb-1 flex items-center gap-1 text-xs font-bold text-gray-500 dark:text-gray-300">
                <span>{t('s3.multipart_threshold_mb')}</span>
                <Tooltip text={t('s3.tip_multipart_threshold_mb')} />
              </span>
              <input
                type="number"
                min={5}
                max={5120}
                value={credentials.multipart_threshold_mb ?? ''}
                onChange={(e) =>
                  onCredentialsChange({
                    multipart_threshold_mb: e.target.value === '' ? undefined : Number(e.target.value),
                  })
                }
                placeholder="16"
                className={INPUT}
              />
            </div>

            <label className="flex cursor-pointer items-center gap-2 text-xs font-bold text-gray-700 dark:text-gray-200">
              <input
                type="checkbox"
                checked={Boolean(credentials.force_path_style || credentials.addressing_style === 'path')}
                onChange={(e) =>
                  onCredentialsChange({
                    force_path_style: e.target.checked,
                    addressing_style: e.target.checked ? 'path' : 'auto',
                  })
                }
                className="h-4 w-4 rounded accent-pink-500"
              />
              <span>{t('s3.force_path_style')}</span>
              <Tooltip text={t('s3.tip_force_path_style')} />
            </label>

            <label className="flex cursor-pointer items-center gap-2 text-xs font-bold text-gray-700 dark:text-gray-200">
              <input
                type="checkbox"
                checked={credentials.verify_ssl !== false}
                onChange={(e) => onCredentialsChange({ verify_ssl: e.target.checked })}
                className="h-4 w-4 rounded accent-pink-500"
              />
              <span>{t('s3.verify_ssl')}</span>
              <Tooltip variant="warning" text={t('s3.tip_verify_ssl')} />
            </label>
          </div>
        </div>
      )}
    </div>
  )
}
