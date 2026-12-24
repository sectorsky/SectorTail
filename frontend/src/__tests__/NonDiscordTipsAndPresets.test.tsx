// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unit tests verifying automation template alias hygiene, alert presets, non-Discord task/condition presets,
 *     MOTD starter overwrite confirmation, runtime presets, and Java LTS quick-reference controls.
 * JA: オートメーションテンプレートの旧エイリアス排除、アラートプリセット、非 Discord タスク／条件プリセット、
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

import JavaInstallCard from '@/components/admin/JavaInstallCard'
import { ALERT_RULE_PRESETS } from '@/components/alerts/alertRulePresets'
import ConditionGroupEditor from '@/components/automation/conditions/ConditionGroupEditor'
import {
  buildFormStateFromTemplate,
  AUTOMATION_TEMPLATES,
} from '@/components/automation/automationTemplates'
import NonDiscordTaskPresetsBar from '@/components/automation/tasks/NonDiscordTaskPresetsBar'
import MotdStarterTemplatesBar from '@/components/server/MotdStarterTemplatesBar'
import { JVM_GC_PRESETS } from '@/components/server/runtimePresets'
import { defaultConditions, type AutomationDefinitions, type AutomationTaskItem } from '@/lib/automation'

function findButtonByText(root: ParentNode, text: string): HTMLButtonElement {
  const btn = Array.from(root.querySelectorAll('button')).find((b) =>
    b.textContent?.includes(text),
  )
  if (!btn) {
    throw new Error(`Button containing "${text}" not found`)
  }
  return btn
}

const MINIMAL_DEFS: AutomationDefinitions = {
  condition_categories: [],
  condition_kinds: [],
  events: [],
  operators: [],
} as unknown as AutomationDefinitions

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

  it('keeps automation templates free of send_command and configures Discord/cron templates accurately', () => {
    for (const meta of AUTOMATION_TEMPLATES) {
      for (const type of meta.types) {
        const form = buildFormStateFromTemplate(meta.id, {
          t: mockTranslate,
          type,
          serverId: 'srv-1',
          servers: [{ id: 'srv-1' }],
          backupProfiles: [{ id: 'bp-1', server_id: 'srv-1' }],
        })
        expect(form.definition.trigger.type).toBe(type)
        expect(form.notification_center_mode).toBe(type === 'event' ? 'on_error' : 'always')
        for (const task of form.tasks) {
          expect(task.task_type).not.toBe('send_command')
        }
      }
    }

    const countdown = buildFormStateFromTemplate('countdown_restart', {
      t: mockTranslate,
      type: 'schedule',
      serverId: 'srv-1',
      servers: [{ id: 'srv-1' }],
      backupProfiles: [],
    })
    expect(countdown.definition.trigger).toMatchObject({ kind: 'cron', cron: '0 5 * * *' })
    expect(countdown.tasks.filter((t) => t.task_type === 'command')).toHaveLength(2)

    const periodicSave = buildFormStateFromTemplate('periodic_save', {
      t: mockTranslate,
      type: 'schedule',
      serverId: 'srv-1',
      servers: [{ id: 'srv-1' }],
      backupProfiles: [],
    })
    expect(periodicSave.tasks[0].task_type).toBe('command')

    const dailyReport = buildFormStateFromTemplate('discord_daily_report', {
      t: mockTranslate,
      type: 'schedule',
      serverId: 'srv-1',
      servers: [{ id: 'srv-1' }],
      backupProfiles: [],
    })
    expect(dailyReport.definition.trigger).toMatchObject({ kind: 'cron' })
    expect(dailyReport.tasks[0].task_type).toBe('discord_send')
    expect(dailyReport.tasks[0].params.embed_description).toContain('{online_players}')

    const welcome = buildFormStateFromTemplate('player_join_discord_welcome', {
      t: mockTranslate,
      type: 'event',
      serverId: 'srv-1',
      servers: [{ id: 'srv-1' }],
      backupProfiles: [],
    })
    // EN: The join announcement must be event-driven; polling on an interval sent duplicates.
    // JA: 参加通知はイベント駆動であること。間隔実行による監視では重複送信が発生する。
    expect(welcome.definition.trigger).toMatchObject({ type: 'event', events: [{ kind: 'player.join' }] })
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
    const cmdTask: AutomationTaskItem = {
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
      findButtonByText(container, 'automation.non_discord_presets.cmd_save_flush').click()
    })
    expect(onParamChange).toHaveBeenCalledWith('command', 'save-all flush')

    const notifyTask: AutomationTaskItem = { ...cmdTask, task_type: 'notify', params: { server_id: 'srv-1' } }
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
      findButtonByText(container, 'automation.non_discord_presets.notify_maint_btn').click()
    })
    expect(onParamsReplace).toHaveBeenCalledWith({
      server_id: 'srv-1',
      title: 'automation.non_discord_presets.notify_maint_title',
      body: 'automation.non_discord_presets.notify_maint_body',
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
      findButtonByText(container, 'automation.condition_presets.server_empty').click()
    })
    expect(onChange.mock.calls[0][0].children[0]).toMatchObject({
      category: 'player',
      kind: 'count',
      operator: 'eq',
      value: 0,
    })

    await act(async () => {
      findButtonByText(container, 'automation.condition_presets.memory_high').click()
    })
    expect(onChange.mock.calls[1][0].children[0]).toMatchObject({
      category: 'host',
      kind: 'ram_percent',
      operator: 'ge',
      value: 85,
    })

    await act(async () => {
      findButtonByText(container, 'automation.condition_presets.tps_low').click()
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

  it('offers each Java with the Minecraft versions it runs, and marks the ones already there', async () => {
    const setDownloadVersion = vi.fn()
    const java = {
      javas: [{ version: 'jdk-21', major: 21, installed: true }], downloadVersion: '25', setDownloadVersion,
      isCustomDownloadVersion: false, setIsCustomDownloadVersion: vi.fn(), activeTask: null, downloading: false, isTermux: false, download: vi.fn(),
    }
    await act(async () => {
      root.render(<JavaInstallCard java={java as never} />)
    })
    const choices = Array.from(container.querySelectorAll<HTMLButtonElement>('[role="radio"]'))
    for (const major of [25, 21, 17, 8]) {
      expect(choices.some((el) => el.textContent?.includes(`Java ${major}`) && el.textContent.includes(`java.quick_ref.row_${major}`))).toBe(true)
    }
    const java21 = choices.find((el) => el.textContent?.includes('Java 21'))!
    expect(java21.textContent).toContain('java.download.installed')
    await act(async () => { java21.click() })
    expect(setDownloadVersion).toHaveBeenCalledWith('21')
  })
})
