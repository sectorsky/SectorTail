'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Personal account security card offering self effective-permission inspection and JSON account data export.
 * JA: ログイン中ユーザー自身の実効権限インスペクタおよび JSON アカウントデータ出力を提供するカード。
 */

import { useState } from 'react'
import { AnimatePresence } from 'framer-motion'
import { Download, ShieldCheck } from 'lucide-react'
import toast from 'react-hot-toast'

import EffectivePermissionsModal from '@/components/security/EffectivePermissionsModal'
import { useI18n } from '@/contexts/I18nContext'
import { userApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

/**
 * EN: Render personal account tools for inspecting effective permissions and exporting account JSON.
 * JA: 実効権限の確認モーダル起動および個人アカウント情報の JSON エクスポートボタンを描画する。
 */
export default function PersonalAccountToolsCard() {
  const { t } = useI18n()
  const [inspectOpen, setInspectOpen] = useState(false)
  const [exporting, setExporting] = useState(false)

  const handleExport = async () => {
    setExporting(true)
    try {
      const res = await userApi.myDataExport()
      const blob = new Blob([JSON.stringify(res.data, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `sectortail-account-export-${new Date().toISOString().slice(0, 10)}.json`
      a.click()
      URL.revokeObjectURL(url)
      toast.success(t('security.data_export_success'))
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('security.data_export_error'), t))
    } finally {
      setExporting(false)
    }
  }

  return (
    <section className="card-puffy flex h-full flex-col justify-between space-y-4 p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-lg font-black text-gray-800 dark:text-white">
            <ShieldCheck size={18} className="text-pastel-blue dark:text-dream-neon-blue" />
            <span>{t('security.account_tools_title')}</span>
          </h2>
          <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">
            {t('security.account_tools_desc')}
          </p>
        </div>
      </div>

      <div className="flex flex-col gap-2.5 sm:flex-row sm:flex-wrap lg:flex-col">
        <button
          type="button"
          onClick={() => setInspectOpen(true)}
          className="btn-puffy inline-flex w-full items-center justify-center gap-2 px-4 py-2.5 text-xs font-black text-gray-700 sm:w-auto lg:w-full dark:text-white"
        >
          <ShieldCheck size={15} />
          <span>{t('security.inspect_my_permissions')}</span>
        </button>
        <button
          type="button"
          disabled={exporting}
          onClick={() => void handleExport()}
          className="btn-puffy btn-puffy-green inline-flex w-full items-center justify-center gap-2 px-4 py-2.5 text-xs font-black text-gray-800 sm:w-auto lg:w-full disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <Download size={15} />
          <span>{t('security.export_my_data')}</span>
        </button>
      </div>

      <AnimatePresence>
        {inspectOpen && (
          <EffectivePermissionsModal
            target={{ mode: 'self' }}
            onClose={() => setInspectOpen(false)}
          />
        )}
      </AnimatePresence>
    </section>
  )
}
