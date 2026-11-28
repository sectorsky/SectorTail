'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: System update rollback and emergency CLI recovery guide card component.
 * JA: システムアップデートのロールバック実行および緊急 CLI 復旧手順を案内するカードコンポーネント。
 */
import { useState } from 'react'
import { Check, ChevronDown, Copy, History, RotateCcw, ShieldCheck, Terminal } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import type { SystemUpdateCheckResponse } from '@/types'

/**
 * EN: Props for RollbackRecoveryCard component.
 * JA: RollbackRecoveryCard コンポーネントのプロパティ定義。
 */
interface RollbackRecoveryCardProps {
  /**
   * EN: Update state containing rollback snapshot availability.
   * JA: ロールバックスナップショットの存在状態を含む更新情報。
   */
  info: SystemUpdateCheckResponse | null
  /**
   * EN: Whether an update or rollback task is currently running.
   * JA: アップデートまたはロールバックが実行中かどうか。
   */
  isBusy: boolean
  /**
   * EN: Callback requesting confirmation before initiating rollback.
   * JA: ロールバック実行の確認を要求するコールバック。
   */
  onRequestRollback: () => void
}

async function copyTextSafe(text: string): Promise<boolean> {
  try {
    if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
      return true
    }
  } catch {
    // EN: Fall back to document.execCommand when Clipboard API is blocked over HTTP LAN origins.
    // JA: LAN IP（HTTP）等で Clipboard API が拒否された場合は execCommand フォールバックを使用する。
  }

  try {
    if (typeof document === 'undefined') return false
    const ta = document.createElement('textarea')
    ta.value = text
    ta.setAttribute('readonly', 'true')
    ta.style.position = 'fixed'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    ta.select()
    const ok = document.execCommand('copy')
    document.body.removeChild(ta)
    return ok
  } catch {
    return false
  }
}

