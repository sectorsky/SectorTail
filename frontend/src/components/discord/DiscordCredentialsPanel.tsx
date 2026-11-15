'use client'

/**
 * EN: Management panel listing, toggling, editing, and deleting Discord credential sets.
 * JA: Discord 資格情報セットの一覧表示、有効無効切替、編集、および削除を担う管理パネル。
 */
import { AnimatePresence, motion } from 'framer-motion'
import { Copy, Edit, Plus, ShieldCheck, ShieldOff, Trash2 } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import toast from 'react-hot-toast'

import LoadingSpinner from '@/components/LoadingSpinner'
import Tooltip from '@/components/Tooltip'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { discordCredentialsApi } from '@/lib/api'
import { PERM } from '@/lib/permissions'
import type { DiscordCredentialSetSafe } from '@/lib/scheduler/taskTypes'

import DiscordCredentialEditor from './DiscordCredentialEditor'
import DiscordCredentialInheritModal from './DiscordCredentialInheritModal'

const ICON_BUTTON =
  'flex h-9 w-9 items-center justify-center rounded-2xl text-gray-500 transition hover:-translate-y-0.5 hover:bg-pastel-blue/20 dark:text-gray-300 dark:hover:bg-dream-bg'

interface Props {
  scope: 'global' | 'server'
  serverId?: string | null
}

