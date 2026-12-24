'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Text that may contain the home's IP address, with a button to show the covered part.
 * JA: 自宅の IP アドレスを含むことがある文字列。伏せた部分を表示するボタンを添える。
 */
import { Eye, EyeOff } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { useRevealedAddress } from '@/hooks/useRevealedAddress'

export function RevealButton({ hidden, onClick }: { hidden: boolean; onClick: () => void }) {
  const { t } = useI18n()
  const Icon = hidden ? Eye : EyeOff
  return (
    <button type="button" onClick={onClick} className="inline-flex min-h-9 shrink-0 items-center gap-1.5 rounded-xl px-2.5 text-sm font-bold text-blue-700 hover:bg-pastel-blue/30 dark:text-dream-neon-blue dark:hover:bg-dream-border/50">
      <Icon size={16} aria-hidden="true" /> {t(hidden ? 'ui.show_address' : 'ui.hide_address')}
    </button>
  )
}

export default function PrivateAddress({ text }: { text: string }) {
  const { isPrivate, hidden, shown, toggle } = useRevealedAddress(text)
  if (!isPrivate) return <>{text}</>
  return (
    <span className="inline-flex flex-wrap items-center gap-x-1">
      <span>{shown}</span>
      <RevealButton hidden={hidden} onClick={toggle} />
    </span>
  )
}