export default function RollbackRecoveryCard({
  info,
  isBusy,
  onRequestRollback,
}: RollbackRecoveryCardProps) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const [copiedId, setCopiedId] = useState<'linux' | 'windows' | null>(null)
  const [showCliGuide, setShowCliGuide] = useState(false)

  const isContainer = Boolean(info?.is_container)
  const canRollback = !isContainer && Boolean(info?.can_rollback && info?.last_backup_version)

  const handleCopy = async (id: 'linux' | 'windows', command: string) => {
    const ok = await copyTextSafe(command)
    if (ok) {
      setCopiedId(id)
      toast.success(t('update.cli.copied'))
      setTimeout(() => {
        setCopiedId((prev) => (prev === id ? null : prev))
      }, 2000)
    } else {
      toast.error(t('common.error'))
    }
  }

  return (
    <section className="card-puffy p-6 space-y-6">
      <div className="space-y-1">
        <div className="flex items-center gap-2">
          <History size={22} className="text-purple-500 dark:text-dream-neon-purple flex-shrink-0" />
          <h2 className="text-lg font-black text-gray-800 dark:text-white">
            {t('update.rollback.title')}
          </h2>
        </div>
        <p className="text-xs font-semibold text-gray-500 dark:text-gray-400">
          {t('update.rollback.desc')}
        </p>
      </div>

      {/* EN: Rollback initiation from Web UI. JA: Web UI からのロールバック実行。 */}
      <div className="rounded-3xl border border-pastel-purple/50 dark:border-dream-border bg-pastel-purple/15 dark:bg-dream-bg/60 p-5 space-y-4">
        <div className="flex items-center gap-2 text-xs font-bold text-gray-600 dark:text-gray-300">
          <ShieldCheck size={15} className="text-emerald-600 dark:text-dream-neon-green flex-shrink-0" />
          <span>{t('update.rollback.safe_data_notice')}</span>
        </div>

        {isContainer ? (
          <div className="rounded-2xl border border-pastel-blue/60 dark:border-dream-neon-blue/40 bg-pastel-blue/15 dark:bg-dream-neon-blue/10 px-4 py-3 text-xs font-semibold text-gray-700 dark:text-gray-200">
            {t('update.container.rollback_disabled_desc')}
          </div>
        ) : canRollback && info?.last_backup_version ? (
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1">
              <p className="text-xs font-black uppercase tracking-wider text-gray-400">
                {t('update.rollback.available_label')}
              </p>
              <p className="text-lg font-black text-gray-800 dark:text-white">
                v{info.last_backup_version}
              </p>
              {info.last_backup_at && (
                <p className="text-xs font-semibold text-gray-500 dark:text-gray-400">
                  {t('update.rollback.backup_created_at', {
                    time: formatDateTZ(info.last_backup_at),
                  })}
                </p>
              )}
            </div>

            <button
              type="button"
              onClick={onRequestRollback}
              disabled={isBusy}
              className="btn-puffy btn-puffy-violet inline-flex items-center gap-2 px-5 py-3 text-sm font-black text-gray-800 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <RotateCcw size={16} />
              <span>{t('update.rollback.btn')}</span>
            </button>
          </div>
        ) : (
          <div className="rounded-2xl bg-white/70 dark:bg-dream-surface/70 px-4 py-3 text-xs font-semibold text-gray-500 dark:text-gray-400">
            {t('update.rollback.no_backup')}
          </div>
        )}
      </div>

      {/* EN: Collapsible CLI emergency recovery guide for bare-metal troubleshooting without breaking beginner calm.
          JA: ベアメタル運用向けの折りたたみ式 CLI 緊急復旧コマンド案内セクション。 */}
      {!isContainer && (
        <div className="rounded-3xl border border-pastel-blue/40 dark:border-dream-border bg-white/80 dark:bg-dream-bg/70 p-4 sm:p-5 space-y-3 shadow-sm">
          <button
            type="button"
            onClick={() => setShowCliGuide(prev => !prev)}
            aria-expanded={showCliGuide}
            className="w-full flex items-center justify-between gap-2 text-left"
          >
            <span className="flex items-center gap-2">
              <Terminal size={18} className="text-blue-500 dark:text-dream-neon-blue flex-shrink-0" />
              <span className="text-sm font-black text-gray-800 dark:text-white">{t('update.cli.title')}</span>
            </span>
            <ChevronDown
              size={16}
              className={`text-gray-400 transition-transform duration-200 ${showCliGuide ? 'rotate-180' : ''}`}
            />
          </button>

          {showCliGuide && (
            <div className="space-y-3 pt-1">
              <p className="text-xs font-semibold leading-relaxed text-gray-600 dark:text-gray-300">
                {t('update.cli.desc')}
              </p>

              <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-1">
                {/* Linux / Termux */}
                <div className="rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-pastel-blue/10 dark:bg-dream-surface p-3.5 space-y-2">
                  <p className="text-xs font-black text-gray-600 dark:text-gray-300">{t('update.cli.linux_label')}</p>
                  <div className="flex items-center justify-between gap-2 rounded-xl bg-gray-900 dark:bg-dream-bg px-3 py-2">
                    <code className="font-mono text-xs font-bold text-green-300 select-all">bash rollback.sh</code>
                    <button
                      type="button"
                      onClick={() => void handleCopy('linux', 'bash rollback.sh')}
                      title={t('update.cli.copy_btn')}
                      className="inline-flex items-center gap-1 rounded-lg bg-white/15 hover:bg-white/25 px-2.5 py-1 text-[11px] font-bold text-white transition-colors"
                    >
                      {copiedId === 'linux' ? <Check size={13} /> : <Copy size={13} />}
                      <span>{copiedId === 'linux' ? t('update.cli.copied_short') : t('update.cli.copy_btn')}</span>
                    </button>
                  </div>
                </div>

                {/* Windows */}
                <div className="rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-pastel-blue/10 dark:bg-dream-surface p-3.5 space-y-2">
                  <p className="text-xs font-black text-gray-600 dark:text-gray-300">{t('update.cli.windows_label')}</p>
                  <div className="flex items-center justify-between gap-2 rounded-xl bg-gray-900 dark:bg-dream-bg px-3 py-2">
                    <code className="font-mono text-xs font-bold text-green-300 select-all">rollback.bat</code>
                    <button
                      type="button"
                      onClick={() => void handleCopy('windows', 'rollback.bat')}
                      title={t('update.cli.copy_btn')}
                      className="inline-flex items-center gap-1 rounded-lg bg-white/15 hover:bg-white/25 px-2.5 py-1 text-[11px] font-bold text-white transition-colors"
                    >
                      {copiedId === 'windows' ? <Check size={13} /> : <Copy size={13} />}
                      <span>{copiedId === 'windows' ? t('update.cli.copied_short') : t('update.cli.copy_btn')}</span>
                    </button>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  )
}