export default function DiscordCredentialsPanel({ scope, serverId }: Props) {
  const { t } = useI18n()
  const { hasPermission, hasServerPermission } = useAuth()
  const canWrite =
    scope === 'global'
      ? hasPermission(PERM.MENU_SETTINGS_WRITE)
      : serverId
        ? hasServerPermission(PERM.SERVER_SETTINGS_WRITE, serverId)
        : false
  const [kindTab, setKindTab] = useState<'webhook' | 'bot'>('webhook')
  const [items, setItems] = useState<DiscordCredentialSetSafe[]>([])
  const [globalSources, setGlobalSources] = useState<DiscordCredentialSetSafe[]>([])
  const [loading, setLoading] = useState(true)
  const [showEditor, setShowEditor] = useState(false)
  const [editing, setEditing] = useState<DiscordCredentialSetSafe | null>(null)
  const [showInherit, setShowInherit] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      if (scope === 'global') {
        const res = await discordCredentialsApi.listGlobal()
        setItems((res.data as DiscordCredentialSetSafe[]) || [])
      } else if (serverId) {
        const res = await discordCredentialsApi.listServer(serverId)
        setItems((res.data as DiscordCredentialSetSafe[]) || [])
        // サーバー単位画面では「全体設定セットを継承元として参照」できるように
        // global の一覧も取りに行く
        try {
          const gres = await discordCredentialsApi.listGlobal()
          setGlobalSources((gres.data as DiscordCredentialSetSafe[]) || [])
        } catch {
          setGlobalSources([])
        }
      }
    } catch {
      toast.error(t('discord_cred.load_error'))
    } finally {
      setLoading(false)
    }
  }, [scope, serverId, t])

  useEffect(() => {
    void load()
  }, [load])

  const filtered = items.filter((c) => c.kind === kindTab)

  const openCreate = () => {
    setEditing(null)
    setShowEditor(true)
  }

  const openEdit = (cred: DiscordCredentialSetSafe) => {
    setEditing(cred)
    setShowEditor(true)
  }

  const handleSubmit = async (payload: {
    name: string
    kind: 'webhook' | 'bot'
    scope: 'global' | 'server'
    server_id?: string | null
    secret_value: string
    default_channel_id: string
    description: string
    is_enabled: boolean
  }) => {
    try {
      if (editing) {
        // 更新時、secret_value が空なら API 側で機密値を変更しない
        const updateBody: any = {
          name: payload.name,
          description: payload.description,
          default_channel_id: payload.default_channel_id,
          is_enabled: payload.is_enabled,
        }
        if (payload.secret_value && payload.secret_value.trim()) {
          updateBody.secret_value = payload.secret_value
        }
        if (scope === 'global') {
          await discordCredentialsApi.updateGlobal(editing.id, updateBody)
        } else if (serverId) {
          await discordCredentialsApi.updateServer(serverId, editing.id, updateBody)
        }
        toast.success(t('discord_cred.updated'))
      } else {
        if (scope === 'global') {
          await discordCredentialsApi.createGlobal({
            ...payload,
            scope: 'global',
            server_id: null,
          })
        } else if (serverId) {
          await discordCredentialsApi.createServer(serverId, {
            ...payload,
            scope: 'server',
            server_id: serverId,
          })
        }
        toast.success(t('discord_cred.created'))
      }
      setShowEditor(false)
      void load()
    } catch (e: any) {
      const msg = e?.response?.data?.detail || t('common.error')
      toast.error(String(msg))
      throw e
    }
  }

  const handleInheritSubmit = async (payload: {
    source_id: string
    new_name: string
    new_secret_value: string
    default_channel_id: string
    description: string
    scope: 'global' | 'server'
    server_id?: string | null
    is_enabled: boolean
  }) => {
    try {
      const body = {
        new_name: payload.new_name,
        new_secret_value: payload.new_secret_value,
        default_channel_id: payload.default_channel_id,
        description: payload.description,
        scope: payload.scope,
        server_id: payload.server_id,
        is_enabled: payload.is_enabled,
      }
      if (scope === 'global') {
        await discordCredentialsApi.inheritGlobal(payload.source_id, body)
      } else if (serverId) {
        await discordCredentialsApi.inheritServer(serverId, payload.source_id, body)
      }
      toast.success(t('discord_cred.inherited'))
      setShowInherit(false)
      void load()
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || t('common.error'))
      throw e
    }
  }

  const handleDelete = async (cred: DiscordCredentialSetSafe) => {
    if (!confirm(t('discord_cred.delete_confirm', { name: cred.name }))) return
    try {
      if (scope === 'global') {
        await discordCredentialsApi.deleteGlobal(cred.id)
      } else if (serverId) {
        await discordCredentialsApi.deleteServer(serverId, cred.id)
      }
      toast.success(t('discord_cred.deleted'))
      void load()
    } catch {
      toast.error(t('common.error'))
    }
  }

  const toggleEnabled = async (cred: DiscordCredentialSetSafe) => {
    try {
      const body = { is_enabled: !cred.is_enabled }
      if (scope === 'global') {
        await discordCredentialsApi.updateGlobal(cred.id, body)
      } else if (serverId) {
        await discordCredentialsApi.updateServer(serverId, cred.id, body)
      }
      void load()
    } catch {
      toast.error(t('common.error'))
    }
  }

  // 継承元候補: 自スコープの items + (server スコープなら global も)
  const inheritSources: DiscordCredentialSetSafe[] = (() => {
    if (scope === 'server') {
      return [...items, ...globalSources]
    }
    return items
  })()

  return (
    <section className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <h3 className="text-base font-black text-gray-800 dark:text-white">
            {t('discord_cred.panel_title')}
          </h3>
          <Tooltip text={t('discord_cred.panel_tip')} />
          <span className="rounded-full bg-pastel-blue/20 px-2 py-0.5 text-[10.5px] font-bold text-gray-500 dark:bg-dream-bg dark:text-gray-300">
            {scope === 'global'
              ? t('scheduler.discord_cred.scope_global')
              : t('scheduler.discord_cred.scope_server')}
          </span>
        </div>
        {canWrite && (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setShowInherit(true)}
              disabled={inheritSources.length === 0}
              className="flex items-center gap-1 rounded-2xl border border-pastel-blue/30 px-3 py-1.5 text-xs font-bold text-gray-600 transition hover:bg-pastel-blue/20 disabled:opacity-50 dark:border-dream-border dark:text-gray-200"
            >
              <Copy size={12} /> {t('discord_cred.inherit_btn')}
            </button>
            <button
              type="button"
              onClick={openCreate}
              className="btn-puffy flex items-center gap-1 px-3 py-1.5 text-xs font-bold text-gray-700"
            >
              <Plus size={12} /> {t('discord_cred.create_btn')}
            </button>
          </div>
        )}
      </div>

      <div className="flex gap-2">
        {(['webhook', 'bot'] as const).map((k) => (
          <button
            key={k}
            type="button"
            onClick={() => setKindTab(k)}
            className={`rounded-2xl px-3 py-1.5 text-xs font-black transition ${
              kindTab === k
                ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-800 shadow-btn dark:text-white'
                : 'bg-white/70 text-gray-500 hover:bg-pastel-blue/20 dark:bg-dream-surface dark:text-gray-300'
            }`}
          >
            {k === 'webhook' ? t('discord_cred.kind_webhook') : t('discord_cred.kind_bot')}
          </button>
        ))}
      </div>

      {loading ? (
        <LoadingSpinner className="py-6" />
      ) : filtered.length === 0 ? (
        <div className="rounded-3xl border-2 border-dashed border-pastel-blue/30 px-4 py-6 text-center text-xs text-gray-400 dark:border-dream-border">
          {t('discord_cred.empty')}
        </div>
      ) : (
        <ul className="space-y-2">
          {filtered.map((cred) => (
            <li
              key={cred.id}
              className={`flex flex-wrap items-center gap-3 rounded-2xl border border-pastel-blue/20 bg-white/70 p-3 dark:border-dream-border dark:bg-dream-surface ${
                cred.is_enabled ? '' : 'opacity-60'
              }`}
            >
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-bold text-gray-800 dark:text-white">
                  {cred.name}
                </p>
                <p className="mt-0.5 flex flex-wrap items-center gap-1 text-[11px] text-gray-500 dark:text-gray-300">
                  <span className="rounded-full bg-pastel-blue/20 px-2 py-0.5 dark:bg-dream-bg">
                    {cred.kind === 'webhook'
                      ? t('discord_cred.kind_webhook')
                      : t('discord_cred.kind_bot')}
                  </span>
                  <span
                    className={`rounded-full px-2 py-0.5 ${
                      cred.has_secret
                        ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-200'
                        : 'bg-red-100 text-red-700 dark:bg-red-500/20 dark:text-red-200'
                    }`}
                  >
                    {cred.has_secret
                      ? t('discord_cred.secret_set')
                      : t('discord_cred.secret_unset')}
                  </span>
                  {cred.kind === 'bot' && (
                    <span
                      className={`rounded-full px-2 py-0.5 ${
                        cred.has_default_channel_id
                          ? 'bg-pastel-yellow/40 text-amber-700 dark:bg-amber-500/20 dark:text-amber-100'
                          : 'bg-gray-100 text-gray-500 dark:bg-dream-bg dark:text-gray-300'
                      }`}
                    >
                      {cred.has_default_channel_id
                        ? t('discord_cred.channel_set')
                        : t('discord_cred.channel_unset')}
                    </span>
                  )}
                  {cred.description && (
                    <span className="truncate text-gray-400">{cred.description}</span>
                  )}
                </p>
              </div>
              {canWrite && (
                <div className="flex gap-1">
                  <button
                    type="button"
                    onClick={() => toggleEnabled(cred)}
                    className={ICON_BUTTON}
                    title={
                      cred.is_enabled
                        ? t('discord_cred.disable')
                        : t('discord_cred.enable')
                    }
                  >
                    {cred.is_enabled ? (
                      <ShieldCheck size={16} className="text-emerald-500" />
                    ) : (
                      <ShieldOff size={16} className="text-gray-400" />
                    )}
                  </button>
                  <button
                    type="button"
                    onClick={() => openEdit(cred)}
                    className={ICON_BUTTON}
                    title={t('common.edit')}
                  >
                    <Edit size={16} />
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(cred)}
                    className={`${ICON_BUTTON} text-red-400 hover:bg-red-50 dark:hover:bg-red-500/10`}
                    title={t('common.delete')}
                  >
                    <Trash2 size={16} />
                  </button>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}

      <AnimatePresence>
        {showEditor && (
          <DiscordCredentialEditor
            initial={editing}
            scope={scope}
            serverId={serverId}
            defaultKind={kindTab}
            onCancel={() => setShowEditor(false)}
            onSubmit={handleSubmit}
          />
        )}
        {showInherit && (
          <DiscordCredentialInheritModal
            sources={inheritSources}
            targetScope={scope}
            serverId={serverId}
            onCancel={() => setShowInherit(false)}
            onSubmit={handleInheritSubmit}
          />
        )}
      </AnimatePresence>
    </section>
  )
}
