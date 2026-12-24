// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests for the world reset action form, its warnings and templates, and the reservation section.
 * JA: ワールドリセットのアクション入力欄・注意書き・テンプレートと、予約表示セクションのテスト。
 */

import { act, useEffect, useState } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const { api, toast } = vi.hoisted(() => ({
  api: { listWorldResetTargets: vi.fn(), getWorldResetOverview: vi.fn(), cancelWorldResetReservation: vi.fn() },
  toast: { success: vi.fn(), error: vi.fn() },
}))
const i18n = { t: (key: string, params?: Record<string, unknown>) => (params ? `${key}:${Object.values(params).join(',')}` : key), lang: 'en_US' }

vi.mock('react-hot-toast', () => ({ default: toast }))
vi.mock('@/contexts/I18nContext', () => ({ useI18n: () => i18n }))
vi.mock('@/contexts/SettingsContext', () => ({ useAppSettings: () => ({ timezone: 'UTC' }) }))
vi.mock('@/lib/api', () => ({ serverApi: api, discordTemplatesApi: {} }))
vi.mock('next/link', () => ({ default: ({ href, children, ...rest }: any) => <a href={href} {...rest}>{children}</a> }))

import { buildFormStateFromTemplate } from '@/components/automation/automationTemplates'
import { resolveNotificationText } from '@/components/notifications/notificationHelpers'
import TaskCommonMetaEditor from '@/components/automation/tasks/TaskCommonMetaEditor'
import TaskDynamicForm from '@/components/automation/tasks/TaskDynamicForm'
import WorldResetScheduleSection from '@/components/server/WorldResetScheduleSection'
import {
  buildCronFromFields,
  formatAutomationTaskMessage,
  validateProfileForm,
  type AutomationTaskItem,
  type TaskDefinition,
  type TaskFieldDef,
} from '@/lib/automation'
import { resolveLaunchMessage } from '@/lib/utils'

const field = (name: string, value_type: TaskFieldDef['value_type'], extra: Partial<TaskFieldDef> = {}): TaskFieldDef => ({
  name, value_type, required: false, secret: false, label_key: `label.${name}`, tooltip_key: `tip.${name}`, placeholder_key: `ph.${name}`, ...extra,
})

const DEFINITION: TaskDefinition = {
  task_type: 'world_reset', category: 'server_control', contexts: ['server', 'global'], danger: 'danger', handler: 'world_reset',
  implemented: true, secret_fields: [], label_key: 'l', description_key: 'd', tooltip_key: 't',
  schema: [
    field('targets', 'world_targets', { required: true, show_when: { mode: 'terrain' } }),
    field('keep_player_data', 'bool', { show_when: { mode: 'recreate' } }),
    field('on_start_failure', 'enum', { choices: ['block', 'start'], advanced: true }),
  ],
}

const makeTask = (params: Record<string, unknown> = {}): AutomationTaskItem => ({
  uid: 'w', task_type: 'world_reset', enabled: true, continue_on_failure: false, retry_count: 0, retry_interval_seconds: 5,
  timeout_seconds: 0, label: '', server_id: 'srv', params: { mode: 'terrain', targets: ['overworld'], backup_enabled: true, ...params },
})

let container: HTMLDivElement
let root: Root
const observed: { task?: AutomationTaskItem } = {}

function Harness({ initial }: { initial: AutomationTaskItem }) {
  const [task, setTask] = useState(initial)
  useEffect(() => { observed.task = task }, [task])
  return (
    <TaskDynamicForm
      task={task} definition={DEFINITION} servers={[]} backupProfiles={[]} fields={DEFINITION.schema} credentials={[]}
      automationProfiles={[]} discordTemplates={[]} onServerIdChange={vi.fn()}
      onParamChange={(key, value) => setTask((cur) => ({ ...cur, params: { ...cur.params, [key]: value } }))}
      onParamsReplace={(params) => setTask((cur) => ({ ...cur, params }))}
    />
  )
}

const render = (node: React.ReactNode) => act(async () => { root.render(node) })
const targets = (is_bedrock: boolean, items: unknown[] = []) => ({ data: { supported: true, is_bedrock, level_name: 'world', targets: items, error: '' } })

