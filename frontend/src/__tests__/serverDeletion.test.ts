// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests that the result of deleting a server is told as it is, also when the answer was lost.
 * JA: 返事が失われた場合も含めて、サーバーの削除の結果を実際のとおりに伝えることを検証するテスト。
 */
import { beforeEach, expect, it, vi } from 'vitest'

const { serverApi } = vi.hoisted(() => ({ serverApi: { delete: vi.fn(), get: vi.fn() } }))
vi.mock('@/lib/api', () => ({ serverApi }))

import { deleteServer } from '@/lib/serverDeletion'
import { translateI18nText } from '@/lib/utils'

const refused = (status: number) => ({ response: { status } })
const lost = { code: 'ECONNABORTED' }

beforeEach(() => vi.resetAllMocks())

it.each([
  [{}, 'deleted'],
  [{ removing_files: true }, 'removing'],
])('reports the answer %j as %s', async (data, result) => {
  serverApi.delete.mockResolvedValue({ data })
  expect(await deleteServer('s', true)).toBe(result)
})

it.each([
  ['the answer was lost and the server is gone', lost, refused(404), 'deleted'],
  ['the proxy failed and the server is gone', refused(500), refused(404), 'deleted'],
  ['nothing can be reached', lost, lost, 'unconfirmed'],
  ['the answer was lost and the server is still there', lost, null, 'unconfirmed'],
])('checks what happened when %s', async (_case, failure, check, result) => {
  serverApi.delete.mockRejectedValue(failure)
  if (check) serverApi.get.mockRejectedValue(check)
  else serverApi.get.mockResolvedValue({ data: {} })
  expect(await deleteServer('s', true)).toBe(result)
})

it.each([
  ['refused', 409],
  ['failed with the server still there', 500],
])('passes the error on when the deletion was %s', async (_case, status) => {
  serverApi.delete.mockRejectedValue(refused(status))
  serverApi.get.mockResolvedValue({ data: {} })
  await expect(deleteServer('s', true)).rejects.toEqual(refused(status))
})

it('translates a text that is part of another text', () => {
  const texts: Record<string, string> = { outer: 'Failed: {reason}', inner: 'busy' }
  const t = (key: string, params?: Record<string, unknown>) => (texts[key] ?? key).replace('{reason}', String(params?.reason))
  expect(translateI18nText(`i18n:outer?reason=${encodeURIComponent('i18n:inner')}`, t)).toBe('Failed: busy')
})
