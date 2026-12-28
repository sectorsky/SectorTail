// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unit tests verifying Bedrock upgrade isolation from Java versions, Preview/Manual URL handling,
 *     preview-error button blocking, 4-segment version comparison, and admin monitoring settings UI.
 * JA: Bedrock アップグレード時の Java バージョン混入防止、プレビュー版切替・手動 URL 送信、
 *     プレビュー未解決時ボタン抑止、4 セグメント版比較、および管理者監視設定 UI を検証する単体テスト。
 */

import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const {
  mockGetMcVersions,
  mockGetBedrockVersion,
  mockGetDownloadPreview,
  mockUpgradeVersion,
  mockToastSuccess,
  mockToastError,
} = vi.hoisted(() => ({
  mockGetMcVersions: vi.fn(),
  mockGetBedrockVersion: vi.fn(),
  mockGetDownloadPreview: vi.fn(),
  mockUpgradeVersion: vi.fn(),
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

const mockTranslateMap: Record<string, string> = {
  'servers.bedrock_channel_stable': 'Stable',
  'servers.bedrock_channel_preview': 'Preview',
  'servers.bedrock_resolved_version': 'Latest release auto-selected: {version}',
  'servers.bedrock_auto_download': 'Auto-download latest',
  'servers.bedrock_use_manual': 'Manual URL',
  'servers.bedrock_hide_manual': 'Hide manual',
  'servers.download_preview_label': 'Download URL Preview',
  'servers.download_preview_loading': 'Resolving...',
  'servers.download_preview_error': 'Failed to resolve URL',
  'servers.download_preview_filename': 'File: {filename}',
  'server_upgrade.btn': 'Run Upgrade',
  'server_upgrade.executing': 'Upgrading...',
  'server_upgrade.reinstall_btn': 'Reinstall (Repair)',
  'server_upgrade.reinstalling': 'Reinstalling...',
  'server_upgrade.already_latest_notice': 'Already running version {version}. Running this action will reinstall and repair the server binary.',
  'server_upgrade.preview_not_ready': 'Waiting for a valid download URL preview before upgrading.',
  'server_upgrade.success': 'Upgraded ({backup})',
  'server.category.official': 'Official',
  'server.type.bedrock': 'Bedrock',
  'server.description.bedrock': 'Official Bedrock Dedicated Server',
  'server_settings.basic_title': 'Basic Settings',
  'server_settings.application_manage_in_maintenance_btn': 'Manage in Maintenance',
  'server_settings.display_name': 'Display Name',
  'server_settings.port_ipv4': 'Port (IPv4)',
  'server_settings.port': 'Port',
  'settings.metrics_player_probe_mode': 'Player monitoring mode',
  'settings.metrics_player_probe_mode_auto': 'Auto',
  'settings.metrics_player_probe_mode_log_only': 'Log only',
  'settings.metrics_player_probe_mode_console_list': 'Console list',
  'settings.metrics_console_probe_interval': 'Console probe interval (seconds)',
}

function mockTranslate(k: string, params?: Record<string, string | number>): string {
  let out = mockTranslateMap[k] ?? k
  if (params) {
    for (const [pk, pv] of Object.entries(params)) {
      out = out.replace(`{${pk}}`, String(pv))
    }
  }
  return out
}

const mockI18nValue = { lang: 'en' as const, t: mockTranslate, availableLanguages: [{ code: 'en_US', label: 'English' }] }

vi.mock('@/contexts/I18nContext', () => ({
  useI18n: () => mockI18nValue,
}))

vi.mock('@/contexts/SettingsContext', () => ({
  useAppSettings: () => ({ timezone: 'UTC', language: 'en_US' }),
}))

vi.mock('@/hooks/useRuntimeSettings', () => ({
  useRuntimeSettings: () => ({ find: () => undefined, draftOf: () => undefined }),
}))

vi.mock('@/components/LanguageSelector', () => ({
  default: () => <div data-testid="language-selector" />,
}))

vi.mock('@/components/TimezonePicker', () => ({
  default: () => <div data-testid="timezone-picker" />,
}))

vi.mock('next/link', () => ({
  default: ({ children, href }: { children: React.ReactNode; href: string }) => <a href={href}>{children}</a>,
}))

vi.mock('@/components/server/MotdField', () => ({
  default: () => <div data-testid="motd-field" />,
}))

vi.mock('@/components/server/ServerIconUploaderCard', () => ({
  default: () => <div data-testid="icon-uploader" />,
}))

vi.mock('@/components/server/ServerTagManager', () => ({
  default: () => <div data-testid="tag-manager" />,
}))

vi.mock('@/components/server/settings/ServerSettingsTabFooter', () => ({
  default: () => <div data-testid="settings-footer" />,
}))

vi.mock('@/lib/api', () => ({
  serverApi: {
    getMcVersions: mockGetMcVersions,
    getBedrockVersion: mockGetBedrockVersion,
    getDownloadPreview: mockGetDownloadPreview,
    upgradeVersion: mockUpgradeVersion,
  },
}))

import AdminGeneralSettingsTab from '@/components/admin/settings/AdminGeneralSettingsTab'
import ServerGeneralSettingsTab from '@/components/server/settings/ServerGeneralSettingsTab'
import ServerVersionUpgradeModal from '@/components/server/ServerVersionUpgradeModal'
import { compareMcVersions } from '@/components/server/createServerPresets'
import { DEFAULT_ADMIN_SETTINGS } from '@/hooks/adminSettingsUtils'
import { createInitialServerSettingsForm } from '@/lib/serverSettings'
import type { MinecraftServer } from '@/types'

describe('Bedrock upgrade isolation, preview gate, and monitoring settings UI', () => {
  let container: HTMLDivElement
  let root: Root

  beforeEach(() => {
    vi.useFakeTimers()
    ;(globalThis as unknown as { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true
    container = document.createElement('div')
    document.body.appendChild(container)
    root = createRoot(container)
    mockGetMcVersions.mockReset()
    mockGetBedrockVersion.mockReset()
    mockGetDownloadPreview.mockReset()
    mockUpgradeVersion.mockReset()
    mockToastSuccess.mockReset()
    mockToastError.mockReset()
  })

  afterEach(() => {
    act(() => {
      root.unmount()
    })
    container.remove()
    vi.useRealTimers()
  })

  it('compares 4-segment Bedrock versions accurately', () => {
    expect(compareMcVersions('1.26.71.2', '1.26.71.1')).toBeGreaterThan(0)
    expect(compareMcVersions('1.26.71.1', '1.26.71.1')).toBe(0)
    expect(compareMcVersions('1.26.70.3', '1.26.71.1')).toBeLessThan(0)
  })

  it('never injects Java 26.4.1 into Bedrock upgrade, supports Preview channel, and blocks failed preview', async () => {
    mockGetMcVersions.mockResolvedValue({
      data: { latest_release: '26.4.1', versions: [{ id: '26.4.1', type: 'release' }] },
    })
    mockGetBedrockVersion.mockImplementation(async (ch: string) => ({
      data: {
        version: ch === 'preview' ? '1.27.0.22' : '1.26.71.1',
        download_url:
          ch === 'preview'
            ? 'https://www.minecraft.net/bedrockdedicatedserver/bin-linux-preview/bedrock-server-1.27.0.22.zip'
            : 'https://www.minecraft.net/bedrockdedicatedserver/bin-linux/bedrock-server-1.26.71.1.zip',
        channel: ch,
        source: 'mojang',
      },
    }))
    mockGetDownloadPreview.mockImplementation(async (params: Record<string, string>) => {
      expect(params.version).toBeUndefined()
      expect(params.mc_version).toBeUndefined()
      return {
        data: {
          server_type: 'bedrock',
          category: 'official',
          version: params.bedrock_channel === 'preview' ? '1.27.0.22' : '1.26.71.1',
          download_url:
            params.bedrock_channel === 'preview'
              ? 'https://www.minecraft.net/bedrockdedicatedserver/bin-linux-preview/bedrock-server-1.27.0.22.zip'
              : 'https://www.minecraft.net/bedrockdedicatedserver/bin-linux/bedrock-server-1.26.71.1.zip',
          filename:
            params.bedrock_channel === 'preview'
              ? 'bedrock-server-1.27.0.22.zip'
              : 'bedrock-server-1.26.71.1.zip',
        },
      }
    })
    mockUpgradeVersion.mockResolvedValue({ data: { backup_file: 'bedrock_server.bak' } })

    await act(async () => {
      root.render(
        <ServerVersionUpgradeModal
          onClose={vi.fn()}
          serverId="bds-1"
          currentVersion="1.26.70.1"
          currentServerType="bedrock"
          serverStatus="stopped"
        />,
      )
      await Promise.resolve()
    })

    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })

    expect(document.body.textContent).toContain('1.26.71.1')
    expect(document.body.textContent).not.toContain('26.4.1')

    const previewBtn = Array.from(document.body.querySelectorAll('button')).find((b) => b.textContent?.trim() === 'Preview')
    expect(previewBtn).toBeTruthy()
    await act(async () => {
      previewBtn!.click()
      await vi.advanceTimersByTimeAsync(300)
    })

    expect(document.body.textContent).toContain('1.27.0.22')
    const submitBtn = document.body.querySelector('button[type="submit"]') as HTMLButtonElement
    expect(submitBtn.disabled).toBe(false)

    await act(async () => {
      submitBtn.click()
      await Promise.resolve()
    })
    expect(mockUpgradeVersion).toHaveBeenCalledWith('bds-1', {
      target_version: '',
      bedrock_channel: 'preview',
    })

    // Preview error disables submit button cleanly.
    mockGetDownloadPreview.mockRejectedValueOnce(new Error('Upstream error'))
    const stableBtn = Array.from(document.body.querySelectorAll('button')).find((b) => b.textContent?.trim() === 'Stable')
    await act(async () => {
      stableBtn!.click()
      await vi.advanceTimersByTimeAsync(300)
    })
    expect(submitBtn.disabled).toBe(true)
  })

  it('renders player monitoring mode and console probe interval in AdminGeneralSettingsTab', async () => {
    const onChangeField = vi.fn()
    await act(async () => {
      root.render(
        <AdminGeneralSettingsTab
          settings={DEFAULT_ADMIN_SETTINGS}
          canWriteSettings
          pendingLang={null}
          appliedLang="en_US"
          langApplying={false}
          languageFiles={[]}
          languageBusy={false}
          onChangeField={onChangeField}
          onSelectLang={vi.fn()}
          onApplyLang={vi.fn()}
          onUploadLanguage={vi.fn()}
          onDownloadLanguage={vi.fn()}
          onRequestDeleteLanguage={vi.fn()}
        />,
      )
    })

    // EN: The monitoring method is folded away among the advanced settings. JA: 監視の方法は「くわしい設定」に入っている。
    const section = Array.from(container.querySelectorAll('section')).find((el) => el.querySelector('button')?.textContent?.includes('Console probe interval'))
    await act(async () => { section!.querySelector<HTMLButtonElement>('button[aria-expanded="false"]')!.click() })
    const modeSelect = Array.from(container.querySelectorAll('select')).find((s) => s.value === 'auto')!
    expect(modeSelect).toBeTruthy()
    await act(async () => {
      const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value')!.set!
      setter.call(modeSelect, 'log_only')
      modeSelect.dispatchEvent(new Event('change', { bubbles: true }))
    })
    expect(onChangeField).toHaveBeenCalledWith('metrics_player_probe_mode', 'log_only')
    expect(container.textContent).toContain('Console probe interval (seconds)')
  })

  it('shows already-latest notice with Reinstall (Repair) action and starts from the type of the server', async () => {
    mockGetMcVersions.mockResolvedValue({
      data: { latest_release: '26.4.1', versions: [{ id: '26.4.1', type: 'release' }] },
    })
    mockGetBedrockVersion.mockResolvedValue({
      data: {
        version: '1.26.71.1',
        download_url: 'https://www.minecraft.net/bedrockdedicatedserver/bin-linux/bedrock-server-1.26.71.1.zip',
        channel: 'stable',
        source: 'mojang',
      },
    })
    mockGetDownloadPreview.mockResolvedValue({
      data: {
        server_type: 'bedrock',
        category: 'official',
        version: '1.26.71.1',
        download_url: 'https://www.minecraft.net/bedrockdedicatedserver/bin-linux/bedrock-server-1.26.71.1.zip',
        filename: 'bedrock-server-1.26.71.1.zip',
      },
    })
    mockUpgradeVersion.mockResolvedValue({ data: { backup_file: 'bedrock_server.bak' } })

    await act(async () => {
      root.render(
        <ServerVersionUpgradeModal
          onClose={vi.fn()}
          serverId="bds-latest"
          currentVersion="1.26.71.1"
          currentServerType="bedrock"
          serverStatus="stopped"
        />,
      )
      await Promise.resolve()
    })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })

    expect(document.body.textContent).toContain('Already running version 1.26.71.1.')
    const submitBtn = document.body.querySelector('button[type="submit"]') as HTMLButtonElement
    expect(submitBtn.textContent).toContain('Reinstall (Repair)')
    expect(submitBtn.disabled).toBe(false)

    await act(async () => {
      submitBtn.click()
      await Promise.resolve()
    })
    expect(mockUpgradeVersion).toHaveBeenCalledWith('bds-latest', {
      target_version: '',
      bedrock_channel: 'stable',
    })

    // EN: The page mounts the dialog each time it opens, so another server starts from its own type.
    // JA: 画面は開くたびにダイアログを新しく作るため、別のサーバーでは、そのサーバーの種類から始まる。
    await act(async () => {
      root.render(
        <ServerVersionUpgradeModal
          key="van-1"
          onClose={vi.fn()}
          serverId="van-1"
          currentVersion="1.21.4"
          currentServerType="vanilla"
          serverStatus="stopped"
        />,
      )
      await Promise.resolve()
    })
    expect(document.body.textContent).toContain('server.type.vanilla')
  })

  it('displays Bedrock version fallback and server.description.bedrock in ServerGeneralSettingsTab', async () => {
    const server = {
      id: 'bds-gen-1',
      name: 'bed-main',
      display_name: 'Bedrock Main',
      server_type: 'bedrock',
      mc_version: '',
      bedrock_version: '1.26.71.1',
      port: 19132,
      port_secondary: 19133,
      max_memory: '',
      min_memory: '',
      jvm_args: '',
      jar_file: '',
      status: 'stopped',
      auto_restart: false,
      eula_accepted: true,
      jar_ready: true,
      motd: 'Welcome',
      discord_channel_id: '',
      dynmap_url: '',
      created_at: '2026-12-20T00:00:00Z',
    } as MinecraftServer

    await act(async () => {
      root.render(
        <ServerGeneralSettingsTab
          server={server}
          form={createInitialServerSettingsForm(server)}
          savedServerType="bedrock"
          conflictingPortServerNames={[]}
          hasCustomIcon={false}
          canUpdateServer
          canWriteSettings
          isDirty={false}
          saving={false}
          onChangeForm={vi.fn()}
          onSave={vi.fn()}
          onDiscard={vi.fn()}
          onNavigateToMaintenance={vi.fn()}
          onIconChanged={vi.fn()}
        />,
      )
    })

    expect(container.textContent).toContain('Bedrock 1.26.71.1')
    expect(container.textContent).toContain('Official Bedrock Dedicated Server')
    expect(container.textContent).not.toContain('server.type_desc.bedrock')
  })
})
