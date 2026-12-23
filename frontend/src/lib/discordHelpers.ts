// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Pure helpers for Discord message templates, dynamic placeholder catalogs, caret insertion, and safe previews.
 * JA: Discord メッセージテンプレート、動的プレースホルダー定義、カーソル位置挿入、および安全プレビューの純粋ヘルパー群。
 */

import type {
  DiscordEmbedFieldSpec,
  DiscordMessageTemplatePayload,
  DiscordPlaceholderContext,
  DiscordPlaceholderDef,
  ServerDiscordCustomizationConfig,
  ServerDiscordEventKey,
  ServerDiscordEventRule,
  ServerDiscordToMcColor,
} from '@/types'

const ALL_CONTEXTS: DiscordPlaceholderContext[] = ['chat_relay', 'server_event', 'automation', 'alert']
const PLACEHOLDER_RE = /\{([a-zA-Z0-9_]+)\}/g

export const SERVER_DISCORD_EVENT_KEYS: readonly ServerDiscordEventKey[] = [
  'start',
  'stop',
  'crash',
  'restart',
  'force_kill',
  'backup',
]

export const DISCORD_BRAND_HEX = '#5865F2'

export const EMPTY_DISCORD_TEMPLATE: DiscordMessageTemplatePayload = {
  content: '',
  embed_enabled: false,
  embed_title: '',
  embed_description: '',
  embed_color: DISCORD_BRAND_HEX,
  embed_author_name: '',
  embed_author_icon_url: '',
  embed_thumbnail_url: '',
  embed_image_url: '',
  embed_footer: '',
  embed_footer_icon_url: '',
  embed_timestamp: false,
  embed_fields: [],
  webhook_username: '',
  webhook_avatar_url: '',
  allow_mentions: false,
}

export function createDefaultDiscordTemplate(
  partial?: Partial<DiscordMessageTemplatePayload> | null,
): DiscordMessageTemplatePayload {
  const src = partial ?? {}
  const fields: DiscordEmbedFieldSpec[] = Array.isArray(src.embed_fields)
    ? src.embed_fields.map((f) => ({
        name: String(f?.name ?? ''),
        value: String(f?.value ?? ''),
        inline: Boolean(f?.inline),
      }))
    : []
  return {
    content: String(src.content ?? ''),
    embed_enabled: Boolean(src.embed_enabled),
    embed_title: String(src.embed_title ?? ''),
    embed_description: String(src.embed_description ?? ''),
    embed_color: String(src.embed_color || DISCORD_BRAND_HEX),
    embed_author_name: String(src.embed_author_name ?? ''),
    embed_author_icon_url: String(src.embed_author_icon_url ?? ''),
    embed_thumbnail_url: String(src.embed_thumbnail_url ?? ''),
    embed_image_url: String(src.embed_image_url ?? ''),
    embed_footer: String(src.embed_footer ?? ''),
    embed_footer_icon_url: String(src.embed_footer_icon_url ?? ''),
    embed_timestamp: Boolean(src.embed_timestamp),
    embed_fields: fields,
    webhook_username: String(src.webhook_username ?? ''),
    webhook_avatar_url: String(src.webhook_avatar_url ?? ''),
    allow_mentions: Boolean(src.allow_mentions),
  }
}

