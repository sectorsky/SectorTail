'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal creating a new Discord credential set by inheriting metadata from an existing set.
 * JA: 既存のセットからメタ情報を継承して新しい Discord 接続情報を作成するモーダル。
 */
import { Copy } from 'lucide-react'
import { useId, useMemo, useState, type FormEvent } from 'react'

import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'
import type { DiscordCredentialSetSafe } from '@/lib/automation/taskTypes'

interface Props {
  /**
   * EN: Candidate source credential sets to inherit from.
   * JA: 継承元となる接続情報候補一覧。
   */
  sources: DiscordCredentialSetSafe[]
  /**
   * EN: Scope for the new inherited credential set ('global' or 'server').
   * JA: 新規作成する接続情報の適用スコープ（'global' または 'server'）。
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
  const formId = useId()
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

  const handleSubmit = async (e: FormEvent) => {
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
    <Dialog
      open
      onClose={onCancel}
      closeOnBackdrop={false}
      title={t('discord_cred.inherit_title')}
      description={t('discord_cred.inherit_helper')}
      footer={
        <>
          <button type="button" onClick={onCancel} className="btn-plain min-h-11 flex-1 px-5 text-sm">{t('common.cancel')}</button>
          <button type="submit" form={formId} disabled={submitting} className="btn-puffy inline-flex min-h-11 flex-1 items-center justify-center gap-2 px-5 text-sm disabled:opacity-50">
            <Copy size={16} aria-hidden="true" />
            {submitting ? t('common.saving') : t('discord_cred.inherit_submit')}
          </button>
        </>
      }
    >
      <form id={formId} onSubmit={handleSubmit} className="space-y-4">
        <Field
          label={t('discord_cred.inherit_source')}
          tooltip={t('discord_cred.inherit_source_tip')}
          hint={source && t('discord_cred.inherit_source_summary', {
            kind: source.kind === 'webhook' ? t('discord_cred.kind_webhook') : t('discord_cred.kind_bot'),
            has_channel: source.has_default_channel_id ? t('discord_cred.has_channel_yes') : t('discord_cred.has_channel_no'),
          })}
        >
          <select value={sourceId} onChange={(event) => handleSelectSource(event.target.value)} className={INPUT_CLASS}>
            <option value="">{t('discord_cred.inherit_source_ph')}</option>
            {sources.map((item) => (
              <option key={item.id} value={item.id}>
                {`${item.name} [${item.scope === 'global' ? t('automation.discord_cred.scope_global') : t('automation.discord_cred.scope_server')} / ${item.kind === 'webhook' ? t('discord_cred.kind_webhook') : t('discord_cred.kind_bot')}]`}
              </option>
            ))}
          </select>
        </Field>
        <Field label={t('discord_cred.inherit_new_name')}>
          <input required value={newName} onChange={(event) => setNewName(event.target.value)} placeholder={t('discord_cred.inherit_new_name_ph')} className={INPUT_CLASS} />
        </Field>
        <Field
          label={source?.kind === 'bot' ? t('discord_cred.field_bot_token') : t('discord_cred.field_webhook_url')}
          tooltip={t('discord_cred.inherit_secret_tip')}
          hint={t('discord_cred.inherit_secret_warning')}
        >
          <input
            type="password"
            value={secret}
            onChange={(event) => setSecret(event.target.value)}
            placeholder={source?.kind === 'bot' ? t('discord_cred.field_bot_token_ph') : t('discord_cred.field_webhook_url_ph')}
            autoComplete="new-password"
            className={INPUT_CLASS}
          />
        </Field>
        {source?.kind === 'bot' && (
          <Field label={t('discord_cred.field_default_channel_id')}>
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
