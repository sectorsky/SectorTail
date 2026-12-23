'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Reusable form fields for editing Discord message content, webhook persona, Embed layout, and per-field variable insertion.
 * JA: 項目ごとの「+ 変数」挿入に対応した Discord 本文・Webhook 表示設定・Embed 各要素・メンション方針エディター。
 */

import { useRef } from 'react'
import { Minus, Plus } from 'lucide-react'

import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import type { DiscordInputElement } from '@/hooks/useDiscordFieldInsertion'
import {
  DISCORD_BRAND_HEX,
  insertTextAtCaret,
  isDiscordUrlFieldKey,
} from '@/lib/discordHelpers'
import type {
  DiscordEmbedFieldSpec,
  DiscordMessageTemplatePayload,
  DiscordPlaceholderContext,
} from '@/types'

import DiscordPlaceholderInsertButton from './DiscordPlaceholderInsertButton'

interface Props {
  value: DiscordMessageTemplatePayload
  onChange: (next: DiscordMessageTemplatePayload) => void
  onFocusField?: (key: string, el: DiscordInputElement | null) => void
  registerInput?: (key: string) => (el: DiscordInputElement | null) => void
  placeholderContext?: DiscordPlaceholderContext
  showWebhookPersona?: boolean
  showAllowMentions?: boolean
  disabled?: boolean
}

