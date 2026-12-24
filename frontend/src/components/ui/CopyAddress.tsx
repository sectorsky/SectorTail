'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Address to hand to a friend, copied with one press. The home's own IP address stays covered until asked for.
 * JA: 友達に渡す接続先。1 回押すだけでコピーできる。自宅の IP アドレスは、求められるまで伏せておく。
 */
import { useEffect, useRef, useState } from 'react'
import { Check, Copy } from 'lucide-react'
import toast from 'react-hot-toast'
import { RevealButton } from '@/components/ui/PrivateAddress'
import { useI18n } from '@/contexts/I18nContext'
import { useRevealedAddress } from '@/hooks/useRevealedAddress'
import { copyTextSafe } from '@/lib/serverDetailFormat'
import { cn } from '@/lib/utils'

export default function CopyAddress({ address, label, className }: { address: string; label?: string; className?: string }) {
  const { t } = useI18n()
  const [copied, setCopied] = useState(false)
  const { isPrivate, hidden, shown, toggle } = useRevealedAddress(address)
  const timer = useRef<number | undefined>(undefined)
  useEffect(() => () => window.clearTimeout(timer.current), [])

  const copy = async () => {
    if (!(await copyTextSafe(address))) {
      toast.error(t('ui.copy_failed'))
      return
    }
    setCopied(true)
    toast.success(isPrivate ? t('ui.copied') : t('server_detail.address_copied', { address }))
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className={cn('flex flex-wrap items-center gap-2.5', className)}>
      <div className="min-w-0 flex-1 basis-52 rounded-2xl border-2 border-line bg-white px-4 py-2 dark:bg-well">
        {label && <span className="block text-xs font-bold text-gray-500 dark:text-gray-300">{label}</span>}
        <span className="flex flex-wrap items-center justify-between gap-x-2">
          <span className={cn('break-all tabular-nums text-lg font-bold text-gray-800 dark:text-white', !hidden && 'select-all')}>{shown}</span>
          {isPrivate && <RevealButton hidden={hidden} onClick={toggle} />}
        </span>
      </div>
      <button type="button" onClick={() => void copy()} className="btn-puffy inline-flex min-h-12 items-center gap-2 px-5 text-sm">
        {copied ? <Check size={17} aria-hidden="true" /> : <Copy size={17} aria-hidden="true" />}
        {copied ? t('ui.copied') : t('ui.copy')}
      </button>
    </div>
  )
}
