'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Blocks by IP address, for people who come back under another name.
 * JA: 名前を変えて参加し直す人のための、IP アドレスによる参加禁止。
 */
import { useState } from 'react'
import { ShieldBan } from 'lucide-react'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import AdvancedSection from '@/components/ui/AdvancedSection'
import { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import type { BannedIpEntry } from '@/hooks/usePlayerManagement'
import { cn } from '@/lib/utils'

interface PlayerIpBanSectionProps {
  supported: boolean
  bannedIps: BannedIpEntry[]
  canBan: boolean
  onBanIp: (ip: string, reason: string) => Promise<void>
  onUnbanIp: (ip: string) => Promise<void>
}

export default function PlayerIpBanSection({ supported, bannedIps, canBan, onBanIp, onUnbanIp }: PlayerIpBanSectionProps) {
  const { t } = useI18n()
  const [ip, setIp] = useState('')
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [unbanning, setUnbanning] = useState<string | null>(null)

  if (!supported) return <p className="text-sm text-gray-600 dark:text-gray-300">{t('players.ip_ban_unsupported')}</p>

  const run = async (work: () => Promise<void>) => {
    if (busy) return
    setBusy(true)
    try {
      await work()
    } finally {
      setBusy(false)
    }
  }

  return (
    <AdvancedSection title={t('players.ip_ban_title')} contents={[t('players.ip_ban_count', { count: bannedIps.length })]} forceOpen={bannedIps.length > 0}>
      {canBan && (
        <form
          onSubmit={(event) => {
            event.preventDefault()
            if (ip.trim()) void run(async () => { await onBanIp(ip.trim(), reason.trim()); setIp(''); setReason('') })
          }}
          className="flex flex-wrap gap-2.5"
        >
          <input value={ip} onChange={(event) => setIp(event.target.value)} aria-label={t('players.ip_placeholder')} placeholder={t('players.ip_placeholder')} className={cn(INPUT_CLASS, 'w-auto min-w-0 flex-1 basis-56')} />
          <input value={reason} onChange={(event) => setReason(event.target.value)} aria-label={t('players.reason_label')} placeholder={t('players.reason_placeholder')} maxLength={100} className={cn(INPUT_CLASS, 'w-auto min-w-0 flex-1 basis-56')} />
          <button type="submit" disabled={!ip.trim() || busy} className="btn-puffy btn-puffy-danger inline-flex min-h-11 items-center gap-2 px-5 text-sm disabled:opacity-50">
            <ShieldBan size={17} aria-hidden="true" /> {t('players.ban_ip_btn')}
          </button>
        </form>
      )}
      {bannedIps.length === 0 ? (
        <p className="py-3 text-center text-sm font-semibold text-gray-600 dark:text-gray-300">{t('players.ip_ban_empty')}</p>
      ) : (
        <ul className="space-y-2">
          {bannedIps.map((entry) => (
            <li key={entry.ip} className="flex flex-wrap items-center gap-3 rounded-2xl bg-white/70 px-4 py-2.5 dark:bg-dream-surface/70">
              <div className="min-w-0 flex-1">
                <p className="break-all font-mono text-sm font-bold text-gray-800 dark:text-white">{entry.ip}</p>
                {entry.reason && <p className="break-words text-sm text-gray-600 dark:text-gray-300">{t('players.ban_reason', { reason: entry.reason })}</p>}
              </div>
              {canBan && <button type="button" onClick={() => setUnbanning(entry.ip)} className="btn-plain min-h-11 px-4 text-sm">{t('players.unban_ip_btn')}</button>}
            </li>
          ))}
        </ul>
      )}
      <ConfirmActionModal
        open={unbanning !== null}
        tone="info"
        title={t('players.confirm_unban_ip_title', { ip: unbanning ?? '' })}
        description={t('players.confirm_unban_ip_desc', { ip: unbanning ?? '' })}
        confirmLabel={t('players.unban_ip_btn')}
        loading={busy}
        onCancel={() => setUnbanning(null)}
        onConfirm={() => { if (unbanning) void run(async () => { await onUnbanIp(unbanning); setUnbanning(null) }) }}
      />
    </AdvancedSection>
  )
}
