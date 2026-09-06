'use client'
import { useEffect, useState, useCallback } from 'react'
import { useParams } from 'next/navigation'
import { Calendar, Plus, Trash2, Settings, ToggleLeft, ToggleRight, Zap } from 'lucide-react'
import toast from 'react-hot-toast'
import { motion, AnimatePresence } from 'framer-motion'

import AppLayout from '@/components/layout/AppLayout'
import BackButton from '@/components/BackButton'
import LoadingSpinner from '@/components/LoadingSpinner'
import SchedulerProfileModal from '@/components/scheduler/SchedulerProfileModal'
import { useI18n } from '@/contexts/I18nContext'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'
import { schedulerApi, backupApi } from '@/lib/api'
import { buildSchedulerLastRunLabel, buildSchedulerTriggerSummary } from '@/lib/schedulerUi'
import { extractErrorMessage, formatDate, langToBcp47 } from '@/lib/utils'
// [今回追加] スケジューラ機能単位権限 (write / execute) による UI 表示制御。
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'

const ICON_BUTTON = 'flex h-11 w-11 items-center justify-center rounded-2xl border border-white/60 bg-white/80 text-gray-500 shadow-sm transition hover:-translate-y-0.5 hover:bg-pastel-blue/20 dark:border-white/10 dark:bg-dream-bg/80 dark:text-gray-200 dark:hover:bg-dream-surface disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:translate-y-0 disabled:hover:bg-white/80 dark:disabled:hover:bg-dream-bg/80'

/**
 * [今回修正 — 修正3] サーバー単位スケジューラ画面でも、プロファイルカードに
 * 「今すぐ実行」ボタンを追加。`schedulerApi.runNow` は全体 / サーバー単位を
 * 区別しない (profile_id 指定) ため、グローバル管理画面と同じ実装で扱える。
 */
export default function ServerSchedulerPage() {
  // [改修 i18n] lang を取り出し、日付フォーマットのロケールに反映する。
  const { t, lang } = useI18n()
  // [今回修正] 3 セグメントコード対応のため共通ユーティリティで変換
  const locale = langToBcp47(lang)
  const params = useParams()
  const serverId = params.id as string
  // [改修①] ページタイトルを「サーバー名 - ページ名」形式で表示する
  // (i18n キー common.server_page_title を使用)。
  const { title: pageTitle } = useServerPageTitle(serverId, 'scheduler.title')
  // [改修①] サーバー依存権限は対象サーバー単位で評価し、個別 deny をロールより優先。
  const { hasServerPermission } = useAuth()
  const canSchedWrite   = hasServerPermission(PERM.SCHEDULER_WRITE, serverId)
  const canSchedExecute = hasServerPermission(PERM.SCHEDULER_EXECUTE, serverId)
  const [profiles, setProfiles] = useState<any[]>([])
  const [backupProfiles, setBackupProfiles] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [showModal, setShowModal] = useState(false)
  const [editProfile, setEditProfile] = useState<any | null>(null)
  /** profile.id ごとの「今すぐ実行」実行中フラグ。多重クリック防止に使う。 */
  const [runningIds, setRunningIds] = useState<Record<string, boolean>>({})

  const load = useCallback(async () => {
    try {
      const [profileRes, backupRes] = await Promise.all([schedulerApi.listProfiles(serverId), backupApi.listProfiles(serverId)])
      setProfiles(profileRes.data)
      setBackupProfiles(backupRes.data)
    } catch {
      toast.error(t('scheduler.load_error'))
    } finally {
      setLoading(false)
    }
  }, [serverId, t])

  useEffect(() => { load() }, [load])

  const handleSaveProfile = async (data: any) => {
    try {
      if (editProfile) await schedulerApi.updateProfile(editProfile.id, data)
      else await schedulerApi.createProfile(data, serverId)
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
   * 「今すぐ実行」ハンドラ。
   * 開始時刻や cron 条件を無視して、対象プロファイルを 1 回だけ即時実行する。
   * 通常スケジュール定義 (cron / run_at / is_enabled 等) には一切手を加えない。
   */
  const runNowProfile = async (id: string) => {
    if (runningIds[id]) return
    setRunningIds((cur) => ({ ...cur, [id]: true }))
    try {
      await schedulerApi.runNow(id)
      toast.success(t('scheduler.run_now_queued'))
      setTimeout(() => { load() }, 800)
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('scheduler.run_now_failed')))
    } finally {
      setTimeout(() => {
        setRunningIds((cur) => {
          const next = { ...cur }
          delete next[id]
          return next
        })
      }, 1500)
    }
  }

  return (
    <AppLayout requiredPermission="server.scheduler.read" title={pageTitle}>
      <div className="space-y-6">
        <BackButton serverId={serverId} />
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <Calendar size={20} className="text-yellow-500" />
            <h2 className="font-black text-gray-800 dark:text-white">{t('scheduler.title')}</h2>
          </div>
          {/* [今回追加] プロファイル作成は server.scheduler.write 権限保持時のみ表示 */}
          {canSchedWrite && (
            <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={() => { setEditProfile(null); setShowModal(true) }} className="btn-puffy flex items-center gap-2 px-4 py-2.5 text-sm font-bold text-gray-700">
              <Plus size={14} /> {t('scheduler.create_profile')}
            </motion.button>
          )}
        </div>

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
                      {/* [今回追加] 今すぐ実行は server.scheduler.execute 権限保持時のみ表示 */}
                      {canSchedExecute && (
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
                      )}
                      {/* [今回追加] 有効切替 / 編集 / 削除は server.scheduler.write 権限保持時のみ表示 */}
                      {canSchedWrite && (
                      <>
                      <button onClick={() => toggleProfile(profile.id)} className={`${ICON_BUTTON} ${profile.is_enabled ? 'text-emerald-500 hover:bg-emerald-50 dark:text-emerald-300 dark:hover:bg-emerald-500/10' : ''}`} title={profile.is_enabled ? t('scheduler.disable_title') : t('scheduler.enable_title')}>
                        {profile.is_enabled ? <ToggleRight size={24} /> : <ToggleLeft size={24} />}
                      </button>
                      <button onClick={() => { setEditProfile(profile); setShowModal(true) }} className={ICON_BUTTON} title={t('common.edit')}><Settings size={18} /></button>
                      <button onClick={() => handleDeleteProfile(profile.id)} className={`${ICON_BUTTON} text-red-400 hover:bg-red-50 dark:text-red-300 dark:hover:bg-red-500/10`} title={t('common.delete')}><Trash2 size={18} /></button>
                      </>
                      )}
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
        {showModal && <SchedulerProfileModal profile={editProfile} serverId={serverId} servers={[]} backupProfiles={backupProfiles} onSave={handleSaveProfile} onClose={() => setShowModal(false)} />}
      </AnimatePresence>
    </AppLayout>
  )
}
