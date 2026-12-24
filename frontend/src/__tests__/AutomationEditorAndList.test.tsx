// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests for choosing a trigger type, notification defaults, list filters, and placeholder availability.
 * JA: 種別の選択、通知表示の初期値、一覧の絞り込み、変数の可否を検証するテスト。
 */

import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const { api, nav } = vi.hoisted(() => ({
  api: {
    list: vi.fn(),
    definitions: vi.fn(),
    preview: vi.fn(),
    listConfirmations: vi.fn(),
  },
  nav: { search: '', replace: vi.fn() },
}))

vi.mock('framer-motion', () => ({
  AnimatePresence: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  motion: new Proxy({}, {
    get: (_target, tag: string) => {
      const Tag = tag as 'div'
      const MotionStub = ({ initial, animate, exit, transition, whileHover, whileTap, ...props }: Record<string, unknown>) => {
        void [initial, animate, exit, transition, whileHover, whileTap]
        return <Tag {...props} />
      }
      return MotionStub
    },
  }),
}))

vi.mock('next/link', () => ({
  default: ({ children, ...props }: React.AnchorHTMLAttributes<HTMLAnchorElement>) => <a {...props}>{children}</a>,
}))

vi.mock('next/navigation', () => ({
  usePathname: () => '/admin/automation',
  useRouter: () => ({ replace: nav.replace }),
  useSearchParams: () => new URLSearchParams(nav.search),
}))

const i18n = { lang: 'en' as const, t: (key: string) => key }
vi.mock('@/contexts/I18nContext', () => ({ useI18n: () => i18n }))
vi.mock('@/contexts/SettingsContext', () => ({ useAppSettings: () => ({ timezone: 'UTC' }) }))
vi.mock('@/lib/api', () => ({
  automationApi: api,
  backupApi: { listProfiles: vi.fn().mockResolvedValue({ data: [] }) },
  serverApi: { list: vi.fn().mockResolvedValue({ data: [{ id: 'srv-1', name: 'Main' }] }) },
  serverTagApi: { listAll: vi.fn().mockResolvedValue({ data: [] }) },
  discordCredentialsApi: { listForTask: vi.fn().mockResolvedValue({ data: [] }) },
  settingsApi: { timezones: vi.fn().mockResolvedValue({ data: { timezones: [] } }) },
  discordTemplatesApi: { listPlaceholders: vi.fn().mockResolvedValue({ data: [] }) },
}))

import AutomationListView from '@/components/automation/AutomationListView'
import AutomationProfileModal from '@/components/automation/AutomationProfileModal'
import DiscordPlaceholderPicker from '@/components/discord/DiscordPlaceholderPicker'
import { PlaceholderAvailabilityProvider } from '@/contexts/PlaceholderAvailabilityContext'
import {
  defaultConditions,
  defaultExecutionControl,
  defaultTrigger,
  type Automation,
  type AutomationDefinitions,
  type TriggerType,
} from '@/lib/automation'
import { FALLBACK_DISCORD_PLACEHOLDERS, findUnfillablePlaceholders } from '@/lib/discordHelpers'

const eventKind = (id: string, extra = {}) => ({
  id,
  category: id.split('.')[0],
  label_key: `automation.event.${id}`,
  description_key: '',
  scope: 'server',
  provides: [],
  filter: null,
  filter_required: false,
  ...extra,
})

const DEFINITIONS = {
  event_categories: [{ id: 'player', label_key: 'cat.player' }],
  events: [eventKind('player.join', { filter: 'player' }), eventKind('player.leave', { filter: 'player' })],
  condition_categories: [{ id: 'player', label_key: 'cat.player' }],
  condition_kinds: [],
  operators: [],
  edges: [],
  cron_presets: [],
  schedule_kinds: [],
  mockable_events: [],
} as unknown as AutomationDefinitions

const automation = (id: string, type: TriggerType): Automation => ({
  trigger: defaultTrigger(type),
  conditions: defaultConditions(),
  execution: defaultExecutionControl(),
  id,
  name: `Automation ${id}`,
  server_id: null,
  tasks: [],
  is_enabled: true,
  notification_center_mode: 'always',
  last_run: null,
  created_at: '2026-12-23T00:00:00Z',
})

