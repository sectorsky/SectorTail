// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unit tests covering DiscordBotTokenSourceField, payload builders for Bot credential linking,
 *     DiscordCredentialsPanel in-use badges / 409 error handling, and Bedrock version live previews.
 * JA: DiscordBotTokenSourceField、Bot 資格情報連携ペイロード生成、DiscordCredentialsPanel の
 *     使用中バッジ・409 エラー表示、および統合版 bedrock_version ライブプレビュー反映の単体テスト。
 */

import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const { mockListGlobal, mockListServer, mockDeleteGlobal, mockToastError, mockToastSuccess } = vi.hoisted(() => ({
  mockListGlobal: vi.fn(),
  mockListServer: vi.fn(),
  mockDeleteGlobal: vi.fn(),
  mockToastError: vi.fn(),
  mockToastSuccess: vi.fn(),
}))

vi.mock('framer-motion', () => ({
  AnimatePresence: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  motion: {
    div: ({ children, ...props }: React.HTMLAttributes<HTMLDivElement>) => <div {...props}>{children}</div>,
    p: ({ children, ...props }: React.HTMLAttributes<HTMLParagraphElement>) => <p {...props}>{children}</p>,
    span: ({ children, ...props }: React.HTMLAttributes<HTMLSpanElement>) => <span {...props}>{children}</span>,
    button: ({ children, ...props }: React.ButtonHTMLAttributes<HTMLButtonElement>) => <button {...props}>{children}</button>,
  },
}))

vi.mock('next/link', () => ({
  default: ({ href, children, ...props }: React.AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}))

vi.mock('react-hot-toast', () => ({
  default: {
    success: mockToastSuccess,
    error: mockToastError,
  },
}))

const mockTranslate = (key: string, params?: Record<string, string | number>): string => {
  let out = key
  if (params) {
    for (const [k, v] of Object.entries(params)) {
      out = out.replace(`{${k}}`, String(v))
    }
    return `${out} (${JSON.stringify(params)})`
  }
  return out
}

vi.mock('@/contexts/I18nContext', () => ({
  useI18n: () => ({ lang: 'en', t: mockTranslate }),
}))

vi.mock('@/hooks/useUiPreferences', () => ({
  useUiPreferences: () => ({ preferences: { advanced_open: true, dismissed_guides: [], home_seen_at: null, overview_layout: null } }),
}))

vi.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({
    user: { id: 'u-1', username: 'admin', role: 'admin' },
    hasPermission: () => true,
    hasServerPermission: () => true,
  }),
}))

vi.mock('@/lib/api', () => ({
  discordCredentialsApi: {
    listGlobal: mockListGlobal,
    listServer: mockListServer,
    deleteGlobal: mockDeleteGlobal,
    deleteServer: vi.fn(),
    updateGlobal: vi.fn(),
    updateServer: vi.fn(),
    createGlobal: vi.fn(),
    createServer: vi.fn(),
  },
}))

vi.mock('@/components/discord/DiscordResponsiveWorkspace', () => ({
  default: ({ previewProps }: { previewProps: Record<string, unknown> }) => (
    <div data-testid="preview-mc-version">{String(previewProps.mcVersion || '')}</div>
  ),
}))

vi.mock('@/components/discord/DiscordTemplateBar', () => ({
  default: () => <div data-testid="template-bar" />,
}))

vi.mock('@/components/discord/DiscordMessageEditorFields', () => ({
  default: () => <div data-testid="editor-fields" />,
}))

import DiscordBotTokenSourceField from '@/components/discord/DiscordBotTokenSourceField'
import DiscordCredentialsPanel from '@/components/discord/DiscordCredentialsPanel'
import DiscordSendTaskEnhancer from '@/components/automation/tasks/DiscordSendTaskEnhancer'
import ServerDiscordChatRelayCard from '@/components/server/settings/ServerDiscordChatRelayCard'
import ServerDiscordEventNotificationsCard from '@/components/server/settings/ServerDiscordEventNotificationsCard'
import { buildCreateServerPayload } from '@/lib/createServerPayload'
import { createDefaultServerDiscordConfig } from '@/lib/discordHelpers'
import type { DiscordCredentialSetSafe } from '@/lib/automation/taskTypes'
import { computeDirtyMap, createInitialServerSettingsForm } from '@/lib/serverSettings'
import { buildIntegrationsTabPayload } from '@/lib/serverSettingsPayloads'
import type { MinecraftServer } from '@/types'

