// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unit tests verifying collapsible scheduler task lists, expand/collapse all, full-width Tasks tab,
 *     2-column TaskDynamicForm grid, legacy discord_send template hiding, single-border TaskCommonMetaEditor,
 *     and SchedulerProfileCard task pipeline chips.
 * JA: スケジューラタスクの折りたたみ・一括開閉・tasks タブ全幅化・2 カラムグリッド・旧 template 非表示・
 *     TaskCommonMetaEditor 単一枠・一覧カードのタスク要約チップを検証する単体テスト。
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
    span: ({ children, ...props }: React.HTMLAttributes<HTMLSpanElement> & Record<string, unknown>) => {
      const domProps = { ...props }
      delete domProps.animate
      delete domProps.transition
      return <span {...domProps}>{children}</span>
    },
  },
}))

vi.mock('next/link', () => ({
  default: ({ children, href, ...props }: { children: React.ReactNode; href: string }) => (
    <a href={href} {...props}>{children}</a>
  ),
}))

const mockTranslate = (key: string, params?: Record<string, string | number>): string => {
  const dict: Record<string, string> = {
    'scheduler.task_label.command': 'Run Command',
    'scheduler.task_label.wait': 'Wait',
    'scheduler.task_label.server_restart': 'Restart Server',
    'scheduler.task_label.discord_send': 'Send Discord',
    'scheduler.card.more_tasks': '+{count} more',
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

vi.mock('@/contexts/SettingsContext', () => ({
  useAppSettings: () => ({ timezone: 'UTC' }),
}))

const mockAuthValue = {
  user: { id: 'u-1', username: 'admin', role: 'admin' },
  hasPermission: () => true,
  hasServerPermission: () => true,
}

vi.mock('@/contexts/AuthContext', () => ({
  useAuth: () => mockAuthValue,
}))

vi.mock('@/lib/api', () => ({
  discordTemplatesApi: {
    listPlaceholders: vi.fn().mockResolvedValue({ data: [] }),
    listGlobal: vi.fn().mockResolvedValue({ data: [] }),
    listServer: vi.fn().mockResolvedValue({ data: [] }),
  },
  schedulerApi: {
    preview: vi.fn().mockResolvedValue({ data: { next_runs: [] } }),
  },
}))

import SchedulerProfileCard from '@/components/scheduler/SchedulerProfileCard'
import SchedulerProfileFormBody from '@/components/scheduler/SchedulerProfileFormBody'
import SchedulerTaskList from '@/components/scheduler/SchedulerTaskList'
import TaskCommonMetaEditor from '@/components/scheduler/tasks/TaskCommonMetaEditor'
import TaskDynamicForm from '@/components/scheduler/tasks/TaskDynamicForm'
import { defaultProfileConfig, type SchedulerTaskItem, type TaskDefinition } from '@/lib/scheduler'

const TASK_DEFS: TaskDefinition[] = [
  {
    task_type: 'command',
    category: 'server_control',
    contexts: ['server', 'global'],
    danger: 'normal',
    handler: 'command',
    implemented: true,
    secret_fields: [],
    label_key: 'scheduler.task_label.command',
    description_key: 'scheduler.task_desc.command',
    tooltip_key: 'scheduler.task_tip.command',
    schema: [
      { name: 'command', value_type: 'string', required: true, secret: false, label_key: 'cmd', tooltip_key: 'cmd_tip', placeholder_key: 'cmd_ph' },
    ],
  },
  {
    task_type: 'wait',
    category: 'execution_control',
    contexts: ['server', 'global'],
    danger: 'normal',
    handler: 'wait',
    implemented: true,
    secret_fields: [],
    label_key: 'scheduler.task_label.wait',
    description_key: 'scheduler.task_desc.wait',
    tooltip_key: 'scheduler.task_tip.wait',
    schema: [
      { name: 'seconds', value_type: 'int', required: false, secret: false, label_key: 'sec', tooltip_key: 'sec_tip', placeholder_key: 'sec_ph' },
    ],
  },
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
      { name: 'mode', value_type: 'enum', required: true, secret: false, choices: ['webhook', 'bot'], label_key: 'mode', tooltip_key: 'mode_tip', placeholder_key: 'mode_ph' },
      { name: 'template', value_type: 'enum', required: false, secret: false, choices: ['', 'custom'], label_key: 'legacy_template', tooltip_key: 'tpl_tip', placeholder_key: 'tpl_ph' },
      { name: 'content', value_type: 'textarea', required: false, secret: false, label_key: 'discord_content', tooltip_key: 'c_tip', placeholder_key: 'c_ph' },
    ],
  },
]

function makeTask(uid: string, task_type: string, params: Record<string, any> = {}): SchedulerTaskItem {
  return {
    uid,
    task_type,
    enabled: true,
    continue_on_failure: false,
    retry_count: 0,
    retry_interval_seconds: 5,
    timeout_seconds: 0,
    label: '',
    server_id: 'srv-1',
    params,
  }
}

function findButtonByText(root: ParentNode, text: string): HTMLButtonElement {
  const btn = Array.from(root.querySelectorAll('button')).find((b) => b.textContent?.includes(text))
  if (!btn) throw new Error(`Button "${text}" not found`)
  return btn
}

