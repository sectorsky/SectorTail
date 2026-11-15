'use client'

/**
 * EN: Global scheduler administration page (/admin/scheduler) for creating and triggering recurring tasks.
 * JA: 定期タスクの作成・管理および即時実行トリガーを提供する全体スケジューラー管理画面 (/admin/scheduler)。
 */

import { useEffect, useState, useCallback } from 'react'
import Link from 'next/link'
import { Calendar, Plus, Trash2, Settings, ToggleLeft, ToggleRight, Zap, FlaskConical } from 'lucide-react'
import toast from 'react-hot-toast'
import { motion, AnimatePresence } from 'framer-motion'

import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import SchedulerConfirmationsBanner from '@/components/scheduler/SchedulerConfirmationsBanner'
import Tooltip from '@/components/Tooltip'
import SchedulerProfileModal from '@/components/scheduler/SchedulerProfileModal'
import { useI18n } from '@/contexts/I18nContext'
import { schedulerApi, backupApi, serverApi } from '@/lib/api'
import { buildSchedulerLastRunLabel, buildSchedulerTriggerSummary } from '@/lib/schedulerUi'
import { extractErrorMessage, formatDate, langToBcp47 } from '@/lib/utils'
import type { SchedulerConfirmationItem } from '@/types'

const ICON_BUTTON = 'flex h-11 w-11 items-center justify-center rounded-2xl border border-white/60 bg-white/80 text-gray-500 shadow-sm transition hover:-translate-y-0.5 hover:bg-pastel-blue/20 dark:border-white/10 dark:bg-dream-bg/80 dark:text-gray-200 dark:hover:bg-dream-surface disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:translate-y-0 disabled:hover:bg-white/80 dark:disabled:hover:bg-dream-bg/80'

/**
 * EN: Global scheduler administration page component.
 * JA: 全体スケジューラー管理ページコンポーネント。
 */
