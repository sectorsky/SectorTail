// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unit tests verifying scheduler Discord task validation, HTTP error formatting, run-now condition bypass modal,
 *     and execution history task failure detail rendering.
 * JA: スケジューラの Discord タスク入力検証、HTTP エラー翻訳整形、今すぐ実行の条件バイパスモーダル、および
 *     実行履歴ドロワーのタスク別失敗詳細表示を検証する単体テスト。
 */

import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const { mockExecutions, mockProfileExecutions } = vi.hoisted(() => ({
  mockExecutions: vi.fn(),
  mockProfileExecutions: vi.fn(),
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
    p: ({ children, ...props }: React.HTMLAttributes<HTMLParagraphElement> & Record<string, unknown>) => {
      const domProps = { ...props }
      delete domProps.initial
      delete domProps.animate
      delete domProps.exit
      delete domProps.transition
      return <p {...domProps}>{children}</p>
    },
  },
}))

const mockTranslateMap: Record<string, string> = {
  'scheduler.task_error.discord_bot_unauthorized': 'Discord authentication failed (invalid Bot token).',
  'scheduler.task_error.discord_bot_missing_permissions': 'Missing Permissions.',
  'scheduler.run_now': 'Run now',
  'scheduler.run_now_confirm': 'Run {name}?',
  'scheduler.run_now_bypass_label': 'Ignore trigger conditions and run immediately',
  'scheduler.run_now_bypass_hint': 'Runs directly without waiting.',
  'scheduler.validation.discord_channel_required': 'Channel required #{index}',
  'scheduler.validation.discord_channel_invalid': 'Invalid Snowflake #{index}',
  'scheduler.validation.discord_payload_empty': 'Payload empty #{index}',
  'scheduler.history.task_results_toggle': 'Task details ({count})',
  'scheduler.history.http_status': 'HTTP {status}',
  'scheduler.history.status_skipped': 'Skipped',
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

const mockI18nValue = { lang: 'en' as const, t: mockTranslate }

vi.mock('@/contexts/I18nContext', () => ({
  useI18n: () => mockI18nValue,
}))

vi.mock('@/contexts/SettingsContext', () => ({
  useAppSettings: () => ({ timezone: 'UTC' }),
}))

vi.mock('@/lib/api', () => ({
  schedulerApi: {
    executions: mockExecutions,
    profileExecutions: mockProfileExecutions,
  },
}))

import SchedulerExecutionHistoryDrawer from '@/components/scheduler/SchedulerExecutionHistoryDrawer'
import SchedulerRunNowModal from '@/components/scheduler/SchedulerRunNowModal'
import {
  formatRunOutcomeError,
  formatSchedulerTaskMessage,
  validateProfileForm,
} from '@/lib/scheduler'
import type { TaskDefinition } from '@/lib/scheduler/taskTypes'

const TEST_TASK_DEFS: TaskDefinition[] = [
  {
    task_type: 'discord_send',
    category: 'notification',
    contexts: ['server', 'global'],
    danger: 'normal',
    handler: 'discord_send',
    implemented: true,
    secret_fields: ['webhook_url'],
    label_key: 'scheduler.task_label.discord_send',
    description_key: 'scheduler.task_desc.discord_send',
    tooltip_key: 'scheduler.task_tip.discord_send',
    schema: [
      {
        name: 'mode',
        value_type: 'enum',
        required: true,
        secret: false,
        choices: ['webhook', 'bot'],
        label_key: 'mode',
        tooltip_key: 'mode_tip',
        placeholder_key: 'mode_ph',
      },
      {
        name: 'bot_credential_id',
        value_type: 'discord_credential',
        required: true,
        secret: false,
        show_when: { mode: 'bot' },
        label_key: 'cred',
        tooltip_key: 'cred_tip',
        placeholder_key: 'cred_ph',
      },
      {
        name: 'channel_id',
        value_type: 'string',
        required: false,
        secret: false,
        show_when: { mode: 'bot' },
        label_key: 'ch',
        tooltip_key: 'ch_tip',
        placeholder_key: 'ch_ph',
      },
      {
        name: 'content',
        value_type: 'textarea',
        required: false,
        secret: false,
        label_key: 'content',
        tooltip_key: 'content_tip',
        placeholder_key: 'content_ph',
      },
    ],
  },
]

describe('Scheduler Discord validation, error formatting, RunNowModal and HistoryDrawer', () => {
  let container: HTMLDivElement
  let root: Root

  beforeEach(() => {
    ;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
    container = document.createElement('div')
    document.body.appendChild(container)
    root = createRoot(container)
    mockExecutions.mockReset()
    mockProfileExecutions.mockReset()
  })

  afterEach(async () => {
    await act(async () => {
      root.unmount()
    })
    container.remove()
  })

  it('validates Snowflake channel IDs, fallback vs override, and empty Discord payloads', () => {
    const baseCfg: any = {
      version: 2,
      schedule: { kind: 'manual', cron: '0 3 * * *' },
      conditions: { id: 'g', type: 'group', op: 'and', children: [] },
      execution: {},
      targets: { mode: 'single', server_ids: ['s1'] },
    }
    const creds: any[] = [
      { id: 'c-no-ch', name: 'NoCh', kind: 'bot', scope: 'global', has_default_channel_id: false },
      { id: 'c-with-ch', name: 'WithCh', kind: 'bot', scope: 'global', has_default_channel_id: true, default_channel_id: '123456789012345678' },
    ]
    const t = (k: string, p?: Record<string, string | number>) => `${k}:${p?.index ?? ''}`

    const makeTask = (params: Record<string, unknown>) => ({
      uid: '1',
      task_type: 'discord_send',
      enabled: true,
      continue_on_failure: false,
      retry_count: 0,
      retry_interval_seconds: 5,
      timeout_seconds: 0,
      label: '',
      params,
    })

    // Bad Snowflake format rejected
    const badSnowflake = validateProfileForm({
      name: 'P',
      config: baseCfg,
      serverId: 's1',
      taskDefs: TEST_TASK_DEFS,
      credentials: creds,
      tasks: [makeTask({ mode: 'bot', bot_credential_id: 'c-with-ch', channel_id: 'not-numeric', content: 'hi' })],
      t,
    })
    expect(badSnowflake.error).toBe('scheduler.validation.discord_channel_invalid:1')

    // Missing channel when credential lacks default_channel_id rejected
    const missingChannel = validateProfileForm({
      name: 'P',
      config: baseCfg,
      serverId: 's1',
      taskDefs: TEST_TASK_DEFS,
      credentials: creds,
      tasks: [makeTask({ mode: 'bot', bot_credential_id: 'c-no-ch', channel_id: '', content: 'hi' })],
      t,
    })
    expect(missingChannel.error).toBe('scheduler.validation.discord_channel_required:1')

    // Empty payload rejected even when channel is inherited
    const emptyPayload = validateProfileForm({
      name: 'P',
      config: baseCfg,
      serverId: 's1',
      taskDefs: TEST_TASK_DEFS,
      credentials: creds,
      tasks: [makeTask({ mode: 'bot', bot_credential_id: 'c-with-ch', channel_id: '', content: '   ' })],
      t,
    })
    expect(emptyPayload.error).toBe('scheduler.validation.discord_payload_empty:1')

    // Valid task-level channel override passes cleanly
    const validOverride = validateProfileForm({
      name: 'P',
      config: baseCfg,
      serverId: 's1',
      taskDefs: TEST_TASK_DEFS,
      credentials: creds,
      tasks: [makeTask({ mode: 'bot', bot_credential_id: 'c-with-ch', channel_id: '987654321098765432', content: 'Hello!' })],
      t,
    })
    expect(validOverride.error).toBeNull()
  })

  it('formats Discord REST API error codes and summary strings locally', () => {
    const t = (k: string) =>
      k === 'scheduler.task_error.discord_bot_unauthorized'
        ? 'Invalid token'
        : k === 'scheduler.task_error.discord_bot_missing_permissions'
          ? 'Missing Permissions'
          : k

    expect(
      formatSchedulerTaskMessage(t, 'discord_bot:discord_bot_unauthorized', { status_code: 401 }),
    ).toBe('Invalid token / HTTP 401')

    expect(formatSchedulerTaskMessage(t, '0/1 (discord_bot:discord_bot_unauthorized)')).toBe(
      '0/1 — Invalid token',
    )

    expect(
      formatRunOutcomeError(t, {
        results: [
          {
            ok: false,
            message: 'discord_bot:discord_bot_missing_permissions',
            detail: { status_code: 403, discord_code: 50013 },
          },
        ],
      }),
    ).toBe('Missing Permissions / HTTP 403 / Discord (50013)')
  })

  it('defaults bypassConditions to true on conditional profiles in SchedulerRunNowModal', async () => {
    const onConfirm = vi.fn()
    const profile = {
      id: 'p1',
      name: 'Join Alert',
      server_id: 's1',
      trigger_type: 'composite',
      trigger_config: JSON.stringify({
        version: 2,
        schedule: { kind: 'manual' },
        conditions: {
          id: 'g',
          type: 'group',
          op: 'and',
          children: [{ id: 'l1', type: 'leaf', category: 'player', kind: 'join', operator: 'occurred' }],
        },
      }),
    }

    await act(async () => {
      root.render(<SchedulerRunNowModal profile={profile} onConfirm={onConfirm} onCancel={vi.fn()} />)
    })

    const checkbox = container.querySelector('input[type="checkbox"]') as HTMLInputElement
    expect(checkbox).toBeTruthy()
    expect(checkbox.checked).toBe(true)

    const buttons = Array.from(container.querySelectorAll('button'))
    const runBtn = buttons.find((b) => b.textContent?.includes('Run now'))
    expect(runBtn).toBeTruthy()

    await act(async () => {
      runBtn!.click()
    })
    expect(onConfirm).toHaveBeenCalledWith({ bypassConditions: true })
  })

  it('renders task failure details and HTTP status inside SchedulerExecutionHistoryDrawer', async () => {
    mockProfileExecutions.mockResolvedValue({
      data: [
        {
          id: 42,
          profile_id: 'p1',
          server_id: 's1',
          profile_name: 'Discord Alert',
          trigger_type: 'composite',
          run_mode: 'manual',
          status: 'failed',
          started_at: '2026-12-18T12:00:00Z',
          duration_ms: 120,
          summary: '0/1 (discord_bot:discord_bot_unauthorized)',
          task_results_json: JSON.stringify([
            {
              task_type: 'discord_send',
              ok: false,
              skipped: false,
              message: 'discord_bot:discord_bot_unauthorized',
              detail: { status_code: 401 },
            },
          ]),
        },
      ],
    })

    await act(async () => {
      root.render(
        <SchedulerExecutionHistoryDrawer
          open
          profileId="p1"
          profileName="Discord Alert"
          onClose={vi.fn()}
        />,
      )
    })

    expect(container.textContent).toContain('0/1 — Discord authentication failed (invalid Bot token).')
    expect(container.textContent).toContain('HTTP 401')
    expect(container.textContent).toContain('discord_send')
  })
})
