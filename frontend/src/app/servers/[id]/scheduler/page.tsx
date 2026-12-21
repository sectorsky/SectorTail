'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server scheduler administration page (/servers/[id]/scheduler) with execution history, duplicate, and JSON exchange.
 * JA: サーバー単位の定期自動化管理に加え実行履歴、複製、および JSON 入出力を提供するスケジューラー画面 (/servers/[id]/scheduler)。
 */

import { useEffect, useRef, useState, useCallback } from 'react'
import Link from 'next/link'
import { useParams } from 'next/navigation'
import { Calendar, Plus, FlaskConical, History, Upload } from 'lucide-react'
import toast from 'react-hot-toast'
import { motion, AnimatePresence } from 'framer-motion'

import AppLayout from '@/components/layout/AppLayout'
import BackButton from '@/components/BackButton'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import SchedulerConfirmationsBanner from '@/components/scheduler/SchedulerConfirmationsBanner'
import SchedulerExecutionHistoryDrawer from '@/components/scheduler/SchedulerExecutionHistoryDrawer'
import SchedulerProfileCard from '@/components/scheduler/SchedulerProfileCard'
import SchedulerProfileModal from '@/components/scheduler/SchedulerProfileModal'
import SchedulerRunNowModal from '@/components/scheduler/SchedulerRunNowModal'
import Tooltip from '@/components/Tooltip'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'
import { schedulerApi, backupApi, serverApi } from '@/lib/api'
import { PERM } from '@/lib/permissions'
import { formatRunOutcomeError } from '@/lib/scheduler'
import { extractErrorMessage, langToBcp47, translateKeySafe } from '@/lib/utils'
import type { SchedulerConfirmationItem } from '@/types'

/**
 * EN: Server scheduler administration page component.
 * JA: サーバー個別スケジューラー管理ページコンポーネント。
 */
