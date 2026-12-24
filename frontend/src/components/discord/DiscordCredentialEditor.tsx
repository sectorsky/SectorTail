'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal for creating and editing Discord credential sets (Webhook URLs and Bot Tokens).
 * JA: Discord 接続情報（Webhook URL および Bot トークン）の新規作成・編集用モーダル。
 */
import { Save } from 'lucide-react'
import { useEffect, useId, useState, type FormEvent } from 'react'

import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { DISCORD_SNOWFLAKE_RE } from '@/lib/automation'
import { extractErrorMessage } from '@/lib/utils'
import type { DiscordCredentialSetSafe } from '@/lib/automation/taskTypes'

interface Props {
  /**
   * EN: Target credential set being edited (null for new creation).
   * JA: 編集対象の接続情報（新規作成時は null）。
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
  const formId = useId()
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

  const handleSubmit = async (e: FormEvent) => {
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
    <Dialog
      open
      onClose={onCancel}
      closeOnBackdrop={false}
      title={isEdit ? t('discord_cred.edit_title') : t('discord_cred.create_title')}
      footer={
        <>
          <button type="button" onClick={onCancel} className="btn-plain min-h-11 flex-1 px-5 text-sm">{t('common.cancel')}</button>
          <button type="submit" form={formId} disabled={submitting} className="btn-puffy inline-flex min-h-11 flex-1 items-center justify-center gap-2 px-5 text-sm disabled:opacity-50">
            <Save size={16} aria-hidden="true" />
            {submitting ? t('common.saving') : t('common.save')}
          </button>
        </>
      }
    >
      <form id={formId} onSubmit={handleSubmit} className="space-y-4">
        <Field label={t('discord_cred.field_name')}>
          <input required value={name} onChange={(event) => setName(event.target.value)} placeholder={t('discord_cred.field_name_ph')} className={INPUT_CLASS} />
        </Field>
        <Field label={t('discord_cred.field_kind')} tooltip={t('discord_cred.field_kind_tip')} hint={isEdit ? t('discord_cred.kind_locked_on_edit') : undefined}>
          <select value={kind} onChange={(event) => setKind(event.target.value as 'webhook' | 'bot')} disabled={isEdit} className={INPUT_CLASS}>
            <option value="webhook">{t('discord_cred.kind_webhook')}</option>
            <option value="bot">{t('discord_cred.kind_bot')}</option>
          </select>
        </Field>
        <Field
          label={kind === 'webhook' ? t('discord_cred.field_webhook_url') : t('discord_cred.field_bot_token')}
          hint={isEdit ? t('discord_cred.secret_tip_edit') : t('discord_cred.secret_tip_create')}
        >
          <input
            type="password"
            value={secret}
            onChange={(event) => setSecret(event.target.value)}
            placeholder={isEdit ? t('discord_cred.secret_ph_keep') : kind === 'webhook' ? t('discord_cred.field_webhook_url_ph') : t('discord_cred.field_bot_token_ph')}
            autoComplete="new-password"
            className={INPUT_CLASS}
          />
        </Field>
        {kind === 'bot' && (
          <Field label={t('discord_cred.field_default_channel_id')} hint={t('discord_cred.field_default_channel_id_tip')}>
            <input value={defaultChannelId} onChange={(event) => setDefaultChannelId(event.target.value)} placeholder={t('discord_cred.field_default_channel_id_ph')} className={INPUT_CLASS} />
          </Field>
        )}
        <Field label={t('discord_cred.field_description')}>
          <textarea value={description} onChange={(event) => setDescription(event.target.value)} rows={2} placeholder={t('discord_cred.field_description_ph')} className={INPUT_CLASS} />
        </Field>
        <Switch checked={isEnabled} onChange={setIsEnabled} label={t('discord_cred.field_is_enabled')} />
        {error && <p role="alert" className="rounded-2xl bg-red-50 px-4 py-3 text-sm font-bold text-red-700 dark:bg-red-900/30 dark:text-red-200">{error}</p>}
      </form>
    </Dialog>
  )
}