export default function AdminSchedulerPage() {
  // EN: Retrieve current language and convert to BCP-47 locale for date formatting.
  // JA: 日付フォーマット用に現在の言語を取得し BCP-47 ロケールに変換。
  const { t, lang } = useI18n()
  const locale = langToBcp47(lang)
  const [profiles, setProfiles] = useState<any[]>([])
  const [servers, setServers] = useState<any[]>([])
  const [backupProfiles, setBackupProfiles] = useState<any[]>([])
  const [confirmations, setConfirmations] = useState<SchedulerConfirmationItem[]>([])
  const [actingConfId, setActingConfId] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [showModal, setShowModal] = useState(false)
  const [editProfile, setEditProfile] = useState<any | null>(null)
  /**
   * EN: In-flight execution flags keyed by profile ID to prevent rapid duplicate clicks.
   * JA: 多重クリック実行を防止するためのプロファイルID別実行中フラグ。
   */
  const [runningIds, setRunningIds] = useState<Record<string, boolean>>({})

  const load = useCallback(async () => {
    try {
      const [profileRes, serverRes, confRes] = await Promise.all([
        schedulerApi.listProfiles(),
        serverApi.list(),
        schedulerApi.listConfirmations({ status: 'pending' }).catch(() => ({ data: [] })),
      ])
      setProfiles(profileRes.data)
      setServers(serverRes.data)
      setConfirmations(Array.isArray(confRes.data) ? confRes.data : [])
      const backupProfileResults = await Promise.all(serverRes.data.map((server: any) => backupApi.listProfiles(server.id)))
      setBackupProfiles(backupProfileResults.flatMap((result) => result.data))
    } catch {
      toast.error(t('scheduler.load_error'))
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => { load() }, [load])

  const handleSaveProfile = async (data: any) => {
    try {
      if (editProfile) await schedulerApi.updateProfile(editProfile.id, data)
      else await schedulerApi.createProfile(data)
      toast.success(t('common.success'))
      setShowModal(false)
      load()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('common.error')))
    }
  }

  const handleDeleteProfile = async (id: string) => {
    if (!confirm(t('common.confirm'))) return
    try {
      await schedulerApi.deleteProfile(id)
      toast.success(t('common.success'))
      load()
    } catch {
      toast.error(t('common.error'))
    }
  }

  const toggleProfile = async (id: string) => {
    try {
      await schedulerApi.toggleProfile(id)
      load()
    } catch {
      toast.error(t('scheduler.toggle_error'))
    }
  }

  /**
   * EN: Immediate execution handler dispatching the target profile without altering its configured schedule.
   * JA: スケジュール設定を変更することなく対象プロファイルを即時実行するハンドラー。
   */
  const runNowProfile = async (id: string) => {
    if (runningIds[id]) return
    setRunningIds((cur) => ({ ...cur, [id]: true }))
    try {
      const res = await schedulerApi.runNow(id)
      const outcome = res?.data
      if (outcome?.status === 'awaiting_confirmation') {
        toast.success(t('scheduler.confirmation_requested'))
      } else if (outcome?.status === 'suppressed' && outcome?.reason) {
        toast(t(`scheduler.suppressed_reason_${outcome.reason}`))
      } else {
        toast.success(t('scheduler.run_now_queued'))
      }
      // EN: Delay reload briefly to allow backend execution status and last_run timestamp to update.
      // JA: バックエンドの実行ステータスと最終実行日時の更新を反映するため短時間遅延して再取得。
      setTimeout(() => { load() }, 600)
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('scheduler.run_now_failed')))
    } finally {
      // EN: Retain a brief UI lock to throttle duplicate clicks while task is queued on backend.
      // JA: バックエンド側でキューイング処理中の連打を抑制するためクライアント側ロックを一時維持。
      setTimeout(() => {
        setRunningIds((cur) => {
          const next = { ...cur }
          delete next[id]
          return next
        })
      }, 1500)
    }
  }

  const handleConfirmationDecision = async (confId: string, approve: boolean) => {
    if (actingConfId) return
    setActingConfId(confId)
    try {
      if (approve) {
        await schedulerApi.approveConfirmation(confId)
        toast.success(t('scheduler.confirmation_approved'))
      } else {
        await schedulerApi.rejectConfirmation(confId)
        toast.success(t('scheduler.confirmation_rejected'))
      }
      load()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('scheduler.confirmation_action_failed')))
    } finally {
      setActingConfId(null)
    }
  }

  return (
    <AppLayout requiredPermission="menu.scheduler.read" title={t('scheduler.title')}>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <Calendar size={20} className="text-yellow-500" />
            <h2 className="font-black text-gray-800 dark:text-white">{t('scheduler.title')} <span className="text-sm text-gray-400">{t('scheduler.scope_global')}</span></h2>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {/* EN: Dedicated navigation to the side-effect-free Dry-Run Test Console. / JA: 完全無副作用の独立テスト・シミュレーター画面への導線。 */}
            <div className="flex items-center gap-1.5">
              <Link
                href="/admin/scheduler/test"
                className="btn-puffy-violet flex items-center gap-2 rounded-2xl px-4 py-2.5 text-sm font-bold text-white shadow-btn transition hover:-translate-y-0.5"
              >
                <FlaskConical size={15} /> {t('scheduler.test_console.open_button')}
              </Link>
              <Tooltip text={t('scheduler.test_console.open_tooltip')} ariaLabel={t('scheduler.test_console.open_button')} />
            </div>
            <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={() => { setEditProfile(null); setShowModal(true) }} className="btn-puffy flex items-center gap-2 px-4 py-2.5 text-sm font-bold text-gray-700">
              <Plus size={14} /> {t('scheduler.create_profile')}
            </motion.button>
          </div>
        </div>

        <SchedulerConfirmationsBanner
          confirmations={confirmations}
          actingConfId={actingConfId}
          locale={locale}
          showServerName
          onDecision={handleConfirmationDecision}
        />

        {loading ? (
          <LoadingSpinner className="py-12" />
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {profiles.map((profile) => {
              const taskCount = JSON.parse(profile.tasks || '[]').length
              const isRunning = !!runningIds[profile.id]
              return (
                <div key={profile.id} className={`card-puffy flex flex-col p-5 ${!profile.is_enabled ? 'opacity-70' : ''}`}>
                  <div className="mb-3 flex items-start justify-between gap-3">
                    <h3 className="truncate font-bold text-gray-800 dark:text-white">{profile.name}</h3>
                    <div className="flex flex-wrap justify-end gap-2">
                      <button
                        onClick={() => runNowProfile(profile.id)}
                        disabled={isRunning}
                        className={`${ICON_BUTTON} text-amber-500 hover:bg-amber-50 dark:text-amber-300 dark:hover:bg-amber-500/10`}
                        title={t('scheduler.run_now_title')}
                        aria-label={t('scheduler.run_now')}
                      >
                        {isRunning ? (
                          <motion.span
                            animate={{ rotate: 360 }}
                            transition={{ repeat: Infinity, duration: 1.2, ease: 'linear' }}
                            className="inline-flex"
                          >
                            <Zap size={18} />
                          </motion.span>
                        ) : (
                          <Zap size={18} />
                        )}
                      </button>
                      <Link
                        href={`/admin/scheduler/test?profileId=${encodeURIComponent(profile.id)}`}
                        className={`${ICON_BUTTON} text-violet-500 hover:bg-violet-50 dark:text-violet-300 dark:hover:bg-violet-500/10`}
                        title={t('scheduler.test_console.test_this_profile')}
                        aria-label={t('scheduler.test_console.test_this_profile')}
                      >
                        <FlaskConical size={18} />
                      </Link>
                      <button onClick={() => toggleProfile(profile.id)} className={`${ICON_BUTTON} ${profile.is_enabled ? 'text-emerald-500 hover:bg-emerald-50 dark:text-emerald-300 dark:hover:bg-emerald-500/10' : ''}`} title={profile.is_enabled ? t('scheduler.disable_title') : t('scheduler.enable_title')}>
                        {profile.is_enabled ? <ToggleRight size={24} /> : <ToggleLeft size={24} />}
                      </button>
                      <button onClick={() => { setEditProfile(profile); setShowModal(true) }} className={ICON_BUTTON} title={t('common.edit')}><Settings size={18} /></button>
                      <button onClick={() => handleDeleteProfile(profile.id)} className={`${ICON_BUTTON} text-red-400 hover:bg-red-50 dark:text-red-300 dark:hover:bg-red-500/10`} title={t('common.delete')}><Trash2 size={18} /></button>
                    </div>
                  </div>
                  <div className="mb-4 flex-1 space-y-2 text-xs text-gray-500">
                    <p className="inline-block rounded-2xl bg-pastel-blue/20 px-3 py-2 font-mono dark:bg-dream-bg dark:text-gray-200">{buildSchedulerTriggerSummary(t, profile.trigger_type, profile.trigger_config)}</p>
                    <p>{t('scheduler.task_count', { count: taskCount })}</p>
                    <p>{buildSchedulerLastRunLabel(t, profile.last_run, (v) => formatDate(v, 'Asia/Tokyo', locale))}</p>
                  </div>
                </div>
              )
            })}
            {profiles.length === 0 && (
              <div className="col-span-full rounded-3xl border-2 border-dashed border-pastel-blue/30 py-10 text-center text-gray-400 dark:border-dream-border">
                {t('scheduler.no_profiles')}
              </div>
            )}
          </div>
        )}
      </div>

      <AnimatePresence>
        {showModal && <SchedulerProfileModal profile={editProfile} servers={servers} backupProfiles={backupProfiles} onSave={handleSaveProfile} onClose={() => setShowModal(false)} />}
      </AnimatePresence>
    </AppLayout>
  )
}