const BOT_OPTIONS: DiscordCredentialSetSafe[] = [
  {
    id: 'bot-g-1',
    scope: 'global',
    server_id: null,
    name: 'Global Main Bot',
    kind: 'bot',
    has_secret: true,
    has_default_channel_id: true,
    default_channel_id: '123456789012345678',
    description: '',
    is_enabled: true,
    linked_server_count: 2,
    linked_server_names: ['Alpha', 'Beta'],
    created_at: '',
    updated_at: '',
  },
  {
    id: 'bot-s-1',
    scope: 'server',
    server_id: 'srv-1',
    name: 'Disabled Server Bot',
    kind: 'bot',
    has_secret: true,
    has_default_channel_id: false,
    default_channel_id: '',
    description: '',
    is_enabled: false,
    linked_server_count: 0,
    linked_server_names: [],
    created_at: '',
    updated_at: '',
  },
]

const SAMPLE_BEDROCK_SERVER = {
  id: 'srv-bds',
  name: 'bds',
  display_name: 'Bedrock World',
  server_type: 'bedrock',
  mc_version: '1.21.0',
  bedrock_version: '1.21.90.3',
  port: 19132,
  status: 'running',
  has_custom_icon: false,
  discord_bot_credential_id: 'bot-g-1',
  discord_bot_token_source: 'credential',
  discord_config: createDefaultServerDiscordConfig(),
} as unknown as MinecraftServer