export default function DiscordMessageEditorFields({
  value,
  onChange,
  onFocusField,
  registerInput,
  placeholderContext = 'server_event',
  showWebhookPersona = false,
  showAllowMentions = false,
  disabled = false,
}: Props) {
  const { t } = useI18n()
  const localRefs = useRef<Map<string, DiscordInputElement>>(new Map())
  const inputCls =
    'w-full min-w-0 rounded-xl border-2 border-pastel-blue/35 bg-white px-2.5 py-1.5 text-xs text-gray-800 outline-none focus:border-pastel-blue disabled:opacity-50 dark:border-dream-border dark:bg-dream-surface dark:text-white'

  const setField = <K extends keyof DiscordMessageTemplatePayload>(
    key: K,
    next: DiscordMessageTemplatePayload[K],
  ) => onChange({ ...value, [key]: next })

  const refFor = (key: string) => {
    const ext = registerInput?.(key)
    return (el: DiscordInputElement | null) => {
      if (el) localRefs.current.set(key, el)
      else localRefs.current.delete(key)
      ext?.(el)
    }
  }

  const restoreFocus = (el: DiscordInputElement | null, cursor: number) => {
    if (!el || typeof window === 'undefined' || typeof window.requestAnimationFrame !== 'function') return
    window.requestAnimationFrame(() => {
      try {
        el.focus()
        if (typeof el.setSelectionRange === 'function') el.setSelectionRange(cursor, cursor)
      } catch {
        // EN: Ignore focus errors when input unmounts before next frame.
        // JA: 次フレーム前に要素がアンマウントされた場合のフォーカス例外は無視する。
      }
    })
  }

  const insertAt = (refKey: string, current: string, token: string, apply: (next: string) => void) => {
    const el = localRefs.current.get(refKey) ?? null
    const { nextValue, nextCursor } = insertTextAtCaret(el, current, token)
    apply(nextValue)
    restoreFocus(el, nextCursor)
  }

  const bindText = (key: keyof DiscordMessageTemplatePayload) => ({
    ref: refFor(String(key)),
    onFocus: (e: React.FocusEvent<HTMLInputElement | HTMLTextAreaElement>) =>
      onFocusField?.(String(key), e.currentTarget),
    value: String(value[key] ?? ''),
    disabled,
    onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
      setField(key, e.target.value as any),
  })

  const renderLabel = (key: keyof DiscordMessageTemplatePayload, labelKey: string) => {
    const fieldKey = String(key)
    const label = t(labelKey)
    return (
      <div className="mb-1 flex items-center justify-between gap-2">
        <label className="min-w-0 truncate text-[11px] font-bold text-gray-600 dark:text-gray-300">
          {label}
        </label>
        <DiscordPlaceholderInsertButton
          context={placeholderContext}
          isUrlField={isDiscordUrlFieldKey(fieldKey)}
          fieldLabel={label}
          disabled={disabled}
          onInsert={(tok) =>
            insertAt(fieldKey, String(value[key] ?? ''), tok, (next) => setField(key, next as any))
          }
        />
      </div>
    )
  }

  const updateEmbedField = (idx: number, patch: Partial<DiscordEmbedFieldSpec>) => {
    const next = [...value.embed_fields]
    next[idx] = { ...next[idx], ...patch }
    setField('embed_fields', next)
  }

  const safeHex = /^#[0-9a-fA-F]{6}$/.test(value.embed_color)
    ? value.embed_color.toUpperCase()
    : DISCORD_BRAND_HEX

  return (
    <div className="space-y-3">
      <div>
        {renderLabel('content', 'discord_ui.field_content')}
        <textarea rows={2} {...bindText('content')} placeholder={t('discord_ui.field_content_ph')} className={`${inputCls} font-mono`} />
      </div>

      {showWebhookPersona && (
        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
          <div>
            {renderLabel('webhook_username', 'discord_ui.field_webhook_username')}
            <input type="text" {...bindText('webhook_username')} className={inputCls} />
          </div>
          <div>
            {renderLabel('webhook_avatar_url', 'discord_ui.field_webhook_avatar_url')}
            <input type="text" {...bindText('webhook_avatar_url')} placeholder="{player_avatar_2d_url}" className={`${inputCls} font-mono`} />
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-4">
        <label className="flex items-center gap-2 text-xs font-bold text-gray-700 dark:text-gray-200">
          <input type="checkbox" checked={value.embed_enabled} disabled={disabled} onChange={(e) => setField('embed_enabled', e.target.checked)} />
          <span>{t('discord_ui.field_embed_enabled')}</span>
        </label>

        {showAllowMentions && (
          <label className="flex items-center gap-1.5 text-xs font-bold text-gray-700 dark:text-gray-200">
            <input type="checkbox" checked={value.allow_mentions} disabled={disabled} onChange={(e) => setField('allow_mentions', e.target.checked)} />
            <span>{t('discord_ui.field_allow_mentions')}</span>
            <Tooltip variant="warning" text={t('discord_ui.field_allow_mentions_tip')} />
          </label>
        )}
      </div>

      {value.embed_enabled && (
        <div className="space-y-2.5 rounded-2xl border border-pastel-blue/30 bg-white/50 p-2.5 sm:p-3 dark:border-dream-border dark:bg-dream-bg/40">
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-[minmax(0,1fr)_auto]">
            <div>
              {renderLabel('embed_title', 'discord_ui.field_embed_title')}
              <input type="text" {...bindText('embed_title')} className={inputCls} />
            </div>
            <div>
              <label className="mb-1 block text-[11px] font-bold text-gray-600 dark:text-gray-300">
                {t('discord_ui.field_embed_color')}
              </label>
              <div className="flex items-center gap-1.5">
                <input type="color" value={safeHex} disabled={disabled} onChange={(e) => setField('embed_color', e.target.value.toUpperCase())} className="h-8 w-10 cursor-pointer rounded-xl border border-pastel-blue/40 bg-white p-0.5 dark:border-dream-border dark:bg-dream-surface" />
                <input type="text" value={value.embed_color} disabled={disabled} onChange={(e) => setField('embed_color', e.target.value.toUpperCase())} className={`${inputCls} w-24 font-mono`} />
              </div>
            </div>
          </div>

          <div>
            {renderLabel('embed_description', 'discord_ui.field_embed_description')}
            <textarea rows={2} {...bindText('embed_description')} className={inputCls} />
          </div>

          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
            <div>
              {renderLabel('embed_author_name', 'discord_ui.field_embed_author_name')}
              <input type="text" {...bindText('embed_author_name')} className={inputCls} />
            </div>
            <div>
              {renderLabel('embed_author_icon_url', 'discord_ui.field_embed_author_icon_url')}
              <input type="text" {...bindText('embed_author_icon_url')} placeholder="{player_avatar_2d_url}" className={`${inputCls} font-mono`} />
            </div>
            <div>
              {renderLabel('embed_thumbnail_url', 'discord_ui.field_embed_thumbnail_url')}
              <input type="text" {...bindText('embed_thumbnail_url')} placeholder="{server_icon_url}" className={`${inputCls} font-mono`} />
            </div>
            <div>
              {renderLabel('embed_image_url', 'discord_ui.field_embed_image_url')}
              <input type="text" {...bindText('embed_image_url')} className={`${inputCls} font-mono`} />
            </div>
            <div>
              {renderLabel('embed_footer', 'discord_ui.field_embed_footer')}
              <input type="text" {...bindText('embed_footer')} className={inputCls} />
            </div>
            <div>
              {renderLabel('embed_footer_icon_url', 'discord_ui.field_embed_footer_icon_url')}
              <input type="text" {...bindText('embed_footer_icon_url')} placeholder="{server_icon_url}" className={`${inputCls} font-mono`} />
            </div>
          </div>

          <label className="flex items-center gap-2 text-xs font-bold text-gray-600 dark:text-gray-300">
            <input type="checkbox" checked={value.embed_timestamp} disabled={disabled} onChange={(e) => setField('embed_timestamp', e.target.checked)} />
            <span>{t('discord_ui.field_embed_timestamp')}</span>
          </label>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold text-gray-600 dark:text-gray-300">
                {t('discord_ui.field_embed_fields')}
              </span>
              <button
                type="button"
                disabled={disabled}
                onClick={() => setField('embed_fields', [...value.embed_fields, { name: '', value: '', inline: true }])}
                className="inline-flex items-center gap-1 rounded-xl border border-pastel-blue/40 px-2 py-0.5 text-[10.5px] font-bold text-gray-700 hover:bg-pastel-blue/15 disabled:opacity-45 dark:border-dream-border dark:text-gray-200"
              >
                <Plus size={11} /> {t('automation.embed_fields_add')}
              </button>
            </div>
            {value.embed_fields.map((field, idx) => {
              const nameKey = `embed_field_name_${idx}`
              const valKey = `embed_field_value_${idx}`
              return (
                <div key={idx} className="space-y-1.5 rounded-xl border border-pastel-blue/25 bg-white/70 p-2 dark:border-dream-border dark:bg-dream-surface/60">
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                    <div className="min-w-0">
                      <div className="mb-1 flex items-center justify-between gap-1">
                        <span className="truncate text-[10px] font-bold text-gray-500 dark:text-gray-400">{t('automation.embed_fields_name_ph')}</span>
                        <DiscordPlaceholderInsertButton context={placeholderContext} fieldLabel={t('automation.embed_fields_name_ph')} disabled={disabled} onInsert={(tok) => insertAt(nameKey, field.name, tok, (n) => updateEmbedField(idx, { name: n }))} />
                      </div>
                      <input ref={refFor(nameKey)} type="text" disabled={disabled} value={field.name} placeholder={t('automation.embed_fields_name_ph')} onChange={(e) => updateEmbedField(idx, { name: e.target.value })} className={inputCls} />
                    </div>
                    <div className="min-w-0">
                      <div className="mb-1 flex items-center justify-between gap-1">
                        <span className="truncate text-[10px] font-bold text-gray-500 dark:text-gray-400">{t('automation.embed_fields_value_ph')}</span>
                        <DiscordPlaceholderInsertButton context={placeholderContext} fieldLabel={t('automation.embed_fields_value_ph')} disabled={disabled} onInsert={(tok) => insertAt(valKey, field.value, tok, (v) => updateEmbedField(idx, { value: v }))} />
                      </div>
                      <input ref={refFor(valKey)} type="text" disabled={disabled} value={field.value} placeholder={t('automation.embed_fields_value_ph')} onChange={(e) => updateEmbedField(idx, { value: e.target.value })} className={inputCls} />
                    </div>
                  </div>
                  <div className="flex items-center justify-between">
                    <label className="flex items-center gap-1 px-0.5 text-[10.5px] font-bold text-gray-500 dark:text-gray-300">
                      <input type="checkbox" disabled={disabled} checked={field.inline} onChange={(e) => updateEmbedField(idx, { inline: e.target.checked })} />
                      {t('automation.embed_fields_inline')}
                    </label>
                    <button type="button" disabled={disabled} aria-label={t('automation.embed_fields_remove')} onClick={() => setField('embed_fields', value.embed_fields.filter((_, i) => i !== idx))} className="flex items-center justify-center rounded-xl p-1 text-red-400 hover:bg-red-50 disabled:opacity-45 dark:hover:bg-red-500/10">
                      <Minus size={13} />
                    </button>
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}
