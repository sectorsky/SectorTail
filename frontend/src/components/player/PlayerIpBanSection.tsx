'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Java Edition IP ban management section displaying banned-ips.json records with add and unban actions.
 * JA: Java 版専用の IP BAN 管理セクション（banned-ips.json の一覧表示・IP BAN 追加・解除）。
 */

import { useState } from 'react'
import { Globe, ShieldBan } from 'lucide-react'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import { useI18n } from '@/contexts/I18nContext'

export interface BannedIpEntry {
  ip: string
  created?: string
  source?: string
  expires?: string
  reason?: string
}

interface PlayerIpBanSectionProps {
  supported: boolean
  bannedIps: BannedIpEntry[]
  canBan: boolean
  onBanIp: (ip: string, reason: string) => Promise<void>
  onUnbanIp: (ip: string) => Promise<void>
}

export default function PlayerIpBanSection({
  supported,
  bannedIps,
  canBan,
  onBanIp,
  onUnbanIp,
}: PlayerIpBanSectionProps) {
  const { t } = useI18n()
  const [ipInput, setIpInput] = useState('')
  const [reasonInput, setReasonInput] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [pendingUnbanIp, setPendingUnbanIp] = useState<string | null>(null)

  if (!supported) {
    return (
      <div className="mt-6 rounded-xl border border-pastel-blue/25 bg-pastel-blue/5 p-3.5 text-xs font-semibold text-gray-500 dark:border-dream-border/50 dark:bg-dream-bg/50 dark:text-gray-400">
        {t('players.ip_ban_unsupported')}
      </div>
    )
  }

  const handleAddBan = async (e: React.FormEvent) => {
    e.preventDefault()
    const targetIp = ipInput.trim()
    if (!targetIp || submitting) return
    setSubmitting(true)
    try {
      await onBanIp(targetIp, reasonInput.trim())
      setIpInput('')
      setReasonInput('')
    } finally {
      setSubmitting(false)
    }
  }

  const handleConfirmUnban = async () => {
    if (!pendingUnbanIp || submitting) return
    setSubmitting(true)
    try {
      await onUnbanIp(pendingUnbanIp)
      setPendingUnbanIp(null)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mt-6 space-y-3 border-t border-pastel-blue/25 pt-5 dark:border-dream-border/60">
      <div className="flex items-center gap-2">
        <Globe size={15} className="text-red-500 dark:text-red-400" />
        <h3 className="text-sm font-black text-gray-800 dark:text-white">{t('players.ip_ban_title')}</h3>
        <span className="rounded-full bg-red-100 px-2 py-0.5 font-mono text-[11px] font-bold text-red-700 dark:bg-red-900/40 dark:text-red-300">
          {bannedIps.length}
        </span>
      </div>

      {canBan && (
        <form onSubmit={handleAddBan} className="flex max-w-3xl flex-col gap-2 sm:flex-row">
          <input
            value={ipInput}
            onChange={(e) => setIpInput(e.target.value)}
            placeholder={t('players.ip_placeholder')}
            className="min-w-0 rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 font-mono text-sm font-semibold focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white sm:w-52 sm:flex-none"
          />
          <input
            value={reasonInput}
            onChange={(e) => setReasonInput(e.target.value)}
            placeholder={t('players.reason_placeholder')}
            maxLength={100}
            className="min-w-0 flex-1 rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm font-semibold focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
          />
          <button
            type="submit"
            disabled={!ipInput.trim() || submitting}
            className="btn-puffy btn-puffy-pink flex shrink-0 items-center justify-center gap-1.5 rounded-xl! px-4! py-2! text-xs font-bold text-gray-800! disabled:opacity-45"
          >
            <ShieldBan size={13} />
            <span>{t('players.ban_ip_btn')}</span>
          </button>
        </form>
      )}

      {bannedIps.length === 0 ? (
        <p className="py-4 text-center text-xs font-semibold text-gray-400 dark:text-gray-500">
          {t('players.ip_ban_empty')}
        </p>
      ) : (
        <div className="grid grid-cols-1 gap-2 lg:grid-cols-2">
          {bannedIps.map((entry) => (
            <div
              key={entry.ip}
              className="flex items-center justify-between gap-2 rounded-xl border border-red-200/60 bg-red-50 px-4 py-2.5 transition hover:bg-red-100/70 dark:border-red-800/40 dark:bg-red-900/20 dark:hover:bg-red-900/30"
            >
              <div className="min-w-0 flex-1">
                <p className="break-all font-mono text-sm font-bold text-gray-800 dark:text-white">{entry.ip}</p>
                {entry.reason && (
                  <p className="break-words text-xs text-gray-500 dark:text-gray-300">
                    {t('players.ban_reason', { reason: entry.reason })}
                  </p>
                )}
              </div>
              {canBan && (
                <button
                  type="button"
                  onClick={() => setPendingUnbanIp(entry.ip)}
                  className="shrink-0 whitespace-nowrap rounded-xl bg-green-100 px-3 py-1.5 text-xs font-bold text-green-700 shadow-sm transition hover:bg-green-200 dark:bg-green-900/40 dark:text-green-300 dark:hover:bg-green-900/60"
                >
                  {t('players.unban_ip_btn')}
                </button>
              )}
            </div>
          ))}
        </div>
      )}

      <ConfirmActionModal
        open={Boolean(pendingUnbanIp)}
        tone="info"
        title={t('players.confirm_unban_ip_title', { ip: pendingUnbanIp ?? '' })}
        description={t('players.confirm_unban_ip_desc', { ip: pendingUnbanIp ?? '' })}
        confirmLabel={t('players.unban_ip_btn')}
        loading={submitting}
        onCancel={() => setPendingUnbanIp(null)}
        onConfirm={handleConfirmUnban}
      />
    </div>
  )
}
