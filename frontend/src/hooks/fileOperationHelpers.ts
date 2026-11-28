// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Pure helper types, protected-path guards, and browser download utilities for useFileOperations.
 * JA: useFileOperations 向けの型定義、保護対象パス判定、およびブラウザ Blob ダウンロードユーティリティ。
 */

export interface ClipboardState {
  paths: string[]
  type: 'copy' | 'move'
}

export interface UploadProgressState {
  current: number
  total: number
  percent: number
  fileName: string
}

const PROTECTED_BASENAMES = new Set([
  'server.properties',
  'eula.txt',
  'ops.json',
  'permissions.json',
  'whitelist.json',
  'allowlist.json',
  'banned-players.json',
  'banned-ips.json',
  'world',
  'world_nether',
  'world_the_end',
  'mods',
  'plugins',
])

/**
 * EN: Return whether any path in the selection targets a protected Minecraft configuration or world asset.
 * JA: 選択パスに Minecraft の重要構成ファイルまたはワールド関連資産が含まれるかを判定する。
 */
export function isProtectedServerPath(paths: string[]): boolean {
  return paths.some((p) => {
    const base = p.split('/').filter(Boolean).pop()?.toLowerCase() || ''
    return PROTECTED_BASENAMES.has(base)
  })
}

/**
 * EN: Trigger a browser file download from an in-memory Blob payload and revoke the object URL cleanly.
 * JA: メモリ上の Blob ペイロードからファイルダウンロードを開始し、一時 URL を安全に解放する。
 */
export function triggerBlobDownload(data: BlobPart, filename: string): void {
  const url = window.URL.createObjectURL(new Blob([data]))
  const link = document.createElement('a')
  link.href = url
  link.setAttribute('download', filename)
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => window.URL.revokeObjectURL(url), 1000)
}
