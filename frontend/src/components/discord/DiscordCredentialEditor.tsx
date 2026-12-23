'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal for creating and editing Discord credential sets (Webhook URLs and Bot Tokens).
 * JA: Discord 資格情報セット（Webhook URL および Bot トークン）の新規作成・編集用モーダル。
 */
import { motion } from 'framer-motion'
import { Save, X } from 'lucide-react'
import { useEffect, useState } from 'react'

import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import { DISCORD_SNOWFLAKE_RE } from '@/lib/automation'
import { extractErrorMessage } from '@/lib/utils'
import type { DiscordCredentialSetSafe } from '@/lib/automation/taskTypes'

const INPUT_CLS =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

interface Props {
  /**
   * EN: Target credential set being edited (null for new creation).
   * JA: 編集対象の資格情報セット（新規作成時は null）。
   */
  initial?: DiscordCredentialSetSafe | null
  scope: 'global' | 'server'
  /**
   * EN: Belonging server ID when scope='server'.
   * JA: scope='server' の場合の所属サーバー ID。
   */
  serverId?: string | null
  /**
   * EN: Default credential kind ('webhook' or 'bot').
   * JA: 既定の資格種別（'webhook' または 'bot'）。
   */
  defaultKind?: 'webhook' | 'bot'
  onCancel: () => void
  onSubmit: (payload: {
    name: string
    kind: 'webhook' | 'bot'
    scope: 'global' | 'server'
    server_id?: string | null
    secret_value: string
    default_channel_id: string
    description: string
    is_enabled: boolean
  }) => Promise<void> | void
}

export default function DiscordCredentialEditor({
  initial,
  scope,
  serverId,
  defaultKind,
  onCancel,
  onSubmit,
}: Props) {
  const { t } = useI18n()
  const isEdit = !!initial
  const [name, setName] = useState(initial?.name ?? '')
  const [kind, setKind] = useState<'webhook' | 'bot'>(
    initial?.kind ?? defaultKind ?? 'webhook',
  )
  const [secret, setSecret] = useState('')
  const [defaultChannelId, setDefaultChannelId] = useState(
    initial?.default_channel_id ?? '',
  )
  const [description, setDescription] = useState(initial?.description ?? '')
  const [isEnabled, setIsEnabled] = useState(initial?.is_enabled ?? true)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!initial) return
    setName(initial.name)
    setKind(initial.kind)
    setDefaultChannelId(initial.default_channel_id || '')
    setDescription(initial.description || '')
    setIsEnabled(initial.is_enabled)
  }, [initial])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    if (!name.trim()) {
      setError(t('discord_cred.error.name_required'))
      return
    }
    if (!isEdit && !secret.trim()) {
      setError(t('discord_cred.error.secret_required'))
      return
    }
    const cleanChannelId = kind === 'bot' ? defaultChannelId.trim() : ''
    if (kind === 'bot' && cleanChannelId && !DISCORD_SNOWFLAKE_RE.test(cleanChannelId)) {
      setError(t('discord_cred.error.invalid_channel_id'))
      return
    }
    setSubmitting(true)
    try {
      await onSubmit({
        name: name.trim(),
        kind,
        scope,
        server_id: scope === 'server' ? serverId ?? null : null,
        secret_value: secret, // 空文字なら更新時は変更しない (バック側でハンドリング)
        default_channel_id: cleanChannelId,
        description: description.trim(),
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
        <h3 className="mb-3 text-lg font-black text-gray-800 dark:text-white">
          {isEdit ? t('discord_cred.edit_title') : t('discord_cred.create_title')}
        </h3>

        <form onSubmit={handleSubmit} className="space-y-3">
          <div>
            <label className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">
              {t('discord_cred.field_name')} *
            </label>
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={t('discord_cred.field_name_ph')}
              className={INPUT_CLS}
            />
          </div>

          <div>
            <label className="mb-1 flex items-center gap-1 text-xs font-bold text-gray-500 dark:text-gray-300">
              {t('discord_cred.field_kind')} *
              <Tooltip text={t('discord_cred.field_kind_tip')} />
            </label>
            <select
              value={kind}
              onChange={(e) => setKind(e.target.value as any)}
              disabled={isEdit}
              className={`${INPUT_CLS} disabled:opacity-60`}
            >
              <option value="webhook">{t('discord_cred.kind_webhook')}</option>
              <option value="bot">{t('discord_cred.kind_bot')}</option>
            </select>
            {isEdit && (
              <p className="mt-1 text-[10.5px] text-gray-400">
                {t('discord_cred.kind_locked_on_edit')}
              </p>
            )}
          </div>

          <div>
            <label className="mb-1 flex items-center gap-1 text-xs font-bold text-gray-500 dark:text-gray-300">
              {kind === 'webhook'
                ? t('discord_cred.field_webhook_url')
                : t('discord_cred.field_bot_token')}
              {!isEdit && ' *'}
              <Tooltip
                text={
                  isEdit
                    ? t('discord_cred.secret_tip_edit')
                    : t('discord_cred.secret_tip_create')
                }
              />
            </label>
            <input
              type="password"
              value={secret}
              onChange={(e) => setSecret(e.target.value)}
              placeholder={
                isEdit
                  ? t('discord_cred.secret_ph_keep')
                  : kind === 'webhook'
                    ? t('discord_cred.field_webhook_url_ph')
                    : t('discord_cred.field_bot_token_ph')
              }
              autoComplete="new-password"
              className={INPUT_CLS}
            />
          </div>

          {kind === 'bot' && (
            <div>
              <label className="mb-1 flex items-center gap-1 text-xs font-bold text-gray-500 dark:text-gray-300">
                {t('discord_cred.field_default_channel_id')}
                <Tooltip text={t('discord_cred.field_default_channel_id_tip')} />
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
              <Save size={14} className="mr-1 inline" />
              {submitting ? t('common.saving') : t('common.save')}
            </button>
          </div>
        </form>
      </motion.div>
    </motion.div>
  )
}
