// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unit tests verifying touch-visible Discord placeholder picker, search/URL filtering, per-field "+ Var"
 *     portal insertion (including embed_fields and Discord->MC), responsive workspace tabs, fullscreen modal,
 *     template bar confirmations, single-pass preview safety, and server Discord cards.
 * JA: タッチ対応 Discord プレースホルダーピッカー、検索／URL 絞り込み、項目別「+ 変数」ポータル挿入
 *     （embed_fields・Discord→MC 含む）、レスポンシブ編集／プレビュータブ、全画面モーダル、テンプレート確認、
 *     単一パス安全プレビュー、およびサーバー Discord 設定カードの単体テスト。
 */

import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const {
  mockListPlaceholders,
  mockListGlobal,
  mockListServer,
  mockDeleteServer,
  mockDeleteGlobal,
  mockToastSuccess,
  mockToastError,
} = vi.hoisted(() => ({
  mockListPlaceholders: vi.fn(),
  mockListGlobal: vi.fn(),
  mockListServer: vi.fn(),
  mockDeleteServer: vi.fn(),
  mockDeleteGlobal: vi.fn(),
  mockToastSuccess: vi.fn(),
  mockToastError: vi.fn(),
}))

vi.mock('framer-motion', () => ({
  AnimatePresence: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  motion: {
    div: ({ children, ...props }: React.HTMLAttributes<HTMLDivElement> & Record<string, unknown>) => {
      const domProps = { ...props }
      delete domProps.initial
      delete domProps.animate
      delete domProps.exit
      delete domProps.transition
      return <div {...domProps}>{children}</div>
    },
  },
}))

vi.mock('react-hot-toast', () => ({
  default: {
    success: mockToastSuccess,
    error: mockToastError,
  },
}))

const mockTranslate = (key: string, params?: Record<string, string | number>): string => {
  const dict: Record<string, string> = {
    'discord_ph.label.player': 'Player Name',
    'discord_ph.desc.player': 'In-game username of the active player.',
    'discord_ph.label.server_name': 'Server Name',
    'discord_ph.desc.server_name': 'Configured display name of the server.',
    'discord_ph.label.server_icon_url': 'Server Icon',
    'discord_ph.desc.server_icon_url': 'Attaches local server-icon.png.',
    'discord_d2m_ph.label.role': 'Top Role Name',
    'discord_d2m_ph.desc.role': 'Highest-priority role assigned on Discord.',
  }
  let out = dict[key] ?? key
  if (params) {
    for (const [k, v] of Object.entries(params)) {
      out = out.replace(`{${k}}`, String(v))
    }
  }
  return out
}

const mockI18nValue = { lang: 'en' as const, t: mockTranslate }

vi.mock('@/contexts/I18nContext', () => ({
  useI18n: () => mockI18nValue,
}))

const mockAuthValue = {
  user: { id: 'u-1', username: 'admin', role: 'admin' },
  hasPermission: () => true,
  hasServerPermission: () => true,
}

vi.mock('@/hooks/useUiPreferences', () => ({
  useUiPreferences: () => ({ preferences: { advanced_open: true, dismissed_guides: [], home_seen_at: null, overview_layout: null } }),
}))

vi.mock('@/contexts/AuthContext', () => ({
  useAuth: () => mockAuthValue,
}))

vi.mock('@/lib/api', () => ({
  discordTemplatesApi: {
    listPlaceholders: mockListPlaceholders,
    listGlobal: mockListGlobal,
    listServer: mockListServer,
    deleteServer: mockDeleteServer,
    deleteGlobal: mockDeleteGlobal,
    createGlobal: vi.fn(),
    createServer: vi.fn(),
  },
}))