export default function ServerSchedulerPage() {
  const { t, lang } = useI18n()
  const locale = langToBcp47(lang)
  const params = useParams()
  const serverId = params.id as string
  const { title: pageTitle } = useServerPageTitle(serverId, 'scheduler.title')
  const { hasServerPermission } = useAuth()
  const canSchedWrite = hasServerPermission(PERM.SCHEDULER_WRITE, serverId)
  const canSchedExecute = hasServerPermission(PERM.SCHEDULER_EXECUTE, serverId)
  const [profiles, setProfiles] = useState<any[]>([])
  const [servers, setServers] = useState<any[]>([])
  const [backupProfiles, setBackupProfiles] = useState<any[]>([])
  const [confirmations, setConfirmations] = useState<SchedulerConfirmationItem[]>([])
  const [actingConfId, setActingConfId] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [showModal, setShowModal] = useState(false)
  const [editProfile, setEditProfile] = useState<any | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<any | null>(null)
  const [runNowTarget, setRunNowTarget] = useState<any | null>(null)
  const [historyTarget, setHistoryTarget] = useState<{ profileId?: string | null; name?: string } | null>(null)
  const [runningIds, setRunningIds] = useState<Record<string, boolean>>({})
  const importInputRef = useRef<HTMLInputElement>(null)

  const load = useCallback(async () => {
    try {
      const [profileRes, backupRes, confRes, srvRes] = await Promise.all([
        schedulerApi.listProfiles(serverId),
        backupApi.listProfiles(serverId),
        schedulerApi.listConfirmations({ server_id: serverId, status: 'pending' }).catch(() => ({ data: [] })),
        serverApi.list().catch(() => ({ data: [] })),
      ])
      setProfiles(profileRes.data)
      setBackupProfiles(backupRes.data)
      setConfirmations(Array.isArray(confRes.data) ? confRes.data : [])
      setServers(Array.isArray(srvRes.data) ? srvRes.data : [])
    } catch {
      toast.error(t('scheduler.load_error'))
    } finally {
      setLoading(false)
    }
  }, [serverId, t])

  useEffect(() => { void load() }, [load])

  const handleSaveProfile = async (data: any) => {
    try {
      if (editProfile) await schedulerApi.updateProfile(editProfile.id, data)
      else await schedulerApi.createProfile(data, serverId)
      toast.success(t('common.success'))
      setShowModal(false)
      void load()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    }
  }

  const confirmDeleteProfile = async () => {
    if (!deleteTarget) return
    try {
      await schedulerApi.deleteProfile(deleteTarget.id)
      toast.success(t('common.success'))
      setDeleteTarget(null)
      void load()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    }
  }

  const toggleProfile = async (id: string) => {
    try {
      await schedulerApi.toggleProfile(id)
      void load()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('scheduler.toggle_error'), t))
    }
  }

  const handleDuplicate = async (profile: any) => {
    try {
      await schedulerApi.duplicateProfile(profile.id)
      toast.success(t('scheduler.duplicate_success'))
      void load()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    }
  }

  const handleExport = async (profile: any) => {
    try {
      const res = await schedulerApi.exportProfile(profile.id)
      const blob = new Blob([JSON.stringify(res.data, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `${(profile.name || 'scheduler-profile').replace(/[^\w.-]+/g, '_')}.json`
      a.click()
      URL.revokeObjectURL(url)
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    }
  }

  const handleImportFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    try {
      const parsed = JSON.parse(await file.text())
      await schedulerApi.importProfile({
        name: String(parsed.name || t('scheduler.import_default_name')),
        trigger_type: String(parsed.trigger_type || 'composite'),
        trigger_config: typeof parsed.trigger_config === 'string' ? parsed.trigger_config : JSON.stringify(parsed.trigger_config || {}),
        tasks: typeof parsed.tasks === 'string' ? parsed.tasks : JSON.stringify(parsed.tasks || []),
        is_enabled: typeof parsed.is_enabled === 'boolean' ? parsed.is_enabled : false,
        server_id: serverId,
      })
      toast.success(t('scheduler.import_success'))
      void load()
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('scheduler.import_error'), t))
    } finally {
      if (importInputRef.current) importInputRef.current.value = ''
    }
  }

  const runNowProfile = async (id: string, bypassConditions: boolean) => {
    if (runningIds[id]) return
    setRunningIds((cur) => ({ ...cur, [id]: true }))
    try {
      const res = await schedulerApi.runNow(id, { run_mode: 'manual', bypass_conditions: bypassConditions })
      const outcome = res?.data
      if (outcome?.status === 'awaiting_confirmation') {
        toast.success(t('scheduler.confirmation_requested'))
      } else if ((outcome?.status === 'suppressed' || outcome?.status === 'skipped') && outcome?.reason) {
        toast(translateKeySafe(t, `scheduler.suppressed_reason_${outcome.reason}`, String(outcome.reason)))
      } else if (outcome?.status === 'failed') {
        const detail = formatRunOutcomeError(t, outcome)
        toast.error(t('scheduler.run_now_failed_detail', { detail }))
      } else {
        toast.success(t('scheduler.run_now_queued'))
      }
      setRunNowTarget(null)
      setTimeout(() => { void load() }, 600)
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('scheduler.run_now_failed'), t))
    } finally {
      setTimeout(() => {
        setRunningIds((cur) => { const n = { ...cur }; delete n[id]; return n })
      }, 1500)
    }
  }

  const handleConfirmationDecision = async (confId: string, approve: boolean) => {
    if (actingConfId) return
    setActingConfId(confId)
    try {
      if (approve) { await schedulerApi.approveConfirmation(confId); toast.success(t('scheduler.confirmation_approved')) }
      else { await schedulerApi.rejectConfirmation(confId); toast.success(t('scheduler.confirmation_rejected')) }
      void load()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('scheduler.confirmation_action_failed'), t))
    } finally {
      setActingConfId(null)
    }
  }

  return (
    <AppLayout requiredPermission="server.scheduler.read" title={pageTitle} maxWidth="standard">
      <div className="space-y-6">
        <BackButton serverId={serverId} />
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <Calendar size={20} className="text-yellow-500" />
            <h2 className="font-black text-gray-800 dark:text-white">{t('scheduler.title')}</h2>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <input ref={importInputRef} type="file" accept=".json,application/json" onChange={handleImportFile} className="hidden" />
            <button
              type="button"
              onClick={() => setHistoryTarget({ profileId: null })}
              className="flex items-center gap-1.5 rounded-2xl border border-pastel-blue/40 bg-white/80 px-3.5 py-2 text-xs font-bold text-gray-700 shadow-xs transition hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
            >
              <History size={15} /> {t('scheduler.history.open_all')}
            </button>
            <div className="flex items-center gap-1.5">
              <Link href={`/servers/${serverId}/scheduler/test`} className="btn-puffy-violet flex items-center gap-2 rounded-2xl px-4 py-2 text-sm font-bold text-white shadow-btn transition hover:-translate-y-0.5">
                <FlaskConical size={15} /> {t('scheduler.test_console.open_button')}
              </Link>
              <Tooltip text={t('scheduler.test_console.open_tooltip')} ariaLabel={t('scheduler.test_console.open_button')} />
            </div>
            {canSchedWrite && (
              <>
                <button
                  type="button"
                  onClick={() => importInputRef.current?.click()}
                  className="flex items-center gap-1.5 rounded-2xl border border-pastel-blue/40 bg-white/80 px-3.5 py-2 text-xs font-bold text-gray-700 shadow-xs transition hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
                >
                  <Upload size={14} /> {t('scheduler.import_json')}
                </button>
                <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={() => { setEditProfile(null); setShowModal(true) }} className="btn-puffy flex items-center gap-2 px-4 py-2.5 text-sm font-bold text-gray-700">
                  <Plus size={14} /> {t('scheduler.create_profile')}
                </motion.button>
              </>
            )}
          </div>
        </div>

        <SchedulerConfirmationsBanner confirmations={confirmations} actingConfId={actingConfId} locale={locale} canExecute={canSchedExecute} onDecision={handleConfirmationDecision} />

        {loading ? (
          <LoadingSpinner className="py-12" />
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
            {profiles.map((profile) => (
              <SchedulerProfileCard
                key={profile.id}
                profile={profile}
                testHref={`/servers/${serverId}/scheduler/test?profileId=${encodeURIComponent(profile.id)}`}
                isRunning={!!runningIds[profile.id]}
                canExecute={canSchedExecute}
                canWrite={canSchedWrite}
                onRunNow={() => setRunNowTarget(profile)}
                onHistory={() => setHistoryTarget({ profileId: profile.id, name: profile.name })}
                onDuplicate={() => void handleDuplicate(profile)}
                onExport={() => void handleExport(profile)}
                onToggle={() => void toggleProfile(profile.id)}
                onEdit={() => { setEditProfile(profile); setShowModal(true) }}
                onDelete={() => setDeleteTarget(profile)}
              />
            ))}
            {profiles.length === 0 && (
              <div className="col-span-full rounded-3xl border-2 border-dashed border-pastel-blue/30 py-10 text-center text-gray-400 dark:border-dream-border">
                {t('scheduler.no_profiles')}
              </div>
            )}
          </div>
        )}
      </div>

      <AnimatePresence>
        {showModal && <SchedulerProfileModal profile={editProfile} serverId={serverId} servers={servers} backupProfiles={backupProfiles} onSave={handleSaveProfile} onClose={() => setShowModal(false)} />}
        {historyTarget && (
          <SchedulerExecutionHistoryDrawer
            open={Boolean(historyTarget)}
            profileId={historyTarget.profileId}
            profileName={historyTarget.name}
            serverId={serverId}
            onClose={() => setHistoryTarget(null)}
          />
        )}
      </AnimatePresence>

      <ConfirmActionModal open={Boolean(deleteTarget)} tone="danger" title={t('common.delete')} description={deleteTarget ? t('scheduler.delete_confirm', { name: deleteTarget.name }) : ''} confirmLabel={t('common.delete')} onCancel={() => setDeleteTarget(null)} onConfirm={confirmDeleteProfile} />
      <SchedulerRunNowModal profile={runNowTarget} loading={Boolean(runNowTarget && runningIds[runNowTarget.id])} onCancel={() => setRunNowTarget(null)} onConfirm={({ bypassConditions }) => { if (runNowTarget) void runNowProfile(runNowTarget.id, bypassConditions) }} />
    </AppLayout>
  )
}
