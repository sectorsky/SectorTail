// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests that automations of a server group use only its members, and that removing the group names what goes too.
 * JA: サーバーグループのオートメーションがメンバーだけを使うことと、グループの解除で一緒に消えるものを示すことを検証する。
 */
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const api = vi.hoisted(() => ({ list: vi.fn(), exportJson: vi.fn(), remove: vi.fn() }))
const toast = vi.hoisted(() => ({ success: vi.fn(), error: vi.fn() }))
;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
vi.mock('react-hot-toast', () => ({ default: toast }))
vi.mock('@/contexts/I18nContext', () => ({
  useI18n: () => ({ t: (key: string, params?: Record<string, unknown>) => (params ? `${key} ${Object.values(params).join(' ')}` : key) }),
}))
vi.mock('@/lib/api', () => ({ default: {}, automationApi: api, discordCredentialsApi: {} }))
vi.mock('@/lib/api/serverGroups', () => ({ serverGroupApi: api }))

import AutomationTemplateGallery from '@/components/automation/AutomationTemplateGallery'
import { buildFormStateFromTemplate, type AutomationTemplateId } from '@/components/automation/automationTemplates'
import UngroupDialog from '@/components/server/groups/UngroupDialog'
import type { ServerGroup } from '@/lib/api/serverGroups'
import { collectConditionLeaves, validateProfileForm, type TaskDefinition } from '@/lib/automation'

const MEMBERS = [{ id: 'game', server_type: 'paper' }, { id: 'proxy', server_type: 'velocity' }, { id: 'bedrock', server_type: 'bedrock' }]
const build = (id: AutomationTemplateId, type: 'schedule' | 'event' = 'schedule') =>
  buildFormStateFromTemplate(id, { t: (key) => key, type, servers: MEMBERS, backupProfiles: [] })

describe('templates for a group', () => {
  it('announces the restart on game servers only, waits, and restarts the group once', () => {
    const { tasks } = build('group_daily_restart')
    expect(tasks.map((task) => [task.task_type, task.server_id ?? null])).toEqual([
      ['command', 'game'], ['command', 'bedrock'], ['wait', null], ['group_restart', null],
    ])
    expect(tasks[0].continue_on_failure).toBe(true)
  })
  it('stops an idle group only after it has been running and empty for the same length of time', () => {
    const { definition } = build('group_idle_stop', 'event')
    const leaves = definition.trigger.type === 'event' ? collectConditionLeaves(definition.trigger.events[0].condition) : []
    expect(leaves.map((leaf) => [leaf.category, leaf.kind, leaf.operator, leaf.value, leaf.duration_seconds])).toEqual([
      ['server_group', 'running_count', 'ge', 1, 1800], ['server_group', 'player_count', 'eq', 0, 1800],
    ])
  })
  it('passes the check before saving', () => {
    const taskDefs = ['command', 'wait', 'group_restart'].map((task_type) => ({ task_type, schema: [], contexts: ['group'] })) as unknown as TaskDefinition[]
    const { name, definition, tasks } = build('group_daily_restart')
    const check = { name, definition, tasks, taskDefs, t: (key: string) => key }
    expect(validateProfileForm({ ...check, groupId: 'g' }).error).toBeNull()
    expect(validateProfileForm({ ...check, groupId: 'g', tasks: [{ ...tasks[0], server_id: null, params: {} }] }).error).toContain('task_server_required')
  })
})

let host: HTMLDivElement
let root: Root
beforeEach(() => {
  vi.clearAllMocks()
  host = document.body.appendChild(document.createElement('div'))
  root = createRoot(host)
})
afterEach(async () => {
  await act(async () => root.unmount())
  host.remove()
})
const button = (name: string) => Array.from(document.querySelectorAll('button')).find((el) => (el.getAttribute('aria-label') ?? el.textContent ?? '').trim() === name)

describe('AutomationTemplateGallery', () => {
  it.each([[true, ['group_daily_restart', 'group_daily_start', 'blank_custom']], [false, ['nightly_backup']]])('keeps group templates apart (group: %s)', async (forGroup, expected) => {
    await act(async () => root.render(<AutomationTemplateGallery type="schedule" forGroup={forGroup} onSelect={() => {}} />))
    const text = host.textContent ?? ''
    for (const id of expected) expect(text).toContain(`automation.templates.${id}_title`)
    expect(text.includes('group_daily_restart')).toBe(forGroup)
    expect(text.includes('nightly_backup')).toBe(!forGroup)
  })
})

describe('UngroupDialog', () => {
  const GROUP = { id: 'g', name: 'Net', automations: { total: 1, enabled: 1, can_edit: true } } as ServerGroup
  const open = (group: ServerGroup) => act(async () => root.render(<UngroupDialog group={group} onClose={vi.fn()} onDone={vi.fn()} />))

  it('names the automations that go with the group and deletes exactly those', async () => {
    api.list.mockResolvedValue({ data: [{ id: 'r1', name: 'Morning restart' }, { id: 'r2', name: 'Idle stop' }] })
    api.remove.mockResolvedValue({})
    await open(GROUP)
    expect(api.list).toHaveBeenCalledWith({ groupId: 'g' })
    expect(document.body.textContent).toContain('Morning restart')
    expect(button('server_groups.save_automation Idle stop')).toBeDefined()
    await act(async () => button('server_groups.ungroup_with_automations')!.click())
    expect(api.remove).toHaveBeenCalledWith('g', 2)
  })
  it('cannot be confirmed before the names have been shown', async () => {
    api.list.mockReturnValue(new Promise(() => {}))
    await open(GROUP)
    expect(button('server_groups.ungroup')!.disabled).toBe(true)
  })
  it('asks nothing more when there are no automations', async () => {
    await open({ ...GROUP, automations: { total: 0, enabled: 0, can_edit: true } })
    expect(api.list).not.toHaveBeenCalled()
    expect(button('server_groups.ungroup')!.disabled).toBe(false)
  })
})
