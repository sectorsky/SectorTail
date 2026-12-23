'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal creating a new Discord credential set by inheriting metadata from an existing set.
 * JA: 既存のセットからメタ情報を継承して新しい Discord 資格情報セットを作成するモーダル。
 */
import { motion } from 'framer-motion'
import { Copy, X } from 'lucide-react'
import { useMemo, useState } from 'react'

import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'
import type { DiscordCredentialSetSafe } from '@/lib/automation/taskTypes'

const INPUT_CLS =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

interface Props {
  /**
   * EN: Candidate source credential sets to inherit from.
   * JA: 継承元となる資格情報セット候補一覧。
   */
  sources: DiscordCredentialSetSafe[]
  /**
   * EN: Scope for the new inherited credential set ('global' or 'server').
   * JA: 新規作成する資格情報セットの適用スコープ（'global' または 'server'）。
   */
  targetScope: 'global' | 'server'
  /**
   * EN: Belonging server ID when scope='server'.
   * JA: scope='server' の場合の所属サーバー ID。
   */
  serverId?: string | null
  onCancel: () => void
  onSubmit: (payload: {
    source_id: string
    new_name: string
    new_secret_value: string
    default_channel_id: string
    description: string
    scope: 'global' | 'server'
    server_id?: string | null
    is_enabled: boolean
  }) => Promise<void> | void
}

