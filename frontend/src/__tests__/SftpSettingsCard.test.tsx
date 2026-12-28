// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Component unit tests verifying Embedded SFTP disabled-state UI and translated error rendering.
 * JA: 内蔵 SFTP 無効状態 UI および `i18n:` エラーキーの翻訳描画を検証する単体テスト。
 */

import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { BUILTIN_FALLBACK_EN } from '@/contexts/i18nFallbacks'

function lookupEn(key: string): string {
  const parts = key.split('.')
  let cur: unknown = BUILTIN_FALLBACK_EN
  for (const part of parts) {
    if (!cur || typeof cur !== 'object' || !(part in (cur as Record<string, unknown>))) {
      return key
    }
    cur = (cur as Record<string, unknown>)[part]
  }
  return typeof cur === 'string' ? cur : key
}

vi.mock('@/contexts/I18nContext', () => ({
  useI18n: () => ({ t: (k: string) => lookupEn(k) }),
}))

vi.mock('@/components/discord/DiscordCredentialsPanel', () => ({
  default: () => null,
}))

vi.mock('@/hooks/useRuntimeSettings', () => ({
  useRuntimeSettings: () => ({ find: () => undefined, draftOf: () => undefined }),
}))

import AdminIntegrationsSettingsTab from '@/components/admin/settings/AdminIntegrationsSettingsTab'

describe('AdminIntegrationsSettingsTab Embedded SFTP card', () => {
  let container: HTMLDivElement
  let root: Root

  beforeEach(() => {
    ;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
    container = document.createElement('div')
    document.body.appendChild(container)
    root = createRoot(container)
  })

  afterEach(async () => {
    await act(async () => {
      root.unmount()
    })
    container.remove()
  })

  it('disables restart button and translates SFTP disabled error without exposing raw i18n keys', async () => {
    await act(async () => {
      root.render(
        <AdminIntegrationsSettingsTab
          canWriteSettings
          oauthClients={[]}
          oauthDrafts={{}}
          setOauthDrafts={vi.fn()}
          oauthBusy=""
          onSaveOauthClient={vi.fn().mockResolvedValue(undefined)}
          onRequestDeleteOauthClient={vi.fn()}
          sftpStatus={{
            enabled: false,
            running: false,
            host: '0.0.0.0',
            port: 2022,
            host_keys_loaded: false,
            started_at: null,
            last_error: 'i18n:sftp.disabled',
          }}
          sftpRestarting={false}
          onRefreshSftpStatus={vi.fn().mockResolvedValue(undefined)}
          onRequestRestartSftp={vi.fn()}
        />,
      )
    })

    const text = container.textContent ?? ''
    expect(text).not.toContain('i18n:')
    expect(text).toContain(lookupEn('settings.sftp_disabled_badge'))

    const restartBtn = Array.from(container.querySelectorAll('button')).find((b) =>
      b.textContent?.includes(lookupEn('settings.sftp_restart')),
    )
    expect(restartBtn).toBeTruthy()
    expect(restartBtn?.disabled).toBe(true)
    expect(restartBtn?.title).toBe(lookupEn('sftp.disabled'))
  })

  it('translates other SFTP last_error keys while keeping restart button interactive when enabled', async () => {
    await act(async () => {
      root.render(
        <AdminIntegrationsSettingsTab
          canWriteSettings
          oauthClients={[]}
          oauthDrafts={{}}
          setOauthDrafts={vi.fn()}
          oauthBusy=""
          onSaveOauthClient={vi.fn().mockResolvedValue(undefined)}
          onRequestDeleteOauthClient={vi.fn()}
          sftpStatus={{
            enabled: true,
            running: false,
            host: '0.0.0.0',
            port: 2022,
            host_keys_loaded: true,
            started_at: null,
            last_error: 'i18n:sftp.auth_callback_not_configured',
          }}
          sftpRestarting={false}
          onRefreshSftpStatus={vi.fn().mockResolvedValue(undefined)}
          onRequestRestartSftp={vi.fn()}
        />,
      )
    })

    const text = container.textContent ?? ''
    expect(text).not.toContain('i18n:')
    expect(text).toContain(lookupEn('sftp.auth_callback_not_configured'))

    const restartBtn = Array.from(container.querySelectorAll('button')).find((b) =>
      b.textContent?.includes(lookupEn('settings.sftp_restart')),
    )
    expect(restartBtn).toBeTruthy()
    expect(restartBtn?.disabled).toBe(false)
  })
})
