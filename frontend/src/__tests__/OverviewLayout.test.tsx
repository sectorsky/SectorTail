// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests that cards of the server overview are never lost or repeated, whatever is stored or however they move.
 * JA: サーバーの「概要」のカードが、保存内容や移動のしかたによらず、消えたり重複したりしないことを検証する。
 */
import { act, type ReactNode } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const update = vi.hoisted(() => vi.fn())
const stored = vi.hoisted(() => ({ layout: null as unknown, presets: [] as unknown }))
const toast = vi.hoisted(() => ({ success: vi.fn(), error: vi.fn() }))
;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
vi.mock('react-hot-toast', () => ({ default: toast }))
vi.mock('@/contexts/I18nContext', () => {
  const t = (key: string, params?: Record<string, unknown>) => (params ? `${key} ${Object.values(params).join(' ')}` : key)
  return { useI18n: () => ({ t }) }
})
vi.mock('@/hooks/useUiPreferences', () => ({ useUiPreferences: () => ({ preferences: { advanced_open: true, overview_layout: stored.layout, overview_presets: stored.presets }, update }) }))
vi.mock('@/components/metrics/ReportDialog', () => ({ default: ({ onClose }: { onClose: () => void }) => <button onClick={onClose}>report dialog</button> }))
vi.mock('@/components/metrics/MetricChart', () => ({ default: ({ title }: { title: string }) => <i data-chart={title} /> }))

import OverviewCards from '@/components/server/overview/OverviewCards'
import { ServerPageActionsProvider } from '@/components/server/workspace/ServerPageActions'
import {
  defaultOverviewLayout, MAX_OWN_PRESETS, moveOverviewCard, normalizeOverviewLayout, normalizeOwnPresets, OVERVIEW_PRESETS, presetOverviewLayout, toggleOverviewWidth,
} from '@/lib/overviewLayout'

const ids = (layout: ReturnType<typeof defaultOverviewLayout>) => [...layout.top, ...layout.details].sort()
const ALL = ids(defaultOverviewLayout())

describe('stored layouts', () => {
  it.each([null, undefined, 'x', 3, [], {}, { top: 'now' }, { top: [1, null, 'gone'], details: {} }])('falls back to the initial layout for %j', (value) => {
    expect(normalizeOverviewLayout(value)).toEqual(defaultOverviewLayout())
  })
  it('drops repeated and unknown cards, and returns missing ones to their initial place', () => {
    const layout = normalizeOverviewLayout({ top: ['players', 'players', 'later', 'now'], details: ['now', 'care'] })
    expect(layout.top).toEqual(['players', 'now', 'invite', 'backup'])
    expect(layout.details.slice(0, 2)).toEqual(['care', 'basics'])
    expect(ids(layout)).toEqual(ALL)
  })
  it('keeps every card exactly once after any sequence of moves', () => {
    let layout = defaultOverviewLayout()
    for (const [step, id] of [...ALL, ...ALL].entries()) layout = moveOverviewCard(layout, id, step % 3 ? 'top' : 'details', (step * 7) % 15)
    expect(ids(layout)).toEqual(ALL)
  })
})

describe('ready-made and named layouts', () => {
  it.each(OVERVIEW_PRESETS)('keeps every card exactly once in "%s"', (id) => {
    const layout = presetOverviewLayout(id)
    expect(ids(layout)).toEqual(ALL)
    expect(layout.top.length).toBeGreaterThan(0)
    expect(normalizeOverviewLayout(layout)).toEqual(layout)
  })
  it('uses the initial widths for a layout saved without them, and keeps the chosen ones otherwise', () => {
    expect(normalizeOverviewLayout({ top: ['now'], details: [] }).wide).toEqual(['basics'])
    expect(normalizeOverviewLayout({ top: ['now'], details: [], wide: null }).wide).toEqual(['basics'])
    expect(normalizeOverviewLayout({ top: ['now'], details: [], wide: ['gone', 'cpu', 'now'] }).wide).toEqual(['now', 'cpu'])
    const layout = defaultOverviewLayout()
    expect(toggleOverviewWidth(toggleOverviewWidth(layout, 'now'), 'now')).toEqual(layout)
  })
  it.each([null, 'x', {}, [null, 1, {}, { name: '' }]])('ignores damaged named layouts: %j', (value) => expect(normalizeOwnPresets(value)).toEqual([]))
})