import DiscordMessageEditorFields from '@/components/discord/DiscordMessageEditorFields'
import DiscordMessagePreview from '@/components/discord/DiscordMessagePreview'
import DiscordPlaceholderInsertButton from '@/components/discord/DiscordPlaceholderInsertButton'
import DiscordPlaceholderPicker from '@/components/discord/DiscordPlaceholderPicker'
import DiscordResponsiveWorkspace from '@/components/discord/DiscordResponsiveWorkspace'
import DiscordTemplateBar from '@/components/discord/DiscordTemplateBar'
import ServerDiscordChatRelayCard from '@/components/server/settings/ServerDiscordChatRelayCard'
import ServerDiscordEventNotificationsCard from '@/components/server/settings/ServerDiscordEventNotificationsCard'
import {
  createDefaultDiscordTemplate,
  createDefaultServerDiscordConfig,
} from '@/lib/discordHelpers'
import type { DiscordPlaceholderDef, DiscordTemplateItem, MinecraftServer } from '@/types'

const SAMPLE_PLACEHOLDERS: DiscordPlaceholderDef[] = [
  {
    key: 'player',
    token: '{player}',
    category: 'player',
    label_key: 'discord_ph.label.player',
    description_key: 'discord_ph.desc.player',
    is_url: false,
    available_in: ['chat_relay', 'automation'],
    sample_value: 'Steve',
  },
  {
    key: 'server_name',
    token: '{server_name}',
    category: 'server',
    label_key: 'discord_ph.label.server_name',
    description_key: 'discord_ph.desc.server_name',
    is_url: false,
    available_in: ['chat_relay', 'server_event', 'automation', 'alert'],
    sample_value: 'Main Survival',
  },
  {
    key: 'server_icon_url',
    token: '{server_icon_url}',
    category: 'server',
    label_key: 'discord_ph.label.server_icon_url',
    description_key: 'discord_ph.desc.server_icon_url',
    is_url: true,
    available_in: ['chat_relay', 'server_event', 'automation', 'alert'],
    sample_value: 'attachment://server-icon.png',
  },
]

const SAMPLE_TEMPLATES: DiscordTemplateItem[] = [
  {
    id: 'builtin:server_start',
    name: 'server_start',
    category: 'server_event',
    scope: 'builtin',
    server_id: null,
    description: '',
    is_builtin: true,
    label_key: 'discord_tpl.builtin.server_start.label',
    description_key: 'discord_tpl.builtin.server_start.desc',
    template: createDefaultDiscordTemplate({
      content: 'Server {server_name} started',
      embed_enabled: true,
      embed_title: 'Online',
    }),
    created_at: null,
    updated_at: null,
  },
  {
    id: 'custom-srv-1',
    name: 'My Server Preset',
    category: 'server_event',
    scope: 'server',
    server_id: 'srv-1',
    description: '',
    is_builtin: false,
    label_key: '',
    description_key: '',
    template: createDefaultDiscordTemplate({ content: 'Custom preset body' }),
    created_at: null,
    updated_at: null,
  },
]

const SAMPLE_SERVER: MinecraftServer = {
  id: 'srv-1',
  name: 'survival-main',
  display_name: 'Survival Main',
  server_type: 'paper',
  mc_version: '1.21.11',
  directory: '/servers/survival-main',
  port: 25565,
  status: 'running',
  max_memory: '4G',
  min_memory: '2G',
  auto_restart: false,
  auto_start: false,
  java_path: '',
  jar_ready: true,
  has_custom_icon: true,
} as unknown as MinecraftServer

function setSelectValue(select: HTMLSelectElement, value: string): void {
  const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value')?.set
  setter?.call(select, value)
  select.dispatchEvent(new Event('change', { bubbles: true }))
}

function setInputValue(input: HTMLInputElement, value: string): void {
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set
  setter?.call(input, value)
  input.dispatchEvent(new Event('input', { bubbles: true }))
  input.dispatchEvent(new Event('change', { bubbles: true }))
}

function findButtonByText(root: ParentNode, text: string): HTMLButtonElement {
  const btn = Array.from(root.querySelectorAll('button')).find((b) =>
    b.textContent?.includes(text),
  )
  if (!btn) {
    throw new Error(`Button containing "${text}" not found`)
  }
  return btn
}