describe('DiscordBotTokenSourceField and credential linking payloads', () => {
  let container: HTMLDivElement
  let root: Root

  beforeEach(() => {
    container = document.createElement('div')
    document.body.appendChild(container)
    root = createRoot(container)
    mockListGlobal.mockResolvedValue({ data: BOT_OPTIONS })
    mockListServer.mockResolvedValue({ data: [] })
    mockDeleteGlobal.mockReset()
    mockToastError.mockReset()
    mockToastSuccess.mockReset()
  })

  afterEach(() => {
    act(() => root.unmount())
    container.remove()
  })

  it('toggles modes, shows channel fallback hint, disabled warning, and empty-state shortcut', () => {
    const onChangeMode = vi.fn()
    const onOpenPanel = vi.fn()

    act(() => {
      root.render(
        <DiscordBotTokenSourceField
          mode="credential"
          credentialId="bot-g-1"
          directToken=""
          options={BOT_OPTIONS}
          loadingOptions={false}
          showServerPanelShortcut
          inputClassName="input"
          onChangeMode={onChangeMode}
          onChangeCredentialId={vi.fn()}
          onChangeDirectToken={vi.fn()}
          onOpenCredentialsPanel={onOpenPanel}
        />,
      )
    })

    expect(container.textContent).toContain('server_settings.discord_bot_cred_channel_fallback_hint')
    expect(container.textContent).toContain('123456789012345678')

    // Disabled credential displays warning
    act(() => {
      root.render(
        <DiscordBotTokenSourceField
          mode="credential"
          credentialId="bot-s-1"
          directToken=""
          options={BOT_OPTIONS}
          loadingOptions={false}
          showServerPanelShortcut
          inputClassName="input"
          onChangeMode={onChangeMode}
          onChangeCredentialId={vi.fn()}
          onChangeDirectToken={vi.fn()}
          onOpenCredentialsPanel={onOpenPanel}
        />,
      )
    })
    expect(container.textContent).toContain('server_settings.discord_bot_cred_disabled_warn')

    // Missing linked credential warns even when options list is empty
    act(() => {
      root.render(
        <DiscordBotTokenSourceField
          mode="credential"
          credentialId="deleted-id"
          directToken=""
          linkedCredentialName={null}
          linkedCredentialEnabled={false}
          options={[]}
          loadingOptions={false}
          showServerPanelShortcut
          inputClassName="input"
          onChangeMode={onChangeMode}
          onChangeCredentialId={vi.fn()}
          onChangeDirectToken={vi.fn()}
          onOpenCredentialsPanel={onOpenPanel}
        />,
      )
    })
    expect(container.textContent).toContain('server_settings.discord_bot_cred_empty_hint')
    expect(container.textContent).toContain('server_settings.discord_bot_cred_missing_warn')
    const openBtn = Array.from(container.querySelectorAll('button')).find((b) =>
      b.textContent?.includes('server_settings.discord_bot_cred_open_panel_btn'),
    )
    expect(openBtn).toBeTruthy()
    act(() => openBtn?.click())
    expect(onOpenPanel).toHaveBeenCalledTimes(1)

    const directTab = Array.from(container.querySelectorAll('[role="tab"]')).find((b) =>
      b.textContent?.includes('server_settings.discord_token_mode_direct'),
    ) as HTMLButtonElement | undefined
    act(() => directTab?.click())
    expect(onChangeMode).toHaveBeenCalledWith('direct')
  })

  it('builds credential/direct payloads and tracks dirty state properly', () => {
    const saved = createInitialServerSettingsForm(SAMPLE_BEDROCK_SERVER)
    expect(saved.discord_bot_token_mode).toBe('credential')
    expect(saved.discord_bot_credential_id).toBe('bot-g-1')

    const missingCred = buildIntegrationsTabPayload(
      { ...saved, discord_bot_credential_id: '' },
      saved,
      'bedrock',
    )
    expect(missingCred.errorKey).toBe('server_settings.discord_bot_cred_required')

    const switchedDirect = {
      ...saved,
      discord_bot_token_mode: 'direct' as const,
      discord_bot_credential_id: '',
      clear_discord_bot_token: true,
    }
    expect(computeDirtyMap(switchedDirect, saved, false).integrations).toBe(true)
    const directPayload = buildIntegrationsTabPayload(switchedDirect, saved, 'bedrock')
    expect(directPayload.payload?.discord_bot_credential_id).toBeNull()
    expect(directPayload.payload?.clear_discord_bot_token).toBe(true)

    const createCredPayload = buildCreateServerPayload(
      {
        name: 'NewSrv',
        server_type: 'paper',
        mc_version: '1.21.4',
        port: '25565',
        discord_bot_token_mode: 'credential',
        discord_bot_credential_id: 'bot-g-1',
        discord_bot_token: 'ignored-token',
      } as never,
      { paper: { selectedBuild: '' } } as never,
    )
    expect(createCredPayload.discord_bot_credential_id).toBe('bot-g-1')
    expect(createCredPayload.discord_bot_token).toBe('')
  })

  it('renders in-use badge on DiscordCredentialsPanel and forwards bedrock_version to previews', async () => {
    await act(async () => {
      root.render(<DiscordCredentialsPanel scope="global" />)
    })
    const botTab = Array.from(container.querySelectorAll('button')).find((b) =>
      b.textContent?.includes('discord_cred.kind_bot'),
    )
    await act(async () => {
      botTab?.click()
    })
    expect(container.textContent).toContain('discord_cred.in_use_badge')

    const customCfg = createDefaultServerDiscordConfig()
    customCfg.events.start = { ...customCfg.events.start, use_custom_template: true }
    act(() => {
      root.render(
        <>
          <ServerDiscordEventNotificationsCard
            server={SAMPLE_BEDROCK_SERVER}
            config={customCfg}
            disabled={false}
            onChange={vi.fn()}
          />
          <ServerDiscordChatRelayCard
            server={SAMPLE_BEDROCK_SERVER}
            config={customCfg}
            disabled={false}
            onChange={vi.fn()}
          />
          <DiscordSendTaskEnhancer
            task={{ id: 't1', task_type: 'discord_send', server_id: 'srv-bds', params: {} } as never}
            servers={[SAMPLE_BEDROCK_SERVER]}
            onReplaceParams={vi.fn()}
          >
            <div />
          </DiscordSendTaskEnhancer>
        </>,
      )
    })

    const versions = Array.from(container.querySelectorAll('[data-testid="preview-mc-version"]')).map(
      (el) => el.textContent,
    )
    expect(versions).toEqual(['1.21.90.3', '1.21.90.3', '1.21.90.3'])
  })
})