export function createDefaultServerDiscordConfig(
  raw?: Partial<ServerDiscordCustomizationConfig> | null,
): ServerDiscordCustomizationConfig {
  const src = raw ?? {}
  const events: Record<string, ServerDiscordEventRule> = {}
  const rawEvents = src.events ?? {}
  for (const key of SERVER_DISCORD_EVENT_KEYS) {
    const r = rawEvents[key]
    events[key] = {
      enabled: r?.enabled ?? true,
      allow_mentions: Boolean(r?.allow_mentions),
      use_custom_template: Boolean(r?.use_custom_template),
      template: createDefaultDiscordTemplate(r?.template),
    }
  }
  const mcMode = src.mc_to_discord?.mode
  const avatarStyle = src.mc_to_discord?.avatar_style
  const bedrockMode = src.discord_to_mc?.bedrock_mode
  return {
    mc_to_discord: {
      mode: mcMode === 'embed' || mcMode === 'webhook_persona' ? mcMode : 'plain',
      avatar_style: avatarStyle === '3d' ? '3d' : '2d',
      template: createDefaultDiscordTemplate(src.mc_to_discord?.template),
    },
    discord_to_mc: {
      format_template:
        src.discord_to_mc?.format_template || '[Discord] {display_name}: {message}',
      color: (src.discord_to_mc?.color || 'aqua') as ServerDiscordToMcColor,
      bedrock_mode: bedrockMode === 'tellraw' ? 'tellraw' : 'say',
    },
    events,
  }
}

function ph(
  key: string,
  category: DiscordPlaceholderDef['category'],
  sample_value: string,
  opts?: { is_url?: boolean; available_in?: DiscordPlaceholderContext[]; requires?: string },
): DiscordPlaceholderDef {
  return {
    key,
    token: `{${key}}`,
    category,
    label_key: `discord_ph.label.${key}`,
    description_key: `discord_ph.desc.${key}`,
    is_url: Boolean(opts?.is_url),
    available_in: opts?.available_in ?? ALL_CONTEXTS,
    sample_value,
    requires: opts?.requires ?? '',
  }
}

export const FALLBACK_DISCORD_PLACEHOLDERS: DiscordPlaceholderDef[] = [
  // Player
  ph('player', 'player', 'Steve', { available_in: ['chat_relay', 'automation'], requires: 'player' }),
  ph('player_uuid', 'player', '8667ba71-b85a-4004-af54-457a9734eed7', {
    available_in: ['chat_relay', 'automation'], requires: 'player',
  }),
  ph('player_xuid', 'player', '2535432196048835', { available_in: ['chat_relay', 'automation'], requires: 'player' }),
  ph('player_avatar_2d_url', 'player', 'https://mc-heads.net/avatar/MHF_Steve/128', {
    is_url: true,
    available_in: ['chat_relay', 'automation'], requires: 'player',
  }),
  ph('player_avatar_3d_url', 'player', 'https://mc-heads.net/head/MHF_Steve/128', {
    is_url: true,
    available_in: ['chat_relay', 'automation'], requires: 'player',
  }),
  ph('player_edition', 'player', 'Java', { available_in: ['chat_relay', 'automation'], requires: 'player' }),
  // Server
  ph('server_name', 'server', 'Main Survival'),
  ph('server_slug', 'server', 'survival-main'),
  ph('server_id', 'server', 'srv-example-01'),
  ph('server_icon_url', 'server', 'attachment://server-icon.png', { is_url: true }),
  ph('server_type', 'server', 'paper'),
  ph('mc_version', 'server', '1.21.11'),
  ph('server_status', 'server', 'running'),
  ph('server_port', 'server', '25565'),
  // Runtime & metrics
  ph('online_players', 'metrics', '3'),
  ph('max_players', 'metrics', '20'),
  ph('player_list', 'metrics', 'Steve, Alex, CreeperFan'),
  ph('cpu_percent', 'metrics', '24.5%'),
  ph('memory_mb', 'metrics', '2048 MB'),
  ph('tps', 'metrics', '20.0'),
  ph('mspt', 'metrics', '12.4 ms'),
  ph('uptime', 'metrics', '3h 42m'),
  // Context-specific
  ph('message', 'context', 'Hello everyone!', { available_in: ['chat_relay'] }),
  ph('event', 'context', 'start', { available_in: ['server_event', 'automation'], requires: 'event' }),
  ph('event_label', 'context', 'Started', { available_in: ['server_event', 'automation'], requires: 'event' }),
  ph('detail', 'context', 'Startup completed normally.', {
    available_in: ['server_event', 'automation', 'alert'], requires: 'detail',
  }),
  ph('profile_name', 'context', 'Nightly Maintenance', { available_in: ['automation'] }),
  ph('task_name', 'context', 'discord_send', { available_in: ['automation'] }),
  ph('trigger_reason', 'context', 'cron', { available_in: ['automation'] }),
  ph('backup_filename', 'context', 'world-20261221-0400.zip', {
    available_in: ['server_event', 'automation'], requires: 'backup',
  }),
  ph('backup_size', 'context', '512.4 MB', { available_in: ['server_event', 'automation'], requires: 'backup' }),
  ph('alert_severity', 'context', 'warning', { available_in: ['alert'] }),
  ph('alert_metric', 'context', 'mc_cpu_percent', { available_in: ['alert'] }),
  ph('alert_value', 'context', '92.3%', { available_in: ['alert'] }),
  ph('alert_threshold', 'context', '85%', { available_in: ['alert'] }),
  ph('alert_rule_name', 'context', 'High CPU Alert', { available_in: ['alert'] }),
  // Time & Discord timestamps
  ph('timestamp', 'time', '2026-12-21 12:00:00 JST'),
  ph('date', 'time', '2026-12-21'),
  ph('time', 'time', '12:00:00'),
  ph('unix_time', 'time', '1797822000'),
  ph('discord_timestamp', 'time', '<t:1797822000:F>'),
  ph('discord_relative_time', 'time', '<t:1797822000:R>'),
]