describe('Automation editor and list', () => {
  let container: HTMLDivElement
  // EN: Dialogs render into the document body, outside the mounted container. JA: ダイアログは、描画先の外にある document.body に表示される。
  const view = () => document.body
  let root: Root

  const render = async (node: React.ReactNode) => { await act(async () => { root.render(node) }) }
  const button = (text: string) => {
    const found = [...view().querySelectorAll('button')].find((b) => b.textContent?.includes(text))
    if (!found) throw new Error(`Button "${text}" not found`)
    return found
  }
  const click = async (text: string) => { await act(async () => { button(text).click() }) }
  const selectedMode = () => view().querySelector('[role="radio"][aria-checked="true"]')?.textContent

  beforeEach(() => {
    ;(globalThis as unknown as { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true
    container = document.createElement('div')
    document.body.appendChild(container)
    root = createRoot(container)
    nav.search = ''
    nav.replace.mockReset()
    api.list.mockResolvedValue({ data: [automation('s1', 'schedule'), automation('e1', 'event'), automation('e2', 'event')] })
    api.definitions.mockResolvedValue({ data: DEFINITIONS })
    api.preview.mockResolvedValue({ data: { next_runs: [], context: {} } })
    api.listConfirmations.mockResolvedValue({ data: [] })
  })

  afterEach(async () => {
    await act(async () => { root.unmount() })
    container.remove()
  })

  const openEditor = async (type: TriggerType) => {
    await render(
      <AutomationProfileModal profile={null} serverId="srv-1" servers={[]} backupProfiles={[]} onSave={vi.fn()} onClose={vi.fn()} />,
    )
    await click(`automation.type_picker.${type}_title`)
    await click('automation.templates.blank_custom_title')
  }

  it('asks for the trigger type first and shows only the matching templates and settings', async () => {
    await render(
      <AutomationProfileModal profile={null} serverId="srv-1" servers={[]} backupProfiles={[]} onSave={vi.fn()} onClose={vi.fn()} />,
    )
    expect(view().textContent).not.toContain('automation.templates')
    await click('automation.type_picker.event_title')
    expect(view().textContent).toContain('automation.templates.player_join_discord_welcome_title')
    expect(view().textContent).not.toContain('automation.templates.nightly_backup_title')

    await click('automation.templates.blank_custom_title')
    await click('automation.tab_trigger')
    expect(view().textContent).toContain('automation.trigger.add_event')
    expect(view().textContent).not.toContain('automation.schedule_kind')
  })

  it('links the notification default to the trigger type until the user picks one', async () => {
    await openEditor('event')
    expect(selectedMode()).toContain('automation.notify_mode.on_error')
    await click('automation.tab_trigger')
    await click('automation.type.schedule')
    await click('automation.tab_basic')
    expect(selectedMode()).toContain('automation.notify_mode.always')

    await click('automation.notify_mode.none')
    await click('automation.tab_trigger')
    await click('automation.type.event')
    await click('automation.tab_basic')
    expect(selectedMode()).toContain('automation.notify_mode.none')
  })

  it('keeps the entered trigger when switching the type back and forth', async () => {
    await openEditor('event')
    await click('automation.tab_trigger')
    await click('automation.trigger.add_event')
    expect(view().querySelectorAll('form select').length).toBeGreaterThan(1)
    const eventCount = view().querySelectorAll('[aria-label="automation.trigger.remove_event"]').length
    await click('automation.type.schedule')
    await click('automation.type.event')
    expect(view().querySelectorAll('[aria-label="automation.trigger.remove_event"]').length).toBe(eventCount)
  })

  it('explains the trigger, conditions, and actions tabs in plain words', async () => {
    await openEditor('event')
    expect(view().textContent).not.toContain('automation.tab_help.')
    for (const tab of ['trigger', 'conditions', 'tasks']) {
      await click(`automation.tab_${tab}`)
      expect(view().textContent).toContain(`automation.tab_help.${tab}_title`)
      expect(view().textContent).toContain(`automation.tab_help.${tab}_desc`)
    }
  })

  it('gives the actions tab the full width by hiding the summary panel', async () => {
    await openEditor('schedule')
    expect(view().textContent).toContain('automation.next_runs')
    await click('automation.tab_tasks')
    expect(view().textContent).not.toContain('automation.next_runs')
  })

  it('filters the list by type and keeps the choice in the URL', async () => {
    await render(<AutomationListView canWrite canExecute />)
    const tab = (name: string) => [...view().querySelectorAll('[role="tab"]')].find((el) => el.textContent?.includes(name))!
    expect(tab('automation.filter.all').textContent).toContain('3')
    expect(tab('automation.type.event').textContent).toContain('2')
    expect(view().textContent).toContain('Automation s1')

    await act(async () => { (tab('automation.type.event') as HTMLButtonElement).click() })
    expect(nav.replace).toHaveBeenCalledWith('/admin/automation?type=event', { scroll: false })

    nav.search = 'type=event'
    await render(<AutomationListView canWrite canExecute key="reloaded" />)
    expect(view().textContent).not.toContain('Automation s1')
    expect(view().textContent).toContain('Automation e2')
  })

  it('hides editing actions from read-only users', async () => {
    await render(<AutomationListView canWrite={false} canExecute={false} />)
    expect(view().textContent).not.toContain('automation.create_profile')
    expect(view().textContent).not.toContain('automation.card.edit_btn')
    expect(view().textContent).not.toContain('automation.card.run_now_btn')
  })

  it('blocks placeholders the trigger can never fill and marks occasional ones', async () => {
    const onInsert = vi.fn()
    const picker = (context: Record<string, 'always' | 'sometimes' | 'none'>) => (
      <PlaceholderAvailabilityProvider value={context}>
        <DiscordPlaceholderPicker context="automation" placeholders={FALLBACK_DISCORD_PLACEHOLDERS} onInsert={onInsert} />
      </PlaceholderAvailabilityProvider>
    )
    const player = () => [...container.querySelectorAll('button')].find((b) => b.querySelector('code')?.textContent === '{player}')!

    await render(picker({ player: 'none' }))
    expect(player().disabled).toBe(true)
    expect(player().textContent).toContain('discord_ui.ph_blocked_badge')
    await render(picker({ player: 'sometimes' }))
    expect(player().disabled).toBe(false)
    expect(player().textContent).toContain('discord_ui.ph_sometimes_badge')
  })

  it('lists placeholders already used that the trigger cannot fill', () => {
    const tasks = [
      { task_type: 'discord_send', params: { content: '{player} {server_name}', embed_fields: [{ value: '{backup_size}' }] } },
      { task_type: 'command', params: { command: 'say {player_uuid}' } },
    ]
    expect(findUnfillablePlaceholders(tasks, { player: 'none', backup: 'sometimes' })).toEqual(['{player}'])
    expect(findUnfillablePlaceholders(tasks, { player: 'always', backup: 'always' })).toEqual([])
    expect(findUnfillablePlaceholders(tasks, null)).toEqual([])
  })
})
