// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests that each choice makes the right report, and that the dialog closes only once there is a result.
 * JA: それぞれの選択肢が正しいレポートを作ることと、結果が得られたときだけダイアログが閉じることを検証する。
 */
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

const api = vi.hoisted(() => ({ report: vi.fn(), reportPdf: vi.fn() }))
const toast = vi.hoisted(() => ({ success: vi.fn(), error: vi.fn() }))
;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
vi.mock('react-hot-toast', () => ({ default: toast }))
vi.mock('@/contexts/I18nContext', () => ({ useI18n: () => ({ t: (key: string) => key, lang: 'ja_JP' }) }))
vi.mock('@/lib/api', () => ({ metricsApi: api }))
vi.mock('@/components/metrics/ReportPreviewModal', () => ({ default: ({ html, onClose }: { html: string; onClose: () => void }) => <button onClick={onClose}>{`preview ${html}`}</button> }))

import ReportDialog from '@/components/metrics/ReportDialog'

let root: Root
const onClose = vi.fn()
const button = (name: string) => Array.from(document.querySelectorAll('button')).find((el) => el.textContent?.trim() === name)
const click = (name: string) => act(async () => button(name)!.click())

beforeEach(async () => {
  vi.clearAllMocks()
  URL.createObjectURL = vi.fn(() => 'blob:x')
  URL.revokeObjectURL = vi.fn()
  root = createRoot(document.body.appendChild(document.createElement('div')))
  await act(async () => root.render(<ReportDialog serverId="s1" timezone="UTC" onClose={onClose} />))
})
afterEach(async () => {
  await act(async () => root.unmount())
  document.body.replaceChildren()
})

it.each(['daily', 'weekly'])('shows the %s report and closes with it', async (kind) => {
  api.report.mockResolvedValue({ data: kind })
  await click(`analytics.report_view_${kind}`)
  expect(api.report).toHaveBeenCalledWith('s1', { kind, lang: 'ja', tz: 'UTC' })
  expect(onClose).not.toHaveBeenCalled()
  await click(`preview ${kind}`)
  expect(onClose).toHaveBeenCalledTimes(1)
})

it.each(['daily', 'weekly'])('saves the %s report as PDF and closes', async (kind) => {
  api.reportPdf.mockResolvedValue({ data: new Blob(['x']), headers: {} })
  await click(`analytics.report_pdf_${kind}`)
  expect(api.reportPdf).toHaveBeenCalledWith('s1', { kind, lang: 'ja', tz: 'UTC' })
  expect(onClose).toHaveBeenCalledTimes(1)
})

it('stays open after a failure, so another choice can be tried', async () => {
  api.reportPdf.mockRejectedValue(new Error('x'))
  await click('analytics.report_pdf_daily')
  expect(toast.error).toHaveBeenCalledWith('analytics.report_failed')
  expect(onClose).not.toHaveBeenCalled()
  expect(button('analytics.report_view_daily')!.disabled).toBe(false)
})
