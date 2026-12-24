'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Signed-in devices, either the reader's own or everyone's, with a way to sign out one of them or all the others.
 * JA: ログイン中の端末の一覧。自分の端末、または全員の端末を表示し、1 台ずつ、またはほかのすべてをログアウトできる。
 */
import { useCallback, useEffect, useState } from 'react'
import { MonitorSmartphone, RefreshCw } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import SessionRow, { type SessionInfo } from '@/components/security/SessionRow'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { securityApi, userApi } from '@/lib/api'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage } from '@/lib/utils'
import type { User } from '@/types'

interface Session extends SessionInfo {
  user_id?: string
  username?: string
  display_name?: string
}

export default function SessionsCard({ scope }: { scope: 'mine' | 'everyone' }) {
  const { t } = useI18n()
  const everyone = scope === 'everyone'
  const [sessions, setSessions] = useState<Session[] | null>(null)
  const [users, setUsers] = useState<User[]>([])
  const [userId, setUserId] = useState('')
  const [target, setTarget] = useState<Session | 'others' | null>(null)
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    try {
      const { data } = await (everyone ? securityApi.listAllSessions(userId || undefined) : securityApi.sessions())
      setSessions(Array.isArray(data) ? data : [])
    } catch (err) {
      setSessions((current) => current ?? [])
      toast.error(extractErrorMessage(err, t('sessions.load_failed'), t))
    }
  }, [everyone, t, userId])
  useEffect(() => { void load() }, [load])
  useEffect(() => {
    if (everyone) userApi.list().then(({ data }) => setUsers(data)).catch(() => {})
  }, [everyone])

  const signOut = async () => {
    if (!target) return
    setBusy(true)
    try {
      if (target === 'others') {
        const { data } = await (everyone ? securityApi.revokeAllSessions() : securityApi.revokeOthers())
        toast.success(everyone ? t('sessions.revoked_all_count', { count: data?.revoked ?? 0 }) : t('sessions.revoked_others'))
      } else {
        await (everyone && target.user_id ? securityApi.revokeUserSession(target.user_id, target.jti) : securityApi.revokeSession(target.jti))
        toast.success(t('sessions.revoked'))
      }
      setTarget(null)
      await load()
    } catch (err) {
      if (!isReauthCancelled(err)) toast.error(extractErrorMessage(err, t('sessions.revoke_failed'), t))
    } finally {
      setBusy(false)
    }
  }
  const others = (sessions ?? []).some((session) => !session.current)
  const othersLabel = t(everyone ? 'sessions.revoke_all_btn' : 'sessions.revoke_others_btn')

  return (
    <SectionCard
      title={t(everyone ? 'sessions.admin_title' : 'sessions.title')}
      icon={MonitorSmartphone}
      description={t(everyone ? 'sessions.admin_desc' : 'sessions.desc')}
      actions={(
        <button type="button" onClick={() => void load()} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
          <RefreshCw size={16} aria-hidden="true" /> {t('common.refresh')}
        </button>
      )}
    >
      {everyone && (
        <Field label={t('sessions.filter_user')} className="max-w-sm">
          <select value={userId} onChange={(event) => setUserId(event.target.value)} className={INPUT_CLASS}>
            <option value="">{t('sessions.filter_all_users')}</option>
            {users.map((user) => <option key={user.id} value={user.id}>{user.display_name || user.username} (@{user.username})</option>)}
          </select>
        </Field>
      )}
      {!sessions ? <LoadingSpinner size="sm" className="py-6" /> : sessions.length === 0 ? (
        <p className="text-sm font-semibold text-gray-700 dark:text-gray-200">{t('sessions.empty')}</p>
      ) : (
        <ul className="custom-scrollbar max-h-[36rem] space-y-2.5 overflow-y-auto">
          {sessions.map((session) => (
            <SessionRow key={session.jti} session={session} owner={everyone ? `${session.display_name || session.username} (@${session.username})` : undefined} busy={busy} onSignOut={() => setTarget(session)} />
          ))}
        </ul>
      )}
      {others && (
        <button type="button" onClick={() => setTarget('others')} disabled={busy} className="btn-plain min-h-11 px-4 text-sm text-red-700 disabled:opacity-50 dark:text-red-300">{othersLabel}</button>
      )}
      <ConfirmActionModal
        open={target !== null}
        title={target === 'others' ? othersLabel : t('sessions.revoke_title')}
        description={t(target !== 'others' ? 'sessions.revoke_confirm' : everyone ? 'sessions.revoke_all_confirm' : 'sessions.revoke_others_confirm')}
        confirmLabel={t('sessions.revoke_btn')}
        tone="danger"
        loading={busy}
        onConfirm={() => void signOut()}
        onCancel={() => setTarget(null)}
      />
    </SectionCard>
  )
}
