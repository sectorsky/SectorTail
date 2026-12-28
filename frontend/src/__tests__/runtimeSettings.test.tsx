// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests for editing, saving, and resetting settings that start from .env, and for finding them by name.
 * JA: .env を初期値とする設定の編集・保存・リセットと、名前での検索のテスト。
 */
import fs from 'node:fs'
import path from 'node:path'
import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const readLanguage = (code: string) => JSON.parse(fs.readFileSync(path.join(process.cwd(), '..', 'data', 'lang', `${code}.json`), 'utf8'))
const en = readLanguage('en_US')
const ja = readLanguage('ja_JP')

const mocks = vi.hoisted(() => ({
  getRuntime: vi.fn(),
  updateRuntime: vi.fn(),
  auth: { user: { role: 'admin' }, hasPermission: () => true },
  toastError: vi.fn(),
}))

const lookup = (dictionary: unknown, key: string) => key.split('.').reduce<any>((node, part) => node?.[part], dictionary)
const translate = (key: string, params?: Record<string, string | number>) =>
  String(lookup(en, key) ?? key).replace(/\{(\w+)\}/g, (_match, name) => String(params?.[name] ?? ''))

vi.mock('@/contexts/I18nContext', () => ({ useI18n: () => ({ t: translate }) }))
vi.mock('@/contexts/AuthContext', () => ({ useAuth: () => mocks.auth }))
vi.mock('@/lib/api', () => ({ settingsApi: { getRuntime: mocks.getRuntime, updateRuntime: mocks.updateRuntime } }))
vi.mock('react-hot-toast', () => ({ default: { success: vi.fn(), error: mocks.toastError } }))

import RuntimeSettingField from '@/components/admin/settings/RuntimeSettingField'
import { RuntimeSettingsProvider, useRuntimeSettings } from '@/hooks/useRuntimeSettings'
import { ADMIN_SETTING_ENTRIES, searchAdminSettings } from '@/lib/adminSettingsIndex'
import { describeValue, DURATION_PRESETS, formatAmount, SETTING_UNITS, toDisplayed, type RuntimeSetting } from '@/lib/runtimeSettings'

const MIB = 1024 * 1024
const make = (name: string, patch: Partial<RuntimeSetting>): RuntimeSetting => ({
  name, kind: 'int', value: 10, initial: 10, initial_from_env: true, changed: false, protected: false, minimum: 1, maximum: 1000, choices: [], ...patch,
})
const SETTINGS = [
  make('BACKUP_MAX_COUNT', {}),
  make('METRICS_RETENTION_DAYS', { value: 60, initial: 30, changed: true, minimum: 0, maximum: 3650 }),
  make('IMPORT_CHUNK_SIZE_BYTES', { value: 5_000_000, initial: 5_000_000, minimum: MIB, maximum: 64 * MIB }),
  make('SFTP_HOST', { kind: 'choice', value: '192.168.1.5', initial: '192.168.1.5', protected: true, choices: ['127.0.0.1', '0.0.0.0'] }),
  make('GITHUB_TOKEN', { kind: 'secret', value: '******1234', initial: '', initial_from_env: false, changed: true, protected: true }),
]

function SaveButton() {
  const { save, dirty } = useRuntimeSettings()
  return <button type="button" data-save data-dirty={dirty} onClick={() => void save()}>save</button>
}