export const DISCORD_TO_MC_PLACEHOLDERS = [
  '{author}',
  '{display_name}',
  '{role}',
  '{channel}',
  '{message}',
  '{attachments}',
] as const

export const DISCORD_TO_MC_PLACEHOLDER_DEFS: DiscordPlaceholderDef[] = [
  {
    key: 'author',
    token: '{author}',
    category: 'context',
    label_key: 'discord_d2m_ph.label.author',
    description_key: 'discord_d2m_ph.desc.author',
    is_url: false,
    available_in: ['chat_relay'],
    sample_value: 'steve_dc',
  },
  {
    key: 'display_name',
    token: '{display_name}',
    category: 'context',
    label_key: 'discord_d2m_ph.label.display_name',
    description_key: 'discord_d2m_ph.desc.display_name',
    is_url: false,
    available_in: ['chat_relay'],
    sample_value: 'Steve',
  },
  {
    key: 'role',
    token: '{role}',
    category: 'context',
    label_key: 'discord_d2m_ph.label.role',
    description_key: 'discord_d2m_ph.desc.role',
    is_url: false,
    available_in: ['chat_relay'],
    sample_value: 'Member',
  },
  {
    key: 'channel',
    token: '{channel}',
    category: 'context',
    label_key: 'discord_d2m_ph.label.channel',
    description_key: 'discord_d2m_ph.desc.channel',
    is_url: false,
    available_in: ['chat_relay'],
    sample_value: 'minecraft',
  },
  {
    key: 'message',
    token: '{message}',
    category: 'context',
    label_key: 'discord_d2m_ph.label.message',
    description_key: 'discord_d2m_ph.desc.message',
    is_url: false,
    available_in: ['chat_relay'],
    sample_value: 'Hello server!',
  },
  {
    key: 'attachments',
    token: '{attachments}',
    category: 'context',
    label_key: 'discord_d2m_ph.label.attachments',
    description_key: 'discord_d2m_ph.desc.attachments',
    is_url: false,
    available_in: ['chat_relay'],
    sample_value: '[Attachment: image.png]',
  },
]

export const DISCORD_URL_FIELD_KEYS: ReadonlySet<string> = new Set([
  'webhook_avatar_url',
  'embed_author_icon_url',
  'embed_thumbnail_url',
  'embed_image_url',
  'embed_footer_icon_url',
])