describe('Discord placeholders, portal picker, responsive preview, relay, and event controls', () => {
  let container: HTMLDivElement
  let root: Root

  beforeEach(() => {
    ;(globalThis as unknown as { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true
    container = document.createElement('div')
    document.body.appendChild(container)
    root = createRoot(container)
    mockListPlaceholders.mockResolvedValue({ data: SAMPLE_PLACEHOLDERS })
    mockListGlobal.mockResolvedValue({ data: SAMPLE_TEMPLATES })
    mockListServer.mockResolvedValue({ data: SAMPLE_TEMPLATES })
    mockDeleteServer.mockResolvedValue({ data: { deleted: true } })
    mockDeleteGlobal.mockResolvedValue({ data: { deleted: true } })
    mockToastSuccess.mockClear()
    mockToastError.mockClear()
    mockDeleteServer.mockClear()
  })

  afterEach(async () => {
    await act(async () => {
      root.unmount()
    })
    container.remove()
  })

  it('shows touch-visible bilingual descriptions, filters via search and URL toggle, and inserts token', async () => {
    const onInsert = vi.fn()
    await act(async () => {
      root.render(
        <DiscordPlaceholderPicker
          context="alert"
          placeholders={SAMPLE_PLACEHOLDERS}
          defaultUrlOnly={true}
          onInsert={onInsert}
        />,
      )
    })

    // EN: URL-only mode pre-filters to URL variables when opened from a URL field.
    // JA: URL 項目からの表示時は URL 系変数のみが初期フィルタされる。
    expect(container.textContent).toContain('{server_icon_url}')
    expect(container.textContent).toContain('Attaches local server-icon.png.')
    expect(container.textContent).not.toContain('{player}')

    // EN: Toggle to show all variables, confirming touch-visible label, description, and sample.
    // JA: 全件表示へ切替後、ホバー不要でラベル・説明・サンプルが DOM に描画されることを確認。
    await act(async () => {
      findButtonByText(container, 'discord_ui.ph_show_all_vars').click()
    })
    expect(container.textContent).toContain('Player Name')
    expect(container.textContent).toContain('In-game username of the active player.')
    expect(container.textContent).toContain('Steve')

    const playerBtn = findButtonByText(container, '{player}')
    const serverBtn = findButtonByText(container, '{server_name}')
    expect(playerBtn.className).toContain('border-dashed')
    expect(serverBtn.className).not.toContain('border-dashed')

    // EN: Search filters by description keyword.
    // JA: 説明文のキーワード検索で絞り込まれることを検証。
    const searchInput = container.querySelector('input[type="text"]') as HTMLInputElement
    await act(async () => {
      setInputValue(searchInput, 'display name')
    })
    expect(container.textContent).toContain('{server_name}')
    expect(container.textContent).not.toContain('{player}')

    await act(async () => {
      findButtonByText(container, '{server_name}').click()
    })
    expect(onInsert).toHaveBeenCalledWith('{server_name}')
  })

  it('opens portal popover/sheet from "+ Var", inserts into field, and closes automatically', async () => {
    const onInsert = vi.fn()
    await act(async () => {
      root.render(
        <DiscordPlaceholderInsertButton
          context="automation"
          placeholders={SAMPLE_PLACEHOLDERS}
          isUrlField={true}
          fieldLabel="Thumbnail URL"
          onInsert={onInsert}
        />,
      )
    })

    await act(async () => {
      findButtonByText(container, 'discord_ui.insert_var_btn').click()
    })
    const dialog = document.body.querySelector('[role="dialog"]')
    expect(dialog).toBeTruthy()
    expect(dialog?.textContent).toContain('{server_icon_url}')

    await act(async () => {
      findButtonByText(dialog!, '{server_icon_url}').click()
    })
    expect(onInsert).toHaveBeenCalledWith('{server_icon_url}')
    expect(document.body.querySelector('[role="dialog"]')).toBeNull()
  })

  it('inserts placeholders directly into embed_fields name and value via per-field triggers', async () => {
    let tpl = createDefaultDiscordTemplate({
      embed_enabled: true,
      embed_fields: [{ name: 'Stat: ', value: 'Val: ', inline: true }],
    })
    const onChange = vi.fn((next) => {
      tpl = next
    })
    await act(async () => {
      root.render(
        <DiscordMessageEditorFields
          value={tpl}
          placeholderContext="automation"
          onChange={onChange}
        />,
      )
    })

    const triggers = Array.from(container.querySelectorAll('button')).filter((b) =>
      b.textContent?.includes('discord_ui.insert_var_btn'),
    )
    expect(triggers.length).toBeGreaterThanOrEqual(4)

    // EN: Last two "+ Var" triggers belong to embed_fields[0] name and value.
    // JA: 末尾 2 つの「+ 変数」ボタンが embed_fields[0] の name / value に対応する。
    await act(async () => {
      triggers[triggers.length - 1].click()
    })
    const dialog = document.body.querySelector('[role="dialog"]')
    expect(dialog).toBeTruthy()
    await act(async () => {
      findButtonByText(dialog!, '{server_name}').click()
    })
    expect(tpl.embed_fields[0].value).toContain('{server_name}')
  })

  it('applies templates immediately when empty, confirms overwrite when non-empty, and deletes custom templates', async () => {
    const onApply = vi.fn()
    await act(async () => {
      root.render(
        <DiscordTemplateBar
          serverId="srv-1"
          category="server_event"
          currentTemplate={createDefaultDiscordTemplate()}
          templates={SAMPLE_TEMPLATES}
          onApply={onApply}
        />,
      )
    })
    await act(async () => {
      setSelectValue(container.querySelector('select') as HTMLSelectElement, 'builtin:server_start')
    })
    await act(async () => {
      findButtonByText(container, 'discord_ui.tpl_apply_btn').click()
    })
    expect(onApply).toHaveBeenCalledTimes(1)

    onApply.mockClear()
    await act(async () => {
      root.render(
        <DiscordTemplateBar
          serverId="srv-1"
          category="server_event"
          currentTemplate={createDefaultDiscordTemplate({ content: 'Existing message' })}
          templates={SAMPLE_TEMPLATES}
          onApply={onApply}
        />,
      )
    })
    await act(async () => {
      setSelectValue(container.querySelector('select') as HTMLSelectElement, 'builtin:server_start')
    })
    await act(async () => {
      findButtonByText(container, 'discord_ui.tpl_apply_btn').click()
    })
    expect(onApply).not.toHaveBeenCalled()
    await act(async () => {
      findButtonByText(container, 'discord_ui.tpl_overwrite_confirm').click()
    })
    expect(onApply).toHaveBeenCalledTimes(1)

    await act(async () => {
      setSelectValue(container.querySelector('select') as HTMLSelectElement, 'custom-srv-1')
    })
    await act(async () => {
      (container.querySelector('button[aria-label="discord_ui.tpl_delete_btn"]') as HTMLButtonElement).click()
    })
    await act(async () => {
      findButtonByText(container, 'common.delete').click()
    })
    expect(mockDeleteServer).toHaveBeenCalledWith('srv-1', 'custom-srv-1')
  })

  it('switches Edit/Preview mobile tabs and opens fullscreen preview modal in DiscordResponsiveWorkspace', async () => {
    await act(async () => {
      root.render(
        <DiscordResponsiveWorkspace
          editor={<div data-testid="editor-slot">Editor Content</div>}
          previewProps={{
            context: 'automation',
            serverName: 'Survival',
            template: createDefaultDiscordTemplate({ content: 'Hello preview' }),
          }}
        />,
      )
    })
    expect(container.textContent).toContain('discord_ui.tab_edit')
    expect(container.textContent).toContain('discord_ui.tab_preview')

    await act(async () => {
      findButtonByText(container, 'discord_ui.tab_preview').click()
    })
    expect(container.textContent).toContain('Hello preview')

    const expandBtn = container.querySelector(
      'button[aria-label="discord_ui.preview_fullscreen_btn"]',
    ) as HTMLButtonElement
    await act(async () => {
      expandBtn.click()
    })
    const modal = document.body.querySelector('[role="dialog"]')
    expect(modal).toBeTruthy()
    expect(modal?.textContent).toContain('discord_ui.preview_fullscreen_title')
    expect(modal?.textContent).toContain('Hello preview')
  })

  it('expands sample values in a single pass, shows attachment note, and reflects allow_mentions badge', async () => {
    await act(async () => {
      root.render(
        <DiscordMessagePreview
          context="automation"
          serverName="{player}"
          template={createDefaultDiscordTemplate({
            content: 'Server={server_name} Player={player}',
            embed_enabled: true,
            embed_title: 'Status',
            embed_thumbnail_url: '{server_icon_url}',
            allow_mentions: false,
          })}
        />,
      )
    })
    expect(container.textContent).toContain('Server={player} Player=Steve')
    expect(container.textContent).toContain('discord_ui.preview_attachment_note')
    expect(container.textContent).toContain('discord_ui.preview_mentions_off')

    await act(async () => {
      root.render(
        <DiscordMessagePreview
          context="automation"
          serverName="Survival"
          template={createDefaultDiscordTemplate({ content: 'Ping!', allow_mentions: true })}
        />,
      )
    })
    expect(container.textContent).toContain('discord_ui.preview_mentions_on')
  })

  it('updates MC-to-Discord mode and inserts Discord-to-MC variables via explained picker', async () => {
    const onChange = vi.fn()
    await act(async () => {
      root.render(
        <ServerDiscordChatRelayCard
          server={SAMPLE_SERVER}
          config={createDefaultServerDiscordConfig()}
          disabled={false}
          onChange={onChange}
        />,
      )
    })

    await act(async () => {
      setSelectValue(container.querySelector('select') as HTMLSelectElement, 'embed')
    })
    expect(onChange.mock.calls[0][0].mc_to_discord.mode).toBe('embed')

    onChange.mockClear()
    await act(async () => {
      findButtonByText(container, 'discord_ui.relay_tab_discord_to_mc').click()
    })
    await act(async () => {
      findButtonByText(container, 'discord_ui.insert_var_btn').click()
    })
    const dialog = document.body.querySelector('[role="dialog"]')
    expect(dialog).toBeTruthy()
    expect(dialog?.textContent).toContain('Top Role Name')
    expect(dialog?.textContent).toContain('Highest-priority role assigned on Discord.')
    await act(async () => {
      findButtonByText(dialog!, '{role}').click()
    })
    expect(onChange.mock.calls[0][0].discord_to_mc.format_template).toContain('{role}')
  })

  it('switches server event pills and toggles custom template and enabled flags', async () => {
    let latest = createDefaultServerDiscordConfig()
    const onChange = vi.fn((next) => {
      latest = next
    })
    await act(async () => {
      root.render(
        <ServerDiscordEventNotificationsCard
          server={SAMPLE_SERVER}
          config={latest}
          disabled={false}
          onChange={onChange}
        />,
      )
    })
    await act(async () => {
      findButtonByText(container, 'discord_event.label.crash').click()
    })
    const boxes = Array.from(container.querySelectorAll('input[type="checkbox"]')) as HTMLInputElement[]
    await act(async () => {
      boxes[1].click()
    })
    expect(latest.events.crash.use_custom_template).toBe(true)

    await act(async () => {
      root.render(
        <ServerDiscordEventNotificationsCard
          server={SAMPLE_SERVER}
          config={latest}
          disabled={false}
          onChange={onChange}
        />,
      )
    })
    const updatedBoxes = Array.from(container.querySelectorAll('input[type="checkbox"]')) as HTMLInputElement[]
    await act(async () => {
      updatedBoxes[0].click()
    })
    expect(latest.events.crash.enabled).toBe(false)
  })
})