describe('settings that start from .env', () => {
  let container: HTMLDivElement
  let root: Root

  beforeEach(async () => {
    ;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
    mocks.auth.user.role = 'admin'
    mocks.toastError.mockReset()
    mocks.getRuntime.mockReset().mockResolvedValue({ data: { settings: SETTINGS } })
    mocks.updateRuntime.mockReset().mockResolvedValue({ data: { settings: SETTINGS } })
    container = document.createElement('div')
    document.body.appendChild(container)
    root = createRoot(container)
  })

  afterEach(async () => {
    await act(async () => root.unmount())
    container.remove()
  })

  const render = () => act(async () => root.render(
    <RuntimeSettingsProvider>
      {SETTINGS.map(({ name }) => <RuntimeSettingField key={name} name={name} />)}
      <SaveButton />
    </RuntimeSettingsProvider>,
  ))
  const field = (name: string) => container.querySelector<HTMLElement>(`[data-setting="${name}"]`)!
  const saveButton = () => container.querySelector<HTMLButtonElement>('[data-save]')!
  const button = (name: string, label: string) => Array.from(field(name).querySelectorAll('button')).find((item) => item.textContent?.includes(label))!
  const type = async (name: string, value: string) => act(async () => {
    const input = field(name).querySelector('input')!
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!.call(input, value)
    input.dispatchEvent(new Event('input', { bubbles: true }))
    input.dispatchEvent(new FocusEvent('focusout', { bubbles: true }))
  })
  const choose = async (name: string, value: string) => act(async () => {
    const select = field(name).querySelector('select')!
    Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value')!.set!.call(select, value)
    select.dispatchEvent(new Event('change', { bubbles: true }))
  })

  it('marks only changed settings and names the value they would return to', async () => {
    await render()
    expect(field('BACKUP_MAX_COUNT').textContent).not.toContain('Changed')
    expect(field('METRICS_RETENTION_DAYS').textContent).toContain('Changed')
    expect(field('METRICS_RETENTION_DAYS').textContent).toContain('30 days in .env')
    expect(saveButton().dataset.dirty).toBe('false')
  })

  it('saves edits and resets together in stored units', async () => {
    await render()
    await type('IMPORT_CHUNK_SIZE_BYTES', '16')
    await act(async () => button('METRICS_RETENTION_DAYS', 'Return to the initial value').click())
    expect(field('METRICS_RETENTION_DAYS').querySelector('input')!.value).toBe('30')
    await act(async () => saveButton().click())
    expect(mocks.updateRuntime).toHaveBeenCalledWith({ values: { IMPORT_CHUNK_SIZE_BYTES: 16 * MIB }, reset: ['METRICS_RETENTION_DAYS'] })
    expect(saveButton().dataset.dirty).toBe('false')
  })

  it('leaves a value that is not a round number alone when its field is only visited', async () => {
    await render()
    expect(field('IMPORT_CHUNK_SIZE_BYTES').querySelector('input')!.value).toBe('4.77')
    await type('IMPORT_CHUNK_SIZE_BYTES', '4.77')
    expect(saveButton().dataset.dirty).toBe('false')
  })

  it('keeps numbers inside the range and drops an edit that returns to the current value', async () => {
    await render()
    await type('BACKUP_MAX_COUNT', '5000')
    expect(field('BACKUP_MAX_COUNT').querySelector('input')!.value).toBe('1000')
    await type('BACKUP_MAX_COUNT', '10')
    expect(saveButton().dataset.dirty).toBe('false')
  })

  it('offers an address from .env that is not among the choices', async () => {
    await render()
    const options = Array.from(field('SFTP_HOST').querySelectorAll('option')).map((option) => option.textContent)
    expect(options).toEqual(['Only this computer', 'Other devices too', '192.168.1.5'])
    await choose('SFTP_HOST', '0.0.0.0')
    expect(saveButton().dataset.dirty).toBe('true')
    await choose('SFTP_HOST', '192.168.1.5')
    expect(saveButton().dataset.dirty).toBe('false')
  })

  it('never puts a saved secret into its field and can remove it', async () => {
    await render()
    const input = field('GITHUB_TOKEN').querySelector('input')!
    expect([input.type, input.value, input.placeholder]).toEqual(['password', '', 'Saved (******1234)'])
    await act(async () => button('GITHUB_TOKEN', 'Remove').click())
    await act(async () => saveButton().click())
    expect(mocks.updateRuntime).toHaveBeenCalledWith({ values: {}, reset: ['GITHUB_TOKEN'] })
  })

  it('keeps edits when saving fails', async () => {
    mocks.updateRuntime.mockRejectedValue({ response: { status: 400, data: { detail: 'refused' } } })
    await render()
    await type('BACKUP_MAX_COUNT', '20')
    await act(async () => saveButton().click())
    expect(mocks.toastError).toHaveBeenCalledOnce()
    expect(field('BACKUP_MAX_COUNT').querySelector('input')!.value).toBe('20')
    expect(saveButton().dataset.dirty).toBe('true')
  })

  it('locks protected settings for people who are not administrators', async () => {
    mocks.auth.user.role = 'user'
    await render()
    expect(field('SFTP_HOST').querySelector('select')!.disabled).toBe(true)
    expect(field('GITHUB_TOKEN').querySelector('input')!.disabled).toBe(true)
    expect(button('GITHUB_TOKEN', 'Remove')).toBeUndefined()
    expect(field('BACKUP_MAX_COUNT').querySelector('input')!.disabled).toBe(false)
  })
})