export const DISCORD_INSERTABLE_FIELD_KEYS: ReadonlySet<string> = new Set([
  'content',
  'webhook_username',
  'webhook_avatar_url',
  'embed_title',
  'embed_description',
  'embed_author_name',
  'embed_author_icon_url',
  'embed_thumbnail_url',
  'embed_image_url',
  'embed_footer',
  'embed_footer_icon_url',
])

export function isDiscordUrlFieldKey(fieldKey: string): boolean {
  return DISCORD_URL_FIELD_KEYS.has(fieldKey)
}

export const DISCORD_TO_MC_COLORS: readonly { value: ServerDiscordToMcColor; hex: string }[] = [
  { value: 'aqua', hex: '#55FFFF' },
  { value: 'gold', hex: '#FFAA00' },
  { value: 'green', hex: '#55FF55' },
  { value: 'yellow', hex: '#FFFF55' },
  { value: 'light_purple', hex: '#FF55FF' },
  { value: 'red', hex: '#FF5555' },
  { value: 'blue', hex: '#5555FF' },
  { value: 'white', hex: '#FFFFFF' },
  { value: 'gray', hex: '#AAAAAA' },
  { value: 'dark_aqua', hex: '#00AAAA' },
  { value: 'dark_green', hex: '#00AA00' },
]

export function isDiscordTemplateNonEmpty(
  tpl: Partial<DiscordMessageTemplatePayload> | null | undefined,
): boolean {
  if (!tpl) return false
  const textKeys: (keyof DiscordMessageTemplatePayload)[] = [
    'content',
    'embed_title',
    'embed_description',
    'embed_author_name',
    'embed_author_icon_url',
    'embed_thumbnail_url',
    'embed_image_url',
    'embed_footer',
    'embed_footer_icon_url',
    'webhook_username',
    'webhook_avatar_url',
  ]
  if (textKeys.some((k) => String(tpl[k] ?? '').trim() !== '')) return true
  return Array.isArray(tpl.embed_fields) && tpl.embed_fields.length > 0
}

export function insertTextAtCaret(
  el: HTMLInputElement | HTMLTextAreaElement | null,
  currentValue: string,
  token: string,
): { nextValue: string; nextCursor: number } {
  const value = String(currentValue ?? '')
  if (!el || typeof el.selectionStart !== 'number' || typeof el.selectionEnd !== 'number') {
    const nextValue = value + token
    return { nextValue, nextCursor: nextValue.length }
  }
  const start = Math.max(0, Math.min(el.selectionStart, value.length))
  const end = Math.max(start, Math.min(el.selectionEnd, value.length))
  const nextValue = value.slice(0, start) + token + value.slice(end)
  return { nextValue, nextCursor: start + token.length }
}

export function buildPreviewSampleValues(overrides?: {
  serverName?: string
  serverType?: string
  mcVersion?: string
  serverPort?: number | string
  serverIconUrl?: string | null
  avatarStyle?: '2d' | '3d'
}): Record<string, string> {
  const out: Record<string, string> = {}
  for (const item of FALLBACK_DISCORD_PLACEHOLDERS) {
    out[item.key] = item.sample_value
  }
  if (overrides?.serverName) out.server_name = overrides.serverName
  if (overrides?.serverType) out.server_type = overrides.serverType
  if (overrides?.mcVersion) out.mc_version = overrides.mcVersion
  if (overrides?.serverPort !== undefined && overrides.serverPort !== '') {
    out.server_port = String(overrides.serverPort)
  }
  out.server_icon_url = overrides?.serverIconUrl || '/images/icon-grass.svg'
  if (overrides?.avatarStyle === '3d') {
    out.player_avatar_2d_url = 'https://mc-heads.net/avatar/MHF_Steve/128'
    out.player_avatar_3d_url = 'https://mc-heads.net/head/MHF_Steve/128'
  }
  return out
}

