// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unit tests verifying scheduler template alias hygiene, alert presets, non-Discord task/condition presets,
 *     MOTD starter overwrite confirmation, runtime presets, and Java LTS quick-reference controls.
 * JA: スケジューラテンプレートの旧エイリアス排除、アラートプリセット、非 Discord タスク／条件プリセット、
 *     MOTD スターター上書き確認、ランタイムプリセット、および Java LTS 早見表の単体テスト。
 */

import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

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

const mockTranslate = (key: string, params?: Record<string, string | number>): string => {
  let out = key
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

import JavaVersionQuickRefCard from '@/components/admin/JavaVersionQuickRefCard'
import { ALERT_RULE_PRESETS } from '@/components/alerts/alertRulePresets'
import ConditionGroupEditor from '@/components/scheduler/conditions/ConditionGroupEditor'
import {
  buildFormStateFromTemplate,
  SCHEDULER_TEMPLATES,
} from '@/components/scheduler/schedulerTemplates'
import NonDiscordTaskPresetsBar from '@/components/scheduler/tasks/NonDiscordTaskPresetsBar'
import MotdStarterTemplatesBar from '@/components/server/MotdStarterTemplatesBar'
import { JVM_GC_PRESETS } from '@/components/server/runtimePresets'
import { defaultConditions, type SchedulerDefinitions, type SchedulerTaskItem } from '@/lib/scheduler'

function findButtonByText(root: ParentNode, text: string): HTMLButtonElement {
  const btn = Array.from(root.querySelectorAll('button')).find((b) =>
    b.textContent?.includes(text),
  )
  if (!btn) {
    throw new Error(`Button containing "${text}" not found`)
  }
  return btn
}

const MINIMAL_DEFS: SchedulerDefinitions = {
  conditions: [],
  tasks: [],
  categories: [],
} as unknown as SchedulerDefinitions

describe('Non-Discord tips, presets, and starter templates', () => {
  let container: HTMLDivElement
  let root: Root

  beforeEach(() => {
    ;(globalThis as unknown as { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true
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

  it('keeps scheduler templates free of send_command and configures Discord/cron templates accurately', () => {
    for (const meta of SCHEDULER_TEMPLATES) {
      const form = buildFormStateFromTemplate(meta.id, {
        t: mockTranslate,
        serverId: 'srv-1',
        servers: [{ id: 'srv-1' }],
        backupProfiles: [{ id: 'bp-1', server_id: 'srv-1' }],
      })
      for (const task of form.tasks) {
        expect(task.task_type).not.toBe('send_command')
      }
      expect(['cron', 'interval', 'once', 'manual']).toContain(form.config.schedule.kind)
    }

    const countdown = buildFormStateFromTemplate('countdown_restart', {
      t: mockTranslate,
      serverId: 'srv-1',
      servers: [{ id: 'srv-1' }],
      backupProfiles: [],
    })
    expect(countdown.config.schedule.cron).toBe('0 5 * * *')
    expect(countdown.tasks.filter((t) => t.task_type === 'command')).toHaveLength(2)

    const periodicSave = buildFormStateFromTemplate('periodic_save', {
      t: mockTranslate,
      serverId: 'srv-1',
      servers: [{ id: 'srv-1' }],
      backupProfiles: [],
    })
    expect(periodicSave.tasks[0].task_type).toBe('command')

    const dailyReport = buildFormStateFromTemplate('discord_daily_report', {
      t: mockTranslate,
      serverId: 'srv-1',
      servers: [{ id: 'srv-1' }],
      backupProfiles: [],
    })
    expect(dailyReport.config.schedule.kind).toBe('cron')
    expect(dailyReport.tasks[0].task_type).toBe('discord_send')
    expect(dailyReport.tasks[0].params.embed_description).toContain('{online_players}')

    const welcome = buildFormStateFromTemplate('player_join_discord_welcome', {
      t: mockTranslate,
      serverId: 'srv-1',
      servers: [{ id: 'srv-1' }],
      backupProfiles: [],
    })
    expect(welcome.config.schedule.kind).toBe('interval')
    expect(welcome.tasks[0].task_type).toBe('discord_send')
    expect(welcome.tasks[0].params.embed_thumbnail_url).toBe('{player_avatar_3d_url}')
  })

  it('exposes all 7 alert rule presets and all runtime presets with notes', () => {
    expect(ALERT_RULE_PRESETS.map((p) => p.id)).toEqual([
      'high_cpu',
      'high_memory',
      'low_tps',
      'low_disk',
      'high_mspt',
      'low_uptime',
      'player_spike',
    ])

    const proxyPreset = JVM_GC_PRESETS.find((p) => p.id === 'proxy_lightweight')
    expect(proxyPreset).toBeDefined()
    expect(proxyPreset?.noteKey).toBeTruthy()
    for (const preset of JVM_GC_PRESETS) {
      expect(preset.labelKey).toBeTruthy()
      expect(preset.descKey).toBeTruthy()
      if (preset.id !== 'standard') {
        expect(preset.noteKey).toBeTruthy()
      }
    }
  })

  it('applies command and notify quick-fill presets in NonDiscordTaskPresetsBar', async () => {
    const onParamChange = vi.fn()
    const onParamsReplace = vi.fn()
    const cmdTask: SchedulerTaskItem = {
      task_type: 'command',
      enabled: true,
      continue_on_failure: false,
      retry_count: 0,
      retry_interval_seconds: 5,
      timeout_seconds: 0,
      label: '',
      server_id: 'srv-1',
      params: {},
    }

    await act(async () => {
      root.render(
        <NonDiscordTaskPresetsBar
          task={cmdTask}
          onParamChange={onParamChange}
          onParamsReplace={onParamsReplace}
        />,
      )
    })
    await act(async () => {
      findButtonByText(container, 'scheduler.non_discord_presets.cmd_save_flush').click()
    })
    expect(onParamChange).toHaveBeenCalledWith('command', 'save-all flush')

    const notifyTask: SchedulerTaskItem = { ...cmdTask, task_type: 'notify', params: { server_id: 'srv-1' } }
    await act(async () => {
      root.render(
        <NonDiscordTaskPresetsBar
          task={notifyTask}
          onParamChange={onParamChange}
          onParamsReplace={onParamsReplace}
        />,
      )
    })
    await act(async () => {
      findButtonByText(container, 'scheduler.non_discord_presets.notify_maint_btn').click()
    })
    expect(onParamsReplace).toHaveBeenCalledWith({
      server_id: 'srv-1',
      title: 'scheduler.non_discord_presets.notify_maint_title',
      body: 'scheduler.non_discord_presets.notify_maint_body',
      category: 'warning',
    })
  })

  it('appends expected ConditionLeaf entries when quick condition presets are clicked', async () => {
    const onChange = vi.fn()
    await act(async () => {
      root.render(
        <ConditionGroupEditor
          group={defaultConditions()}
          defs={MINIMAL_DEFS}
          serverId="srv-1"
          onChange={onChange}
        />,
      )
    })

    await act(async () => {
      findButtonByText(container, 'scheduler.condition_presets.server_empty').click()
    })
    expect(onChange.mock.calls[0][0].children[0]).toMatchObject({
      category: 'player',
      kind: 'count',
      operator: 'eq',
      value: 0,
    })

    await act(async () => {
      findButtonByText(container, 'scheduler.condition_presets.memory_high').click()
    })
    expect(onChange.mock.calls[1][0].children[0]).toMatchObject({
      category: 'host',
      kind: 'ram_percent',
      operator: 'ge',
      value: 85,
    })

    await act(async () => {
      findButtonByText(container, 'scheduler.condition_presets.tps_low').click()
    })
    expect(onChange.mock.calls[2][0].children[0]).toMatchObject({
      category: 'mc_perf',
      kind: 'tps',
      operator: 'lt',
      value: 15,
    })
  })

  it('applies MOTD starters immediately when empty and requires confirmation when non-empty', async () => {
    const onApply = vi.fn()
    await act(async () => {
      root.render(<MotdStarterTemplatesBar currentText="" onApply={onApply} />)
    })
    await act(async () => {
      findButtonByText(container, 'motd_editor.starter_survival').click()
    })
    expect(onApply).toHaveBeenCalledTimes(1)
    expect(container.textContent).not.toContain('motd_editor.starter_overwrite_title')

    onApply.mockClear()
    await act(async () => {
      root.render(<MotdStarterTemplatesBar currentText="Existing MOTD" onApply={onApply} />)
    })
    await act(async () => {
      findButtonByText(container, 'motd_editor.starter_maintenance').click()
    })
    expect(onApply).not.toHaveBeenCalled()
    expect(container.textContent).toContain('motd_editor.starter_overwrite_title')
    await act(async () => {
      findButtonByText(container, 'motd_editor.starter_overwrite_confirm').click()
    })
    expect(onApply).toHaveBeenCalledTimes(1)
  })

  it('renders Java 25/21/17/8 quick-reference rows and emits selected major version', async () => {
    const onSelectMajor = vi.fn()
    await act(async () => {
      root.render(<JavaVersionQuickRefCard onSelectMajor={onSelectMajor} />)
    })
    for (const major of [25, 21, 17, 8]) {
      expect(container.textContent).toContain(`Java ${major}`)
    }
    const buttons = Array.from(container.querySelectorAll('button'))
    await act(async () => {
      buttons[1].click()
    })
    expect(onSelectMajor).toHaveBeenCalledWith(21)
  })
})