beforeEach(() => {
  ;(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true
  container = document.body.appendChild(document.createElement('div'))
  root = createRoot(container)
  vi.clearAllMocks()
})

afterEach(async () => {
  await act(async () => root.unmount())
  container.remove()
})

describe('world reset action form', () => {
  it('offers detected worlds and keeps a vanished one visible until it is unchecked', async () => {
    api.listWorldResetTargets.mockResolvedValue(targets(false, [{ id: 'dim:mv:resource', label: 'mv:resource', kind: 'dimension', ambiguous: false }]))
    await render(<Harness initial={makeTask({ targets: ['overworld', 'world:old'] })} />)
    expect(container.textContent).toContain('mv:resource')
    const missing = [...container.querySelectorAll('label')].find((el) => el.textContent?.includes('missing_target:old'))
    await act(async () => missing?.querySelector('input')?.click())
    expect(observed.task?.params.targets).toEqual(['overworld'])
  })

  it('removes choices Bedrock cannot honor and warns about player data', async () => {
    api.listWorldResetTargets.mockResolvedValue(targets(true))
    await render(<Harness initial={makeTask({ mode: 'recreate', targets: ['nether'], keep_player_data: true })} />)
    expect(observed.task?.params).toMatchObject({ targets: ['overworld'], keep_player_data: false })
    expect(container.textContent).not.toContain('label.keep_player_data')
    expect(container.textContent).toContain('automation.world_reset.bedrock_note')
  })

  it('shows the start risk only after that option is chosen', async () => {
    api.listWorldResetTargets.mockResolvedValue(targets(false))
    await render(<Harness initial={makeTask({ timing: 'next_start', on_start_failure: 'block' })} />)
    expect(container.querySelector('[role="note"]')).toBeNull()
    expect(container.textContent).not.toContain('label.on_start_failure')
    await act(async () => container.querySelector<HTMLButtonElement>('button[aria-expanded]')?.click())
    const select = container.querySelector('select') as HTMLSelectElement
    await act(async () => {
      select.value = 'start'
      select.dispatchEvent(new Event('change', { bubbles: true }))
    })
    expect(container.querySelector('[role="note"]')?.textContent).toContain('start_anyway_warning')
  })

  it('hides retry and timeout, which the server ignores for resets', async () => {
    await render(<TaskCommonMetaEditor task={makeTask()} onChange={vi.fn()} />)
    expect(container.textContent).not.toContain('automation.task_retry_count')
    expect(container.textContent).not.toContain('automation.task_timeout_seconds')
  })
})

describe('world reset helpers', () => {
  const validate = (params: Record<string, unknown>) => {
    const base = buildFormStateFromTemplate('monthly_world_reset', { t: i18n.t, type: 'schedule', serverId: 'srv', servers: [], backupProfiles: [] })
    return validateProfileForm({ name: 'n', definition: base.definition, tasks: [makeTask(params)], serverId: 'srv', taskDefs: [DEFINITION], t: i18n.t }).error
  }

  it('requires a target and an explicit acknowledgement for skipping the backup', () => {
    expect(validate({})).toBeNull()
    expect(validate({ targets: [] })).toContain('task_param_required')
    expect(validate({ backup_enabled: false })).toContain('ack_required')
    expect(validate({ backup_enabled: false, backup_disabled_ack: true })).toBeNull()
  })

  it.each([['monthly_world_reset', '0 4 1 * *', 'next_start'], ['weekly_world_reset', '0 4 * * 1', 'scheduled']] as const)(
    'builds a safe %s template whose schedule matches its editor fields',
    (id, cron, timing) => {
      const state = buildFormStateFromTemplate(id, { t: i18n.t, type: 'schedule', serverId: 'srv', servers: [], backupProfiles: [] })
      const trigger = state.definition.trigger as any
      expect(trigger.cron).toBe(cron)
      expect(buildCronFromFields(trigger.builder_state.fields).cron).toBe(cron)
      expect(state.tasks[0].params).toMatchObject({ mode: 'terrain', backup_enabled: true, on_start_failure: 'block', timing })
    },
  )

  it('translates reset results, nested reasons, and deferred launches', () => {
    const dictionary: Record<string, string> = { 'api.world_reset.target_missing': 'Missing', 'api.world_reset.start.world_busy': 'Busy' }
    const t = (key: string, params?: any) => dictionary[key] ?? (params?.reason ? `${key}|${params.reason}` : key)
    expect(formatAutomationTaskMessage(t, 'world_reset_target_missing')).toBe('Missing')
    expect(formatAutomationTaskMessage(t, 'world_reset_start_world_busy')).toBe('Busy')
    const raw = `i18n:notifications.world_reset_failed?reason=${encodeURIComponent('i18n:api.world_reset.target_missing')}`
    expect(resolveNotificationText(raw, t)).toBe('notifications.world_reset_failed|Missing')
    expect(resolveLaunchMessage({ data: { message: 'i18n:api.world_reset.target_missing', background: true } }, 'Started', t)).toBe('Missing')
    expect(resolveLaunchMessage({ data: { message: 'x' } }, 'Started', t)).toBe('Started')
  })
})

describe('WorldResetScheduleSection', () => {
  const job = { id: 'j', timing: 'next_start', mode: 'terrain', automation_id: 'a', automation_name: 'Monthly', backup_filename: '', created_at: '2026-12-01T00:00:00Z', started_at: null, finished_at: null }
  const overview = { data: { active: { ...job, status: 'pending', error: 'i18n:api.world_reset.insufficient_space' }, planned: [], history: [{ ...job, id: 'h', status: 'succeeded', error: '' }] } }
  const cancelButton = () => [...container.querySelectorAll('button')].find((b) => b.textContent?.includes('auto_reset_cancel'))

  it('shows the reservation with its last failure and cancels it after confirmation', async () => {
    api.getWorldResetOverview.mockResolvedValue(overview)
    api.cancelWorldResetReservation.mockResolvedValue({})
    await render(<WorldResetScheduleSection serverId="srv" canWrite />)
    expect(container.textContent).toContain('auto_reset_last_error')
    expect(container.querySelector('a[href="/servers/srv/automation?create=world_reset"]')).not.toBeNull()
    await act(async () => cancelButton()?.click())
    expect(api.cancelWorldResetReservation).not.toHaveBeenCalled()
    const confirm = [...document.querySelectorAll('[role="dialog"] button')].pop() as HTMLButtonElement
    await act(async () => confirm.click())
    expect(api.cancelWorldResetReservation).toHaveBeenCalledWith('srv')
  })

  it('offers no changes to viewers', async () => {
    api.getWorldResetOverview.mockResolvedValue(overview)
    await render(<WorldResetScheduleSection serverId="srv" canWrite={false} />)
    expect(cancelButton()).toBeUndefined()
    expect(container.querySelector('a[href*="create="]')).toBeNull()
  })
})
