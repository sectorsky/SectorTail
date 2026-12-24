'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: What this account can do, and a copy of the data stored about it.
 * JA: このアカウントにできることの確認と、保存されている自分のデータの書き出し。
 */
import { useState } from 'react'
import { Download, ShieldCheck, UserRound } from 'lucide-react'
import toast from 'react-hot-toast'
import EffectivePermissionsModal, { type EffectivePermissionsTarget } from '@/components/security/EffectivePermissionsModal'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { userApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

const SELF: EffectivePermissionsTarget = { mode: 'self' }

export default function PersonalAccountToolsCard() {
  const { t } = useI18n()
  const [inspecting, setInspecting] = useState(false)
  const [exporting, setExporting] = useState(false)

  const exportData = async () => {
    setExporting(true)
    try {
      const { data } = await userApi.myDataExport()
      const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }))
      const link = document.createElement('a')
      link.href = url
      link.download = `sectortail-account-export-${new Date().toISOString().slice(0, 10)}.json`
      link.click()
      URL.revokeObjectURL(url)
      toast.success(t('security.data_export_success'))
    } catch (err) {
      toast.error(extractErrorMessage(err, t('security.data_export_error'), t))
    } finally {
      setExporting(false)
    }
  }

  return (
    <SectionCard title={t('security.account_tools_title')} icon={UserRound} description={t('security.account_tools_desc')}>
      <div className="flex flex-wrap gap-2.5">
        <button type="button" onClick={() => setInspecting(true)} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm"><ShieldCheck size={17} aria-hidden="true" /> {t('security.inspect_my_permissions')}</button>
        <button type="button" disabled={exporting} onClick={() => void exportData()} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50"><Download size={17} aria-hidden="true" /> {t('security.export_my_data')}</button>
      </div>
      <EffectivePermissionsModal target={inspecting ? SELF : null} onClose={() => setInspecting(false)} />
    </SectionCard>
  )
}
