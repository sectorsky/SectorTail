// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Authenticated fetch and axios helpers for server mod API endpoints using HttpOnly cookies and CSRF headers.
 * JA: HttpOnly Cookie と CSRF ヘッダーを用いたサーバー Mod API エンドポイント向けの認証付き fetch / axios ヘルパー群。
 */
import axios from 'axios'
import { buildCsrfHeaders, getApiBase } from '@/lib/api'
import { extractErrorMessage, extractFetchError } from '@/lib/utils'

/**
 * EN: Build request headers attaching X-CSRF-Token when performing unsafe state-changing requests.
 * JA: 状態変更リクエスト向けに X-CSRF-Token ヘッダーを付与したヘッダー辞書を生成するヘルパー。
 */
export function buildModAuthHeaders(
  extra?: Record<string, string>,
  method: string = 'POST',
): Record<string, string> {
  return buildCsrfHeaders(method, extra)
}

/**
 * EN: Execute an authenticated JSON request against a server mod endpoint.
 * JA: サーバー Mod エンドポイントへ認証付き JSON リクエストを送信。
 */
export async function requestServerModJson(
  serverId: string,
  path: string,
  method: 'GET' | 'POST',
  body: unknown,
  fallbackError: string,
  t: (k: string) => string,
) {
  const res = await fetch(`${getApiBase()}/api/servers/${encodeURIComponent(serverId)}${path}`, {
    method,
    credentials: 'include',
    headers: buildCsrfHeaders(method, method === 'POST' ? { 'Content-Type': 'application/json' } : undefined),
    body: method === 'POST' ? JSON.stringify(body) : undefined,
  })
  if (!res.ok) throw await extractFetchError(res, fallbackError, t)
  return res.json()
}

/**
 * EN: Upload multiple mod or plugin files sequentially with progress notifications.
 * JA: 進捗通知付きで複数の Mod / プラグインファイルを順次アップロード。
 */
export async function uploadServerModFiles(
  serverId: string,
  files: File[],
  uploadTargetDir: 'auto' | 'mods' | 'plugins',
  t: (k: string, p?: Record<string, string | number>) => string,
  onFileProgress: (label: string, pct: number) => void,
): Promise<{ count: number; failCount: number; lastError: string }> {
  let count = 0
  let failCount = 0
  let lastError = ''
  const targetQuery =
    uploadTargetDir !== 'auto' ? `?target_dir=${encodeURIComponent(uploadTargetDir)}` : ''

  for (let i = 0; i < files.length; i++) {
    const file = files[i]
    const label = files.length > 1 ? `[${i + 1}/${files.length}] ${file.name}` : file.name
    try {
      const formData = new FormData()
      formData.append('file', file)
      onFileProgress(label, 0)
      await axios.post(
        `${getApiBase()}/api/servers/${encodeURIComponent(serverId)}/mods/upload${targetQuery}`,
        formData,
        {
          withCredentials: true,
          headers: buildCsrfHeaders('POST'),
          onUploadProgress: (p) => p.total && onFileProgress(label, Math.round((p.loaded * 100) / p.total)),
        },
      )
      count++
    } catch (err: unknown) {
      failCount++
      lastError = extractErrorMessage(err, t('common.error'), t)
    }
  }
  return { count, failCount, lastError }
}
