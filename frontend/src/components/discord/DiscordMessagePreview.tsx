'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Responsive live Discord-style message and Embed preview resolving sample placeholders safely without raw HTML injection.
 * JA: HTML を直接注入せずサンプル値でプレースホルダーを展開し、狭幅画面でも崩れないレスポンシブライブプレビュー。
 */

import { useMemo, useState } from 'react'
import { Eye, Maximize2, Paperclip, ShieldAlert, ShieldCheck } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import {
  buildPreviewSampleValues,
  DISCORD_BRAND_HEX,
  expandPreviewText,
  isSafePreviewImageUrl,
} from '@/lib/discordHelpers'
import type { DiscordMessageTemplatePayload, DiscordPlaceholderContext } from '@/types'

interface Props {
  template: DiscordMessageTemplatePayload
  context: DiscordPlaceholderContext
  serverName?: string
  serverType?: string
  mcVersion?: string
  serverPort?: number | string
  serverIconUrl?: string | null
  mode?: 'plain' | 'embed' | 'webhook_persona'
  avatarStyle?: '2d' | '3d'
  onOpenFullscreen?: () => void
}

export default function DiscordMessagePreview({
  template,
  context,
  serverName,
  serverType,
  mcVersion,
  serverPort,
  serverIconUrl,
  mode,
  avatarStyle = '2d',
  onOpenFullscreen,
}: Props) {
  const { t } = useI18n()
  const [brokenUrls, setBrokenUrls] = useState<Record<string, boolean>>({})

  const samples = useMemo(
    () =>
      buildPreviewSampleValues({
        serverName,
        serverType,
        mcVersion,
        serverPort,
        serverIconUrl,
        avatarStyle,
      }),
    [serverName, serverType, mcVersion, serverPort, serverIconUrl, avatarStyle],
  )

  const avatarToken = avatarStyle === '3d' ? '{player_avatar_3d_url}' : '{player_avatar_2d_url}'
  const effectiveIsPersona = context === 'chat_relay' && mode === 'webhook_persona'
  const effectiveIsPlainRelay = context === 'chat_relay' && mode === 'plain'

  const rawContent = template.content.trim()
    ? template.content
    : context === 'chat_relay'
      ? mode === 'plain'
        ? '**{player}**: {message}'
        : mode === 'webhook_persona'
          ? '{message}'
          : ''
      : ''
  const senderRaw = template.webhook_username.trim()
    ? template.webhook_username
    : effectiveIsPersona
      ? '{player}'
      : 'SectorTail'
  const senderAvatarRaw = template.webhook_avatar_url.trim()
    ? template.webhook_avatar_url
    : effectiveIsPersona
      ? avatarToken
      : ''

  const senderName = expandPreviewText(senderRaw, samples) || 'SectorTail'
  const contentText = expandPreviewText(rawContent, samples)

  const usesIconAttachment =
    template.embed_author_icon_url.includes('{server_icon_url}') ||
    template.embed_thumbnail_url.includes('{server_icon_url}') ||
    template.embed_image_url.includes('{server_icon_url}') ||
    template.embed_footer_icon_url.includes('{server_icon_url}')

  const resolveMedia = (rawUrl: string): string => {
    const expanded = expandPreviewText(rawUrl, samples).trim()
    if (!expanded || !isSafePreviewImageUrl(expanded) || brokenUrls[expanded]) return ''
    return expanded
  }

  const senderAvatarUrl = senderAvatarRaw.includes('{server_icon_url}')
    ? ''
    : resolveMedia(senderAvatarRaw) || '/images/logo.svg'

  const hasEmbedContent =
    !effectiveIsPlainRelay &&
    (template.embed_enabled ||
      Boolean(
        template.embed_title.trim() ||
          template.embed_description.trim() ||
          template.embed_author_name.trim() ||
          template.embed_footer.trim() ||
          template.embed_fields.length > 0,
      ) ||
      (context === 'chat_relay' && mode === 'embed'))

  const embedTitle = expandPreviewText(template.embed_title, samples)
  const embedDesc = expandPreviewText(
    template.embed_description || (context === 'chat_relay' && mode === 'embed' ? '{message}' : ''),
    samples,
  )
  const embedAuthorName = expandPreviewText(
    template.embed_author_name || (context === 'chat_relay' && mode === 'embed' ? '{player}' : ''),
    samples,
  )
  const embedAuthorIcon = resolveMedia(
    template.embed_author_icon_url || (context === 'chat_relay' && mode === 'embed' ? avatarToken : ''),
  )
  const embedThumb = resolveMedia(template.embed_thumbnail_url)
  const embedImage = resolveMedia(template.embed_image_url)
  const embedFooter = expandPreviewText(
    template.embed_footer || (context === 'chat_relay' && mode === 'embed' ? '{server_name}' : ''),
    samples,
  )
  const embedFooterIcon = resolveMedia(
    template.embed_footer_icon_url || (context === 'chat_relay' && mode === 'embed' ? '{server_icon_url}' : ''),
  )
  const embedBorderColor = /^#[0-9a-fA-F]{6}$/.test(template.embed_color)
    ? template.embed_color
    : DISCORD_BRAND_HEX

  const mentionsAllowed = context !== 'chat_relay' && Boolean(template.allow_mentions)

  const markBroken = (url: string) =>
    setBrokenUrls((prev) => (prev[url] ? prev : { ...prev, [url]: true }))

  return (
    <div className="min-w-0 space-y-2 overflow-hidden rounded-2xl border border-pastel-blue/35 bg-gray-900 p-2.5 text-gray-100 shadow-puffy-dark sm:p-3.5 dark:border-dream-border">
      <div className="flex flex-wrap items-center justify-between gap-1.5 border-b border-gray-800 pb-2 text-sm font-bold">
        <span className="inline-flex min-w-0 items-center gap-1.5 text-gray-300">
          <Eye size={16} className="shrink-0" />
          <span className="truncate">{t('discord_ui.preview_title')}</span>
        </span>
        <div className="flex items-center gap-1.5">
          <span
            className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-extrabold ${
              mentionsAllowed ? 'bg-amber-900/50 text-amber-300' : 'bg-emerald-900/50 text-emerald-300'
            }`}
          >
            {mentionsAllowed ? <ShieldAlert size={16} /> : <ShieldCheck size={16} />}
            <span>
              {mentionsAllowed ? t('discord_ui.preview_mentions_on') : t('discord_ui.preview_mentions_off')}
            </span>
          </span>
          {onOpenFullscreen && (
          <button type="button" onClick={() => onOpenFullscreen?.()} title={t('discord_ui.preview_fullscreen_btn')} aria-label={t('discord_ui.preview_fullscreen_btn')} className="rounded-lg p-1 text-gray-400 transition hover:bg-gray-800 hover:text-white">
            <Maximize2 size={16} />
          </button>
          )}
        </div>
      </div>

      {/* EN: Stack avatar inline with sender header on narrow screens so content/Embed use full width.
          JA: 狭幅画面ではアバターを送信者ヘッダー行へ収め、本文・Embed が横幅全体を使えるようにする。 */}
      <div className="flex min-w-0 flex-col gap-1.5 sm:flex-row sm:items-start sm:gap-3">
        <img
          src={senderAvatarUrl}
          alt={senderName}
          onError={() => markBroken(senderAvatarUrl)}
          className="hidden h-9 w-9 shrink-0 rounded-full bg-gray-800 object-cover sm:block"
        />
        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="flex flex-wrap items-center gap-1.5">
            <img
              src={senderAvatarUrl}
              alt=""
              onError={() => markBroken(senderAvatarUrl)}
              className="h-6 w-6 shrink-0 rounded-full bg-gray-800 object-cover sm:hidden"
            />
            <span className="min-w-0 break-words text-sm font-bold text-white [overflow-wrap:anywhere]">
              {senderName}
            </span>
            <span className="shrink-0 rounded bg-[#5865F2] px-1.5 py-0.5 text-xs font-extrabold tracking-wide text-white">
              APP
            </span>
            <span className="text-sm text-gray-600 dark:text-gray-300">{samples.time}</span>
          </div>

          {contentText && (
            <p className="min-w-0 whitespace-pre-wrap break-words text-sm leading-relaxed text-gray-200 [overflow-wrap:anywhere]">
              {contentText}
            </p>
          )}

          {hasEmbedContent && (
            <div
              className="mt-1.5 min-w-0 overflow-hidden rounded-l-sm rounded-r-xl bg-gray-800/90 p-2.5 text-sm sm:p-3"
              style={{ borderLeft: `4px solid ${embedBorderColor}` }}
            >
              <div className="flex min-w-0 flex-col-reverse gap-2 sm:flex-row sm:items-start sm:justify-between sm:gap-3">
                <div className="min-w-0 flex-1 space-y-1.5">
                  {embedAuthorName && (
                    <div className="flex min-w-0 items-center gap-1.5 text-sm font-bold text-gray-200">
                      {embedAuthorIcon && <img src={embedAuthorIcon} alt="" onError={() => markBroken(embedAuthorIcon)} className="h-5 w-5 shrink-0 rounded-full object-cover" />}
                      <span className="min-w-0 break-words [overflow-wrap:anywhere]">{embedAuthorName}</span>
                    </div>
                  )}
                  {embedTitle && <p className="min-w-0 break-words font-black text-white [overflow-wrap:anywhere]">{embedTitle}</p>}
                  {embedDesc && <p className="min-w-0 whitespace-pre-wrap break-words text-gray-300 [overflow-wrap:anywhere]">{embedDesc}</p>}
                  {template.embed_fields.length > 0 && (
                    <div className="grid grid-cols-1 gap-2 pt-1 sm:grid-cols-2">
                      {template.embed_fields.map((field, idx) => (
                        <div key={idx} className={field.inline ? 'min-w-0 col-span-1' : 'min-w-0 sm:col-span-2'}>
                          <p className="min-w-0 break-words text-sm font-black text-gray-200 [overflow-wrap:anywhere]">
                            {expandPreviewText(field.name, samples) || '\u200b'}
                          </p>
                          <p className="min-w-0 whitespace-pre-wrap break-words text-sm text-gray-300 [overflow-wrap:anywhere]">
                            {expandPreviewText(field.value, samples) || '\u200b'}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
                {embedThumb && <img src={embedThumb} alt="" onError={() => markBroken(embedThumb)} className="h-10 w-10 shrink-0 rounded-xl bg-gray-900 object-cover sm:h-14 sm:w-14" />}
              </div>

              {embedImage && <img src={embedImage} alt="" onError={() => markBroken(embedImage)} className="mt-2 max-h-40 w-full rounded-xl bg-gray-900 object-cover" />}

              {(embedFooter || template.embed_timestamp) && (
                <div className="mt-2 flex min-w-0 items-center gap-1.5 text-sm text-gray-600 dark:text-gray-300">
                  {embedFooterIcon && <img src={embedFooterIcon} alt="" onError={() => markBroken(embedFooterIcon)} className="h-4 w-4 shrink-0 rounded-full object-cover" />}
                  <span className="min-w-0 break-words [overflow-wrap:anywhere]">
                    {embedFooter}{embedFooter && template.embed_timestamp ? ' • ' : ''}{template.embed_timestamp ? samples.timestamp : ''}
                  </span>
                </div>
              )}
            </div>
          )}

          {!contentText && !hasEmbedContent && (
            <p className="text-sm italic text-gray-500">{t('discord_ui.preview_empty')}</p>
          )}

          {usesIconAttachment && hasEmbedContent && (
            <p className="inline-flex min-w-0 items-start gap-1 break-words text-sm text-gray-600 dark:text-gray-300 [overflow-wrap:anywhere]">
              <Paperclip size={16} className="mt-0.5 shrink-0" />
              <span>{t('discord_ui.preview_attachment_note')}</span>
            </p>
          )}
        </div>
      </div>
    </div>
  )
}
