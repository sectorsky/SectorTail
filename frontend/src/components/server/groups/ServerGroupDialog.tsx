'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Creates or changes a server group: its name, its servers, and the order in which they start.
 * JA: サーバーグループを作成・変更するダイアログ。名前、入れるサーバー、起動する順番を決める。
 */
import { useState, type FormEvent } from 'react'
import { ArrowDown, ArrowUp, Plus, X } from 'lucide-react'
import toast from 'react-hot-toast'
import AdvancedSection from '@/components/ui/AdvancedSection'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS, NumberInput } from '@/components/ui/Field'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { serverGroupApi, type ServerGroup } from '@/lib/api/serverGroups'
import { PERM } from '@/lib/permissions'
import { suggestStartOrder } from '@/lib/serverGroups'
import { extractErrorMessage } from '@/lib/utils'
import type { MinecraftServer } from '@/types'

interface ServerGroupDialogProps {
  /** EN: Group to change, or null to create one. JA: 変更するグループ。新しく作る場合は null。 */
  group: ServerGroup | null
  servers: MinecraftServer[]
  onClose: () => void
  onSaved: () => void
}

const STEP = 'inline-flex min-h-11 min-w-11 items-center justify-center rounded-2xl text-gray-700 hover:bg-pastel-blue/30 disabled:opacity-30 dark:text-gray-100 dark:hover:bg-dream-border/50'
const ROW = 'flex items-center gap-1 rounded-2xl border border-line bg-white py-1 pl-3.5 pr-1 dark:bg-dream-surface'
const HEADING = 'text-sm font-bold text-gray-700 dark:text-gray-100'

