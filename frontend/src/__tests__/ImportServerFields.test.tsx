// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests that the import settings leave the version and Java to detection until the user picks them.
 * JA: 取り込みの設定で、利用者が選ぶまでバージョンと Java を自動判定に任せることを検証する。
 */
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import ImportServerFields, { AUTO_DETECTED, type ImportServerValues } from '@/components/import/ImportServerFields'
import { toSessionPatch } from '@/components/import/ImportUploadTab'
import { DEFAULT_UPLOAD_FORM, mergeUploadFormFromSessionData } from '@/components/import/importUploadHelpers'

;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
vi.mock('@/contexts/I18nContext', () => ({
  useI18n: () => ({ t: (key: string, params?: Record<string, unknown>) => (params ? `${key} ${Object.values(params).join(' ')}` : key) }),
}))
vi.mock('@/lib/api', () => ({
  serverApi: {
    getMcVersions: async () => ({ data: { versions: [{ id: '26.4.1', type: 'release' }, { id: '1.20.1', type: 'release' }] } }),
    getPaperVersions: async () => ({ data: { versions: ['26.4.1', '1.20.1'] } }),
  },
}))
vi.mock('@/components/server/ServerCategoryAppSelector', () => ({
  default: ({ onChange }: { onChange: (type: string) => void }) => <button type="button" onClick={() => onChange('paper')}>type</button>,
}))

let host: HTMLDivElement
let root: Root
beforeEach(() => {
  host = document.body.appendChild(document.createElement('div'))
  root = createRoot(host)
})
afterEach(async () => {
  await act(async () => root.unmount())
  host.remove()
})

const show = async (values: Partial<ImportServerValues>, onChange: (patch: Partial<ImportServerValues>) => void, detectedVersion?: string) => {
  await act(async () => root.render(
    <ImportServerFields values={{ ...DEFAULT_UPLOAD_FORM, ...values }} onChange={onChange} showSnapshot={false} setShowSnapshot={() => {}} detectedVersion={detectedVersion} />,
  ))
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)) })
}
const versionSelect = () => Array.from(host.querySelectorAll('select')).find((el) => Array.from(el.options).some((option) => option.value === '1.20.1'))!
const choose = (select: HTMLSelectElement, value: string) => act(async () => {
  select.value = value
  select.dispatchEvent(new Event('change', { bubbles: true }))
})

it('keeps the version and Java automatic after the version list has loaded', async () => {
  const onChange = vi.fn()
  await show({}, onChange)
  expect(versionSelect().value).toBe(AUTO_DETECTED)
  expect(versionSelect().options[0].textContent).toBe('import.auto_detect')
  expect(onChange).not.toHaveBeenCalled()
  await show({}, onChange, '1.20.1')
  expect(versionSelect().options[0].textContent).toBe('import.auto_detected 1.20.1')
})

it('passes on only what was picked, and returns to detection when the server type changes', async () => {
  const onChange = vi.fn()
  await show({}, onChange)
  await choose(versionSelect(), '1.20.1')
  expect(onChange).toHaveBeenLastCalledWith({ mc_version: '1.20.1' })
  await act(async () => Array.from(host.querySelectorAll('button')).find((el) => el.textContent === 'type')!.click())
  expect(onChange).toHaveBeenLastCalledWith({ server_type: 'paper', mc_version: AUTO_DETECTED, java_version: AUTO_DETECTED })
  expect(toSessionPatch({ server_type: 'paper', mc_version: AUTO_DETECTED, java_version: AUTO_DETECTED }, false))
    .toEqual({ server_type: 'paper', mc_version: '', java_version: '' })
})

it('shows only the values the user chose when an import is opened again', () => {
  const opened = (config: object) => mergeUploadFormFromSessionData(DEFAULT_UPLOAD_FORM, { target_server_name: 'srv', config })
  expect(opened({ server_type: 'paper', detected: { mc_version: '1.20.1' } })).toMatchObject({ server_type: 'paper', mc_version: '', java_version: '' })
  expect(opened({ server_type: 'paper', mc_version: '1.19.4', java_version: '17' })).toMatchObject({ mc_version: '1.19.4', java_version: '17' })
})