export function expandPreviewText(raw: string, values: Record<string, string>): string {
  if (!raw) return ''
  return String(raw).replace(PLACEHOLDER_RE, (full, key: string) => {
    if (Object.prototype.hasOwnProperty.call(values, key)) {
      return values[key]
    }
    return full
  })
}

export function isSafePreviewImageUrl(url: string): boolean {
  const trimmed = String(url ?? '').trim()
  if (!trimmed) return false
  if (trimmed.startsWith('/') && !trimmed.startsWith('//')) return true
  try {
    const parsed = new URL(trimmed)
    return parsed.protocol === 'https:' || parsed.protocol === 'http:'
  } catch {
    return false
  }
}

export function extractTemplateFromAutomationParams(
  params: Record<string, any> | undefined | null,
): DiscordMessageTemplatePayload {
  const p = params ?? {}
  return createDefaultDiscordTemplate({
    content: p.content,
    embed_enabled: Boolean(p.embed_enabled),
    embed_title: p.embed_title,
    embed_description: p.embed_description,
    embed_color: p.embed_color || DISCORD_BRAND_HEX,
    embed_author_name: p.embed_author_name,
    embed_author_icon_url: p.embed_author_icon_url,
    embed_thumbnail_url: p.embed_thumbnail_url,
    embed_image_url: p.embed_image_url,
    embed_footer: p.embed_footer,
    embed_footer_icon_url: p.embed_footer_icon_url,
    embed_timestamp: Boolean(p.embed_timestamp),
    embed_fields: Array.isArray(p.embed_fields) ? p.embed_fields : [],
    webhook_username: p.webhook_username,
    webhook_avatar_url: p.webhook_avatar_url,
    allow_mentions: Boolean(p.allow_mentions),
  })
}

export function mergeTemplateIntoAutomationParams(
  currentParams: Record<string, any> | undefined | null,
  tpl: DiscordMessageTemplatePayload,
): Record<string, any> {
  return {
    ...(currentParams ?? {}),
    content: tpl.content,
    embed_enabled: tpl.embed_enabled,
    embed_title: tpl.embed_title,
    embed_description: tpl.embed_description,
    embed_color: tpl.embed_color || DISCORD_BRAND_HEX,
    embed_author_name: tpl.embed_author_name,
    embed_author_icon_url: tpl.embed_author_icon_url,
    embed_thumbnail_url: tpl.embed_thumbnail_url,
    embed_image_url: tpl.embed_image_url,
    embed_footer: tpl.embed_footer,
    embed_footer_icon_url: tpl.embed_footer_icon_url,
    embed_timestamp: tpl.embed_timestamp,
    embed_fields: tpl.embed_fields,
    webhook_username: tpl.webhook_username,
    webhook_avatar_url: tpl.webhook_avatar_url,
    allow_mentions: tpl.allow_mentions,
  }
}

const AUTOMATION_REQUIREMENTS: ReadonlyMap<string, string> = new Map(
  FALLBACK_DISCORD_PLACEHOLDERS.filter((item) => item.requires).map((item) => [item.key, item.requires as string]),
)

/**
 * EN: List placeholders used in Discord tasks that the automation's trigger can never fill.
 * JA: Discord 送信タスクで使われている変数のうち、このトリガーでは値を得られないものを列挙する。
 */
export function findUnfillablePlaceholders(
  tasks: Array<{ task_type: string; enabled?: boolean; params?: Record<string, any> }>,
  availability: Record<string, string> | null,
): string[] {
  if (!availability) return []
  const used = new Set<string>()
  for (const task of tasks) {
    if (task.task_type !== 'discord_send' || task.enabled === false) continue
    for (const match of JSON.stringify(task.params ?? {}).matchAll(PLACEHOLDER_RE)) used.add(match[1])
  }
  return [...used].filter((key) => availability[AUTOMATION_REQUIREMENTS.get(key) ?? ''] === 'none').map((key) => `{${key}}`)
}