export default function ServerGroupDialog({ group, servers, onClose, onSaved }: ServerGroupDialogProps) {
  const { t } = useI18n()
  const { hasServerPermission } = useAuth()
  const [name, setName] = useState(group?.name ?? '')
  const [chosen, setChosen] = useState<string[]>(group?.server_ids ?? [])
  const [arranged, setArranged] = useState(Boolean(group))
  const [waitMinutes, setWaitMinutes] = useState(Math.round((group?.ready_timeout_seconds ?? 600) / 60))
  const [saving, setSaving] = useState(false)

  const byId = new Map(servers.map((server) => [server.id, server]))
  const label = (id: string) => byId.get(id)?.display_name || byId.get(id)?.name || id
  // EN: Taking a server from another group changes that group too, so all of its servers must be changeable.
  // JA: ほかのグループのサーバーを移すと、そのグループも変わるため、属する全サーバーの権限を必要とする。
  const canTake = (server: MinecraftServer) => servers
    .filter((other) => other.id === server.id || (server.group_id && other.group_id === server.group_id))
    .every((other) => hasServerPermission(PERM.SERVER_UPDATE, other.id))
  const others = servers.filter((server) => !chosen.includes(server.id))

  const add = (id: string) => setChosen((current) => {
    const next = [...current, id]
    return arranged ? next : suggestStartOrder(next.map((item) => byId.get(item)!)).map((server) => server.id)
  })
  const move = (index: number, delta: number) => {
    setArranged(true)
    setChosen((current) => {
      const next = [...current]
      ;[next[index], next[index + delta]] = [next[index + delta], next[index]]
      return next
    })
  }

  const save = async (event: FormEvent) => {
    event.preventDefault()
    setSaving(true)
    const data = { name: name.trim(), server_ids: chosen, ready_timeout_seconds: waitMinutes * 60 }
    try {
      if (group) await serverGroupApi.update(group.id, { ...data, revision: group.revision })
      else await serverGroupApi.create(data)
      toast.success(t('server_groups.saved'))
      onSaved()
      onClose()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Dialog
      open
      onClose={onClose}
      closeOnBackdrop={false}
      title={t(group ? 'server_groups.edit' : 'server_groups.create')}
      description={t('server_groups.dialog_hint')}
      footer={(
        <>
          <button type="button" onClick={onClose} className="btn-plain ml-auto min-h-11 px-4 text-sm">{t('common.cancel')}</button>
          <button type="submit" form="server-group-form" disabled={saving || !name.trim() || chosen.length === 0} className="btn-puffy min-h-11 px-6 text-sm">{t('common.save')}</button>
        </>
      )}
    >
      <form id="server-group-form" onSubmit={(event) => void save(event)} className="space-y-5">
        <Field label={t('server_groups.name')}>
          <input required maxLength={64} value={name} onChange={(event) => setName(event.target.value)} placeholder={t('server_groups.name_placeholder')} className={INPUT_CLASS} />
        </Field>
        <section aria-label={t('server_groups.members')} className="space-y-2 rounded-3xl surface-inset p-4">
          <h3 className={HEADING}>{t('server_groups.members')}</h3>
          <p className="text-sm text-gray-600 dark:text-gray-300">{t('server_groups.members_hint')}</p>
          {chosen.length === 0 && <p className="py-2 text-sm font-medium text-gray-700 dark:text-gray-200">{t('server_groups.members_empty')}</p>}
          <ol className="space-y-1.5">
            {chosen.map((id, index) => (
              <li key={id} className={ROW}>
                <span className="mr-1.5 inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-pastel-blue text-sm font-extrabold text-ink">{index + 1}</span>
                <span className="min-w-0 flex-1 break-words text-sm font-bold text-gray-800 dark:text-white">{label(id)}</span>
                <button type="button" disabled={index === 0} onClick={() => move(index, -1)} aria-label={t('overview.move_up', { name: label(id) })} className={STEP}><ArrowUp size={18} aria-hidden="true" /></button>
                <button type="button" disabled={index === chosen.length - 1} onClick={() => move(index, 1)} aria-label={t('overview.move_down', { name: label(id) })} className={STEP}><ArrowDown size={18} aria-hidden="true" /></button>
                <button type="button" onClick={() => setChosen((current) => current.filter((item) => item !== id))} aria-label={t('server_groups.remove_server', { name: label(id) })} className={STEP}><X size={18} aria-hidden="true" /></button>
              </li>
            ))}
          </ol>
        </section>
        {others.length > 0 && (
          <section aria-label={t('server_groups.others')} className="space-y-2">
            <h3 className={HEADING}>{t('server_groups.others')}</h3>
            <ul className="space-y-1.5">
              {others.map((server) => {
                const allowed = canTake(server)
                const from = server.group_id && server.group_id !== group?.id ? server.group_name : ''
                return (
                  <li key={server.id} className={ROW}>
                    <span className="min-w-0 flex-1 break-words text-sm font-bold text-gray-800 dark:text-white">
                      {label(server.id)}
                      <span className="block text-xs font-medium text-gray-600 dark:text-gray-300">
                        {[t(`server.type.${server.server_type}`), from && t('server_groups.in_other', { name: from }), !allowed && t('server_groups.no_permission')].filter(Boolean).join(t('ui.list_separator'))}
                      </span>
                    </span>
                    <button type="button" disabled={!allowed} onClick={() => add(server.id)} aria-label={t('server_groups.add_server', { name: label(server.id) })} className="inline-flex min-h-11 shrink-0 items-center gap-1.5 rounded-2xl px-3 text-sm font-bold text-blue-700 hover:bg-pastel-blue/30 disabled:opacity-40 dark:text-dream-neon-blue dark:hover:bg-dream-border/50">
                      <Plus size={16} aria-hidden="true" /> {t(from ? 'server_groups.move_here' : 'server_groups.add')}
                    </button>
                  </li>
                )
              })}
            </ul>
          </section>
        )}
        <AdvancedSection contents={[t('server_groups.wait_limit')]}>
          <Field label={t('server_groups.wait_limit')} hint={t('server_groups.wait_limit_hint')} className="max-w-xs">
            <NumberInput value={waitMinutes} min={1} max={60} fallback={10} onCommit={setWaitMinutes} />
          </Field>
        </AdvancedSection>
      </form>
    </Dialog>
  )
}
