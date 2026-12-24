// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Saves the definition of an automation as a JSON file that can be imported again.
 * JA: オートメーションの定義を、あとで取り込める JSON ファイルとして保存する。
 */
import { automationApi } from '@/lib/api'

export async function downloadAutomation(item: { id: string; name: string }): Promise<void> {
  const { data } = await automationApi.exportJson(item.id)
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }))
  const link = document.createElement('a')
  link.href = url
  link.download = `${(item.name || 'automation').replace(/[^\w.-]+/g, '_')}.json`
  link.click()
  URL.revokeObjectURL(url)
}