describe('Scheduler task layout overhaul & responsive UX', () => {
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

  it('defaults multi-task list to #1 expanded and #2+ collapsed with summaries and expand/collapse all', async () => {
    let current = [
      makeTask('t1', 'command', { command: 'say 5m' }),
      makeTask('t2', 'wait', { seconds: 240 }),
      makeTask('t3', 'command', { command: 'say 1m' }),
    ]
    const onChange = vi.fn((next) => {
      current = next
    })

    await act(async () => {
      root.render(
        <SchedulerTaskList
          tasks={current}
          servers={[{ id: 'srv-1', name: 'Main' }]}
          backupProfiles={[]}
          serverId="srv-1"
          taskDefs={TASK_DEFS}
          taskCategories={[{ id: 'server_control', label_key: 'cat.server', description_key: '' }, { id: 'execution_control', label_key: 'cat.exec', description_key: '' }]}
          onChange={onChange}
        />,
      )
    })

    const headers = Array.from(container.querySelectorAll('button[aria-expanded]'))
    expect(headers.length).toBe(3)
    expect(headers[0].getAttribute('aria-expanded')).toBe('true')
    expect(headers[1].getAttribute('aria-expanded')).toBe('false')
    expect(headers[2].getAttribute('aria-expanded')).toBe('false')
    expect(container.textContent).toContain('240s')
    expect(container.textContent).toContain('say 1m')

    // EN: Expand all opens every task card.
    // JA: 「すべて展開」で全タスクカードが展開される。
    await act(async () => {
      findButtonByText(container, 'scheduler.tasks_expand_all').click()
    })
    Array.from(container.querySelectorAll('button[aria-expanded]')).forEach((h) => {
      expect(h.getAttribute('aria-expanded')).toBe('true')
    })

    // EN: Collapse all closes every task card.
    // JA: 「すべて折りたたむ」で全タスクカードが折りたたまれる。
    await act(async () => {
      findButtonByText(container, 'scheduler.tasks_collapse_all').click()
    })
    Array.from(container.querySelectorAll('button[aria-expanded]')).forEach((h) => {
      expect(h.getAttribute('aria-expanded')).toBe('false')
    })
  })

  it('hides SchedulerPreviewPanel when tasks tab is active to use full modal width', async () => {
    await act(async () => {
      root.render(
        <SchedulerProfileFormBody
          tab="tasks"
          state={{ name: 'Nightly', is_enabled: true, config: defaultProfileConfig('srv-1'), tasks: [] }}
          definitions={null}
          defsError={null}
          presetOptions={[]}
          taskDefs={TASK_DEFS}
          taskCategories={[]}
          taskMeta={{ enabled: true, continue_on_failure: false, retry_count: 0, retry_interval_seconds: 5, timeout_seconds: 0, label: '' }}
          credentials={[]}
          schedulerProfiles={[]}
          discordTemplates={[]}
          servers={[]}
          backupProfiles={[]}
          serverId="srv-1"
          isAdminMode={false}
          update={vi.fn()}
          updateConfig={vi.fn()}
        />,
      )
    })
    expect(container.textContent).not.toContain('scheduler.preview.schedule')
  })

  it('hides redundant legacy template select on discord_send and applies 2-column grid classes', async () => {
    const task = makeTask('d1', 'discord_send', { mode: 'webhook', content: 'Hi {server_name}' })
    await act(async () => {
      root.render(
        <TaskDynamicForm
          task={task}
          definition={TASK_DEFS[2]}
          servers={[]}
          backupProfiles={[]}
          fields={TASK_DEFS[2].schema}
          credentials={[]}
          schedulerProfiles={[]}
          discordTemplates={[]}
          onParamChange={vi.fn()}
          onServerIdChange={vi.fn()}
        />,
      )
    })

    expect(container.textContent).not.toContain('legacy_template')
    expect(container.textContent).toContain('discord_ui.tpl_bar_label')
    expect(container.innerHTML).toContain('md:grid-cols-2')
    expect(container.innerHTML).toContain('md:col-span-2')
    expect(container.textContent).toContain('discord_ui.insert_var_btn')
  })

  it('renders single-border TaskCommonMetaEditor without duplicate section heading', async () => {
    await act(async () => {
      root.render(<TaskCommonMetaEditor task={makeTask('t1', 'command')} onChange={vi.fn()} />)
    })
    expect(container.textContent).not.toContain('scheduler.task_common_meta')
    expect(container.innerHTML).toContain('lg:grid-cols-4')
  })

  it('renders up to 3 task pipeline chips and "+N more" on SchedulerProfileCard', async () => {
    const profile = {
      id: 'p-1',
      name: 'Countdown Restart',
      server_id: 'srv-1',
      is_enabled: true,
      trigger_type: 'composite',
      trigger_config: JSON.stringify(defaultProfileConfig('srv-1')),
      tasks: JSON.stringify([
        { task_type: 'command', params: { command: 'say 5m' } },
        { task_type: 'wait', params: { seconds: 240 } },
        { task_type: 'command', params: { command: 'say 1m' } },
        { task_type: 'wait', params: { seconds: 60 } },
        { task_type: 'server_restart', params: {} },
      ]),
    }

    await act(async () => {
      root.render(
        <SchedulerProfileCard
          profile={profile}
          testHref="/admin/scheduler/test"
          isRunning={false}
          canExecute={true}
          canWrite={true}
          onRunNow={vi.fn()}
          onHistory={vi.fn()}
          onDuplicate={vi.fn()}
          onExport={vi.fn()}
          onToggle={vi.fn()}
          onEdit={vi.fn()}
          onDelete={vi.fn()}
        />,
      )
    })

    expect(container.textContent).toContain('1. Run Command')
    expect(container.textContent).toContain('2. Wait')
    expect(container.textContent).toContain('3. Run Command')
    expect(container.textContent).toContain('+2 more')
  })
})