export default function DiscordCredentialInheritModal({
  sources,
  targetScope,
  serverId,
  onCancel,
  onSubmit,
}: Props) {
  const { t } = useI18n()
  const [sourceId, setSourceId] = useState('')
  const [newName, setNewName] = useState('')
  const [secret, setSecret] = useState('')
  const [defaultChannelId, setDefaultChannelId] = useState('')
  const [description, setDescription] = useState('')
  const [isEnabled, setIsEnabled] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const source = useMemo(
    () => sources.find((s) => s.id === sourceId) || null,
    [sources, sourceId],
  )

  // 継承元選択時、メタ情報は初期値として一度だけプリフィル
  const handleSelectSource = (id: string) => {
    setSourceId(id)
    const src = sources.find((s) => s.id === id)
    if (src) {
      if (!newName) setNewName(`${src.name} (copy)`)
      if (!defaultChannelId) setDefaultChannelId(src.default_channel_id || '')
      if (!description) setDescription(src.description || '')
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    if (!sourceId) {
      setError(t('discord_cred.error.source_required'))
      return
    }
    if (!newName.trim()) {
      setError(t('discord_cred.error.name_required'))
      return
    }
    if (!secret.trim()) {
      setError(t('discord_cred.error.secret_required'))
      return
    }
    setSubmitting(true)
    try {
      await onSubmit({
        source_id: sourceId,
        new_name: newName.trim(),
        new_secret_value: secret,
        default_channel_id: source?.kind === 'bot' ? defaultChannelId.trim() : '',
        description: description.trim(),
        scope: targetScope,
        server_id: targetScope === 'server' ? serverId ?? null : null,
        is_enabled: isEnabled,
      })
    } catch (err: any) {
      setError(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
      onClick={(e) => e.target === e.currentTarget && onCancel()}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        className="card-puffy relative w-full max-w-lg p-6"
      >
        <button
          type="button"
          onClick={onCancel}
          className="absolute right-4 top-4 rounded-2xl p-2 text-gray-400 transition hover:bg-white/70 dark:hover:bg-dream-surface"
        >
          <X size={18} />
        </button>
        <h3 className="mb-1 text-lg font-black text-gray-800 dark:text-white">
          <Copy size={16} className="mr-1 inline" />
          {t('discord_cred.inherit_title')}
        </h3>
        <p className="mb-3 text-xs text-gray-500 dark:text-gray-400">
          {t('discord_cred.inherit_helper')}
        </p>

        <form onSubmit={handleSubmit} className="space-y-3">
          <div>
            <label className="mb-1 flex items-center gap-1 text-xs font-bold text-gray-500 dark:text-gray-300">
              {t('discord_cred.inherit_source')} *
              <Tooltip text={t('discord_cred.inherit_source_tip')} />
            </label>
            <select
              value={sourceId}
              onChange={(e) => handleSelectSource(e.target.value)}
              className={INPUT_CLS}
            >
              <option value="">{t('discord_cred.inherit_source_ph')}</option>
              {sources.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} [
                  {s.scope === 'global'
                    ? t('automation.discord_cred.scope_global')
                    : t('automation.discord_cred.scope_server')}
                  /{s.kind === 'webhook' ? t('discord_cred.kind_webhook') : t('discord_cred.kind_bot')}
                  ]
                </option>
              ))}
            </select>
            {source && (
              <p className="mt-1 rounded-2xl bg-pastel-blue/10 px-3 py-1.5 text-[10.5px] text-gray-500 dark:bg-dream-bg dark:text-gray-300">
                {t('discord_cred.inherit_source_summary', {
                  kind:
                    source.kind === 'webhook'
                      ? t('discord_cred.kind_webhook')
                      : t('discord_cred.kind_bot'),
                  has_channel: source.has_default_channel_id
                    ? t('discord_cred.has_channel_yes')
                    : t('discord_cred.has_channel_no'),
                })}
              </p>
            )}
          </div>

          <div>
            <label className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">
              {t('discord_cred.inherit_new_name')} *
            </label>
            <input
              required
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder={t('discord_cred.inherit_new_name_ph')}
              className={INPUT_CLS}
            />
          </div>

          <div>
            <label className="mb-1 flex items-center gap-1 text-xs font-bold text-gray-500 dark:text-gray-300">
              {source?.kind === 'bot'
                ? t('discord_cred.field_bot_token')
                : t('discord_cred.field_webhook_url')}{' '}
              *
              <Tooltip text={t('discord_cred.inherit_secret_tip')} />
            </label>
            <input
              type="password"
              value={secret}
              onChange={(e) => setSecret(e.target.value)}
              placeholder={
                source?.kind === 'bot'
                  ? t('discord_cred.field_bot_token_ph')
                  : t('discord_cred.field_webhook_url_ph')
              }
              autoComplete="new-password"
              className={INPUT_CLS}
            />
            <p className="mt-1 text-[10.5px] text-amber-600 dark:text-amber-200">
              {t('discord_cred.inherit_secret_warning')}
            </p>
          </div>

          {source?.kind === 'bot' && (
            <div>
              <label className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">
                {t('discord_cred.field_default_channel_id')}
              </label>
              <input
                value={defaultChannelId}
                onChange={(e) => setDefaultChannelId(e.target.value)}
                placeholder={t('discord_cred.field_default_channel_id_ph')}
                className={INPUT_CLS}
              />
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">
              {t('discord_cred.field_description')}
            </label>
            <textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={2}
              placeholder={t('discord_cred.field_description_ph')}
              className={INPUT_CLS}
            />
          </div>

          <label className="flex cursor-pointer items-center gap-2 rounded-2xl border border-pastel-blue/30 bg-white/70 px-3 py-2 text-sm font-bold text-gray-700 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200">
            <input
              type="checkbox"
              checked={isEnabled}
              onChange={(e) => setIsEnabled(e.target.checked)}
              className="h-4 w-4 accent-pink-500"
            />
            <span>{t('discord_cred.field_is_enabled')}</span>
          </label>

          {error && (
            <p className="rounded-2xl bg-red-50 px-3 py-2 text-xs text-red-600 dark:bg-red-500/10 dark:text-red-200">
              {error}
            </p>
          )}

          <div className="flex gap-2 pt-2">
            <button
              type="button"
              onClick={onCancel}
              className="flex-1 rounded-2xl border-2 border-gray-200 py-2 text-sm font-bold text-gray-500 transition hover:bg-gray-50 dark:border-dream-border"
            >
              {t('common.cancel')}
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="btn-puffy flex-1 py-2 text-sm font-bold text-gray-700 disabled:opacity-50"
            >
              <Copy size={14} className="mr-1 inline" />
              {submitting ? t('common.saving') : t('discord_cred.inherit_submit')}
            </button>
          </div>
        </form>
      </motion.div>
    </motion.div>
  )
}