describe('texts and search of the shared settings', () => {
  it('has texts for every unit, period, and index entry in both languages', () => {
    for (const dictionary of [en, ja]) {
      for (const { key } of Object.values(SETTING_UNITS)) {
        expect(lookup(dictionary, `runtime_settings.units.${key}`), key).toBeTruthy()
        expect(lookup(dictionary, `runtime_settings.amounts.${key}`), key).toBeTruthy()
      }
      for (const { key } of Object.values(DURATION_PRESETS).flat()) expect(lookup(dictionary, `runtime_settings.durations.${key}`), key).toBeTruthy()
      for (const { labelKey } of ADMIN_SETTING_ENTRIES) expect(typeof lookup(dictionary, labelKey), labelKey).toBe('string')
    }
    expect(new Set(ADMIN_SETTING_ENTRIES.map(({ id }) => id)).size).toBe(ADMIN_SETTING_ENTRIES.length)
    const indexed = ADMIN_SETTING_ENTRIES.map(({ id }) => id).filter((id) => /^[A-Z]/.test(id)).sort()
    expect(indexed).toEqual(Object.keys(en.runtime_settings.fields).sort())
  })

  it('shows a unit for every number whose name states one', () => {
    const measured = Object.keys(en.runtime_settings.fields).filter((name) => /_(SECONDS|MINUTES|DAYS|BYTES|MB|PERCENT|TTL|AGE)$/.test(name))
    expect(measured.length).toBeGreaterThan(0)
    expect(measured.filter((name) => !SETTING_UNITS[name])).toEqual([])
  })

  it('leads every index entry to a place on a page', () => {
    const folders = ['src/components/admin/settings', 'src/components/security', 'src/app/admin']
    const code = folders.flatMap((folder) => fs.readdirSync(path.join(process.cwd(), folder), { recursive: true, encoding: 'utf8' })
      .filter((name) => name.endsWith('.tsx'))
      .map((name) => fs.readFileSync(path.join(process.cwd(), folder, name), 'utf8'))).join('\n')
    const missing = ADMIN_SETTING_ENTRIES.filter(({ id }) => !code.includes(`<Setting id="${id}"`) && !code.includes(`'${id}'`) && !code.includes(`name="${id}"`) && !code.includes(`'#${id}'`))
    expect(missing.map(({ id }) => id)).toEqual([])
  })

  it('finds a setting by its label, by its .env name, and by everyday words', () => {
    const first = (query: string, dictionary: unknown = en) => searchAdminSettings(query, (key) => String(lookup(dictionary, key)))[0]?.id
    expect(first('BACKUP_MAX_COUNT')).toBe('BACKUP_MAX_COUNT')
    expect(first('sftp port')).toBe('SFTP_PORT')
    expect(first('ログインを保つ', ja)).toBe('JWT_EXPIRE_MINUTES')
    expect(first('nas', ja)).toBe('BACKUP_ALLOW_PRIVATE_NETWORK')
    expect(first('log_level')).toBe('log_settings')
    expect(first('APP_PORT')).toBe('env_only')
    expect(searchAdminSettings('   ', (key) => key)).toEqual([])
  })

  it('describes values in units people use', () => {
    expect(describeValue(make('JWT_EXPIRE_MINUTES', {}), 1440, translate)).toBe('1 day')
    expect(describeValue(make('JWT_EXPIRE_MINUTES', {}), 100, translate)).toBe('100 minutes')
    expect(describeValue(make('SFTP_ENABLED', { kind: 'bool' }), false, translate)).toBe('Off')
    expect(formatAmount('IMPORT_MAX_ENTRIES', 1000000)).toBe('1,000,000')
    expect(formatAmount('SFTP_PORT', 65535)).toBe('65535')
    expect(toDisplayed('IMPORT_MAX_EXTRACT_BYTES', 214748364800)).toBe(200)
  })
})
