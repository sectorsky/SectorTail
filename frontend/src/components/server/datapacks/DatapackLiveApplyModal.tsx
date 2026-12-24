'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: After a datapack change on a running server, asks whether to apply it now or at the next restart.
 * JA: 起動中のサーバーでデータパックを変えたあとに、いま反映するか、次の再起動で反映するかを選ぶ。
 */
import { Terminal } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import Dialog from '@/components/ui/Dialog'
import { useI18n } from '@/contexts/I18nContext'
import type { LiveApplyPrompt } from '@/hooks/useServerDatapacks'

interface DatapackLiveApplyModalProps {
  prompt: LiveApplyPrompt | null
  loading: boolean
  onApplyNow: () => void
  onDefer: () => void
}

export default function DatapackLiveApplyModal({ prompt, loading, onApplyNow, onDefer }: DatapackLiveApplyModalProps) {
  const { t } = useI18n()
  const command = !prompt || prompt.action === 'reload' ? 'reload' : `datapack ${prompt.action} "file/${prompt.name || ''}"`

  return (
    <Dialog
      open={Boolean(prompt)}
      onClose={() => { if (!loading) onDefer() }}
      title={t('datapacks.live_modal_title')}
      description={t('datapacks.live_modal_desc')}
      footer={
        <>
          <button type="button" onClick={onDefer} disabled={loading} className="btn-plain min-h-11 flex-1 px-5 text-sm disabled:opacity-50">
            {t('datapacks.live_defer_btn')}
          </button>
          <button type="button" onClick={onApplyNow} disabled={loading} className="btn-puffy inline-flex min-h-11 flex-1 items-center justify-center gap-2 px-5 text-sm disabled:opacity-50">
            {loading ? <LoadingSpinner size="sm" hideText className="py-0" /> : <Terminal size={16} aria-hidden="true" />}
            {t('datapacks.live_apply_now_btn')}
          </button>
        </>
      }
    >
      <p className="mb-1.5 text-sm font-bold text-gray-700 dark:text-gray-100">{t('datapacks.live_command_label')}</p>
      <code className="block break-all rounded-2xl bg-pastel-blue/20 px-4 py-3 font-mono text-sm text-gray-800 dark:bg-dream-bg dark:text-gray-100">/{command}</code>
    </Dialog>
  )
}
