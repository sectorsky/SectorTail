'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Text that people paste somewhere else, such as a URL or a command, with a copy button.
 * JA: URL やコマンドなど、別の場所へ貼り付けて使う文字列と、コピーのボタン。
 */
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Check, Copy } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { copyTextSafe } from '@/lib/serverDetailFormat'

export default function CopyField({ label, value, hint }: { label: string; value: string; hint?: ReactNode }) {
  const { t } = useI18n()
  const [copied, setCopied] = useState(false)
  const timer = useRef<number | undefined>(undefined)
  useEffect(() => () => window.clearTimeout(timer.current), [])

  const copy = async () => {
    if (!(await copyTextSafe(value))) {
      toast.error(t('ui.copy_failed'))
      return
    }
    setCopied(true)
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div>
      <p className="mb-1.5 text-sm font-bold text-gray-700 dark:text-gray-100">{label}</p>
      <div className="flex items-stretch gap-2.5">
        <code className="min-w-0 flex-1 select-all [overflow-wrap:anywhere] rounded-2xl bg-pastel-blue/20 px-4 py-2.5 font-mono text-sm text-gray-800 dark:bg-dream-bg dark:text-gray-100">{value}</code>
        <button type="button" onClick={() => void copy()} className="btn-plain inline-flex min-h-11 shrink-0 items-center gap-2 px-4 text-sm">
          {copied ? <Check size={16} aria-hidden="true" /> : <Copy size={16} aria-hidden="true" />}
          <span aria-live="polite">{copied ? t('ui.copied') : t('ui.copy')}</span>
        </button>
      </div>
      {hint && <p className="mt-1.5 text-sm text-gray-600 dark:text-gray-300">{hint}</p>}
    </div>
  )
}
