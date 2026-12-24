// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests that cards of the server overview are never lost or repeated, whatever is stored or however they move.
 * JA: サーバーの「概要」のカードが、保存内容や移動のしかたによらず、消えたり重複したりしないことを検証する。
 */
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const update = vi.hoisted(() => vi.fn())
const stored = vi.hoisted(() => ({ layout: null as unknown }))
;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
vi.mock('@/contexts/I18nContext', () => ({
  useI18n: () => ({ t: (key: string, params?: Record<string, unknown>) => (params ? `${key} ${Object.values(params).join(' ')}` : key) }),
}))
vi.mock('@/hooks/useUiPreferences', () => ({ useUiPreferences: () => ({ preferences: { advanced_open: true, overview_layout: stored.layout }, update }) }))
vi.mock('@/components/metrics/ReportButton', () => ({ default: () => <button>report</button> }))
vi.mock('@/components/metrics/MetricChart', () => ({ default: ({ title }: { title: string }) => <i data-chart={title} /> }))

import OverviewCards from '@/components/server/overview/OverviewCards'
import { defaultOverviewLayout, moveOverviewCard, normalizeOverviewLayout } from '@/lib/overviewLayout'

const ALL = Object.values(defaultOverviewLayout()).flat().sort()
const ids = (layout: ReturnType<typeof defaultOverviewLayout>) => [...layout.top, ...layout.details].sort()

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

describe('OverviewCards', () => {
  let host: HTMLDivElement
  let root: Root
  const sample = { epoch: 1, tps: 20, player_count: 2, cpu_percent: 5, memory_mb: 100, jvm_heap_used_mb: 50, gc_time_ms: 1, tile_entity_count: 3, loaded_chunks_count: 4 }
  const cards = { now: <b data-card="now" />, invite: <b data-card="invite" />, care: <b data-card="care" />, backup: <b data-card="backup" />, basics: <b data-card="basics" /> }
  const render = (over: object = {}, withCards: object = cards) =>
    act(async () => root.render(<OverviewCards serverId="s1" detail={{ metrics: [sample], metricsLoading: false, metricsErrorKey: null, metricsCaps: null, timezone: 'UTC', locale: 'ja-JP', ...over } as never} cards={withCards} />))
  const button = (name: string) => Array.from(document.querySelectorAll('button')).find((el) => (el.getAttribute('aria-label') ?? el.textContent ?? '').trim() === name)
  const click = (name: string) => act(async () => button(name)!.click())
  const order = () => Array.from(host.querySelectorAll('[data-card],[data-chart]')).map((el) => el.getAttribute('data-card') ?? el.getAttribute('data-chart'))

  beforeEach(() => {
    stored.layout = null
    update.mockClear()
    host = document.body.appendChild(document.createElement('div'))
    root = createRoot(host)
  })
  afterEach(async () => {
    await act(async () => root.unmount())
    host.remove()
  })

  it('shows all thirteen cards once, in the initial order, without a reset button', async () => {
    await render()
    expect(order()).toEqual([
      'now', 'invite', 'care', 'backup', 'basics',
      'analytics.tps', 'analytics.players', 'analytics.cpu', 'analytics.memory',
      'analytics.jvm_heap_used', 'analytics.jvm_gc_title', 'analytics.tile_entities', 'analytics.loaded_chunks',
    ])
    expect(host.textContent).not.toContain('analytics.section_jvm_world')
    expect(button('overview.reset')).toBeUndefined()
  })

  it('puts a folded card on top without showing it twice, and resets with one press', async () => {
    await render()
    await click('overview.to_top_name overview.card_players')
    const saved = update.mock.calls[0][0].overview_layout
    expect(saved.top[0]).toBe('players')
    stored.layout = saved
    await render()
    expect(order()[0]).toBe('analytics.players')
    expect(order()).toHaveLength(13)
    await click('overview.reset')
    expect(update).toHaveBeenLastCalledWith({ overview_layout: null })
  })

  it('saves the order made in the dialog only when it is confirmed', async () => {
    await render()
    await click('overview.arrange')
    await click('overview.move_down overview.card_now')
    await click('overview.to_details_name overview.card_backup')
    await click('common.cancel')
    expect(update).not.toHaveBeenCalled()
    await click('overview.arrange')
    await click('overview.move_down overview.card_now')
    await click('overview.to_details_name overview.card_backup')
    await click('common.save')
    expect(update.mock.calls[0][0].overview_layout).toMatchObject({ top: ['invite', 'now', 'care'] })
    expect(update.mock.calls[0][0].overview_layout.details[0]).toBe('backup')
  })

  it('leaves out a card the server does not have, but keeps its place in what is saved', async () => {
    await render({}, { ...cards, invite: null })
    expect(order()).not.toContain('invite')
    await click('overview.to_top_name overview.card_cpu')
    expect(ids(update.mock.calls[0][0].overview_layout)).toEqual(ALL)
  })

  it('gives one explanation instead of eight when the records cannot be read', async () => {
    await render({ metrics: [], metricsErrorKey: 'forbidden' })
    expect(host.textContent!.split('server_detail.metrics_forbidden')).toHaveLength(2)
    expect(button('report')).toBeUndefined()
  })
})