describe('OverviewCards', () => {
  let host: HTMLDivElement
  let root: Root
  const sample = { epoch: 1, tps: 20, player_count: 2, cpu_percent: 5, memory_mb: 100, jvm_heap_used_mb: 50, gc_time_ms: 1, tile_entity_count: 3, loaded_chunks_count: 4 }
  const cards = { now: <b data-card="now" />, invite: <b data-card="invite" />, care: <b data-card="care" />, backup: <b data-card="backup" />, basics: <b data-card="basics" /> }
  // EN: Stands in for the frame around the page, whose menu gets the entries. JA: メニューに項目を受け取る、画面の外側の枠の代わり。
  const show = (page: ReactNode) => act(async () => root.render(
    <ServerPageActionsProvider>
      {(items) => (
        <>
          <div role="menu">{items.filter((item) => !item.hidden).map((item) => <button key={item.key} onClick={item.onSelect}>{item.label}</button>)}</div>
          <main>{page}</main>
        </>
      )}
    </ServerPageActionsProvider>,
  ))
  const menu = () => Array.from(host.querySelectorAll('[role=menu] button')).map((el) => el.textContent)
  const render = (over: object = {}, withCards: object = cards) =>
    show(<OverviewCards serverId="s1" detail={{ metrics: [sample], metricsLoading: false, metricsErrorKey: null, metricsCaps: null, timezone: 'UTC', locale: 'ja-JP', ...over } as never} cards={withCards} />)
  const button = (name: string) => Array.from(document.querySelectorAll('button')).find((el) => (el.getAttribute('aria-label') ?? el.textContent ?? '').trim() === name)
  const click = (name: string) => act(async () => button(name)!.click())
  const order = () => Array.from(host.querySelectorAll('[data-card],[data-chart]')).map((el) => el.getAttribute('data-card') ?? el.getAttribute('data-chart'))

  beforeEach(() => {
    stored.layout = null
    stored.presets = []
    vi.clearAllMocks()
    update.mockResolvedValue(true)
    host = document.body.appendChild(document.createElement('div'))
    root = createRoot(host)
  })
  afterEach(async () => {
    await act(async () => root.unmount())
    host.remove()
  })

  const frames = (place: string) => Array.from(host.querySelector(`section[aria-label="overview.place_${place}"]`)!.querySelectorAll('[role=group]')).map((el) => el.getAttribute('aria-label')!.replace('overview.card_', ''))
  const saved = () => update.mock.calls.at(-1)![0]
  const typeName = (value: string) => act(async () => {
    const input = document.querySelector<HTMLInputElement>('#overview-preset-form input')!
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!.call(input, value)
    input.dispatchEvent(new Event('input', { bubbles: true }))
  })

  it('shows all thirteen cards once, in the initial order, with the other actions in the menu above', async () => {
    await render()
    expect(order()).toEqual([
      'now', 'invite', 'care', 'backup', 'basics',
      'analytics.tps', 'analytics.players', 'analytics.cpu', 'analytics.memory',
      'analytics.jvm_heap_used', 'analytics.jvm_gc_title', 'analytics.tile_entities', 'analytics.loaded_chunks',
    ])
    expect(Array.from(host.querySelectorAll('main button')).map((el) => el.textContent)).toEqual([expect.stringMatching(/^overview\.details/)])
    expect(menu()).toEqual(['analytics.report_title', 'overview.arrange'])
  })

  it('takes its entries out of the menu while arranging and when another page opens', async () => {
    await render()
    await click('overview.arrange')
    expect(menu()).toEqual([])
    await click('common.cancel')
    expect(menu()).toHaveLength(2)
    await show(<p>console</p>)
    expect(menu()).toEqual([])
  })

  it('opens the reports from the menu', async () => {
    await render()
    await click('analytics.report_title')
    await click('report dialog')
    expect(button('report dialog')).toBeUndefined()
  })

  it('arranges cards on the page and keeps nothing until it is saved', async () => {
    await render()
    await click('overview.arrange')
    expect([frames('top'), frames('details')[0]]).toEqual([['now', 'invite', 'care', 'backup'], 'basics'])
    await click('arrange.move_next overview.card_now')
    await click('overview.to_details: overview.card_backup')
    await click('common.cancel')
    expect(update).not.toHaveBeenCalled()
    expect(order()[0]).toBe('now')

    await click('overview.arrange')
    await click('arrange.move_next overview.card_now')
    await click('overview.to_details: overview.card_backup')
    await click('overview.to_top: overview.card_cpu')
    await click('arrange.wide_name overview.card_cpu')
    expect([frames('top'), frames('details')[0]]).toEqual([['invite', 'now', 'care', 'cpu'], 'backup'])
    await click('common.save')
    expect(saved().overview_layout).toMatchObject({ top: ['invite', 'now', 'care', 'cpu'], wide: ['basics', 'cpu'] })
    expect(ids(saved().overview_layout)).toEqual(ALL)
  })

  it('cannot use a card while arranging, not even with the keyboard', async () => {
    await render()
    await click('overview.arrange')
    const contents = Array.from(host.querySelectorAll('[role=group] [data-card], [role=group] [data-chart]'))
    expect(contents).toHaveLength(13)
    expect(contents.every((el) => el.closest('[inert]'))).toBe(true)
  })

  it('starts from a ready-made layout, and saving "basic" goes back to the initial one', async () => {
    stored.layout = presetOverviewLayout('minimal')
    await render()
    expect(order()[0]).toBe('now')
    await click('overview.arrange')
    await click('overview.preset_monitoring')
    expect(frames('top')).toEqual(presetOverviewLayout('monitoring').top)
    await click('overview.preset_basic')
    await click('common.save')
    expect(saved()).toEqual({ overview_layout: null })
  })

  it('says when saving failed', async () => {
    update.mockResolvedValue(false)
    await render()
    await click('overview.arrange')
    await click('common.save')
    expect(toast.error).toHaveBeenCalled()
    expect(toast.success).not.toHaveBeenCalled()
  })

  it('names the current arrangement, replaces one of the same name, and applies and deletes it', async () => {
    await render()
    await click('overview.arrange')
    await click('overview.preset_minimal')
    await click('overview.own_add')
    await typeName(' Night ')
    await act(async () => document.querySelector<HTMLButtonElement>('button[form="overview-preset-form"]')!.click())
    expect(update).toHaveBeenCalledTimes(1)
    expect(saved()).toEqual({ overview_presets: [{ name: 'Night', layout: presetOverviewLayout('minimal') }] })

    stored.presets = saved().overview_presets
    await render()
    await click('overview.preset_friends')
    await click('overview.own_add')
    await typeName('Night')
    await click('overview.own_replace')
    expect(saved().overview_presets).toEqual([{ name: 'Night', layout: presetOverviewLayout('friends') }])
    await click('Night')
    expect(frames('top')).toEqual(['now'])
    await click('overview.own_delete_name Night')
    await click('common.delete')
    expect(saved()).toEqual({ overview_presets: [] })
  })

  it('keeps no more than the allowed number of named layouts', async () => {
    stored.presets = Array.from({ length: MAX_OWN_PRESETS }, (_, index) => ({ name: `p${index}`, layout: defaultOverviewLayout() }))
    await render()
    await click('overview.arrange')
    await click('overview.own_add')
    await typeName('one more')
    expect(document.querySelector<HTMLButtonElement>('button[form="overview-preset-form"]')!.disabled).toBe(true)
    await typeName('p1')
    expect(document.querySelector<HTMLButtonElement>('button[form="overview-preset-form"]')!.disabled).toBe(false)
  })

  it('leaves out a card the server does not have, but lets the reader place it', async () => {
    await render({}, { ...cards, invite: null })
    expect(order()).not.toContain('invite')
    await click('overview.arrange')
    expect(host.textContent).toContain('overview.card_unavailable')
    await click('overview.to_details: overview.card_invite')
    await click('common.save')
    expect(saved().overview_layout.details[0]).toBe('invite')
    expect(ids(saved().overview_layout)).toEqual(ALL)
  })

  it('gives one explanation instead of eight when the records cannot be read', async () => {
    await render({ metrics: [], metricsErrorKey: 'forbidden' })
    expect(host.textContent!.split('server_detail.metrics_forbidden')).toHaveLength(2)
    expect(menu()).toEqual(['overview.arrange'])
  })
})
