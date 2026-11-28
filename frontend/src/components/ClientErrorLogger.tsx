'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Global client-side unhandled exception and rejection logging component.
 * JA: グローバルな未処理例外および Promise rejection を捕捉して集約ロガーへ転送するコンポーネント。
 */

import { useEffect } from 'react'

import { logger } from '@/lib/logger'
import { isBackgroundNetworkError } from '@/lib/api'
import { isMonacoCancelation } from '@/hooks/useMonacoTheme'

const IGNORED_ERROR_PATTERNS = [
  'ResizeObserver loop limit exceeded',
  'ResizeObserver loop completed with undelivered notifications',
]

/**
 * EN: Checks if the error message matches benign browser notification patterns.
 * JA: エラーメッセージが無視可能なブラウザ通知パターンに合致するか判定します。
 */
function isBenignBrowserError(message: string): boolean {
  return IGNORED_ERROR_PATTERNS.some((pattern) => message.includes(pattern))
}

/**
 * EN: Serializes unhandled rejection reason into a structured object for error reporting.
 * JA: 未処理 rejection の原因オブジェクトをエラー報告用の構造化オブジェクトに変換します。
 */
function serializeRejectionReason(reason: unknown): Record<string, unknown> {
  if (reason instanceof Error) {
    return {
      name: reason.name,
      message: reason.message,
      stack: reason.stack,
    }
  }
  if (reason && typeof reason === 'object') {
    const obj = reason as Record<string, unknown>
    return {
      type: obj.type ?? obj.name ?? Object.prototype.toString.call(reason),
      message: obj.message ?? obj.msg ?? String(reason),
      detail: (() => {
        try {
          return JSON.stringify(reason)
        } catch {
          return String(reason)
        }
      })(),
    }
  }
  return { reason: String(reason) }
}

/**
 * EN: ClientErrorLogger registers window error and unhandled rejection listeners to stream diagnostic logs.
 * JA: window エラーおよび unhandled rejection リスナーを登録し、診断ログを集約出力するコンポーネント。
 */
export default function ClientErrorLogger() {
  useEffect(() => {
    const handleWindowError = (event: ErrorEvent) => {
      const rawMessage = event.message || ''
      if (isBenignBrowserError(rawMessage)) return

      const locationSuffix = event.filename
        ? ` (${event.filename}:${event.lineno ?? 0}:${event.colno ?? 0})`
        : ''

      if (event.error instanceof Error) {
        logger.fatal(`Uncaught error: ${event.error.message || rawMessage}${locationSuffix}`, event.error)
      } else {
        logger.fatal(`Uncaught error: ${rawMessage || 'Unknown script error'}${locationSuffix}`)
      }
    }

    const handleUnhandledRejection = (event: PromiseRejectionEvent) => {
      const reason: unknown = event.reason

      // EN: Completely suppress Monaco and Loader cancellation rejections in capture phase.
      // JA: Monaco およびローダーのキャンセル Rejection をイベントキャプチャ段階で完全抑制。
      if (isMonacoCancelation(reason)) {
        event.preventDefault()
        event.stopImmediatePropagation()
        return
      }

      // EN: Avoid duplicate logging for errors already captured and logged by SectorTail.
      // JA: 既に SectorTail 側でハンドリング・ロギング済みのエラーは二重出力しない。
      if (
        reason !== null &&
        typeof reason === 'object' &&
        (reason as { __sectorTailLogged?: boolean }).__sectorTailLogged
      ) {
        return
      }

      // EN: Skip standard cancellation and abort errors.
      // JA: 標準のキャンセル・中断エラーはスキップ。
      if (
        reason instanceof Error &&
        (reason.name === 'AbortError' || reason.name === 'CanceledError')
      ) {
        return
      }

      // EN: Demote background network disconnections to warnings to prevent log clutter.
      // JA: バックグラウンド移行時の通信切断エラーは warn に抑制。
      if (isBackgroundNetworkError(reason)) {
        logger.warn('Background network error in unhandled rejection', serializeRejectionReason(reason))
        return
      }

      const serialized = serializeRejectionReason(reason)
      const errorMsg = reason instanceof Error ? reason.message : String(serialized.message ?? 'Unknown reason')
      logger.error(`Unhandled promise rejection: ${errorMsg}`, serialized)
    }

    window.addEventListener('error', handleWindowError)
    window.addEventListener('unhandledrejection', handleUnhandledRejection, true)
    return () => {
      window.removeEventListener('error', handleWindowError)
      window.removeEventListener('unhandledrejection', handleUnhandledRejection, true)
    }
  }, [])

  return null
}
