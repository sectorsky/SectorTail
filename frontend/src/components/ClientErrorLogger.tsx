'use client'

import { useEffect } from 'react'

import { logger } from '@/lib/logger'
import { isBackgroundNetworkError } from '@/lib/api'
import { isMonacoCancelation } from '@/hooks/useMonacoTheme'

const IGNORED_ERROR_PATTERNS = [
  'ResizeObserver loop limit exceeded',
  'ResizeObserver loop completed with undelivered notifications',
]

function isBenignBrowserError(message: string): boolean {
  return IGNORED_ERROR_PATTERNS.some((pattern) => message.includes(pattern))
}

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

      // ① Monaco / Loader のキャンセル Rejection をキャプチャフェーズで完全抑制
      if (isMonacoCancelation(reason)) {
        event.preventDefault()
        event.stopImmediatePropagation()
        return
      }

      // 既に SectorTail 側でハンドリング・ロギング済みのエラーは二重出力しない
      if (
        reason !== null &&
        typeof reason === 'object' &&
        (reason as { __sectorTailLogged?: boolean }).__sectorTailLogged
      ) {
        return
      }

      // 標準のキャンセル・中断エラーはスキップ
      if (
        reason instanceof Error &&
        (reason.name === 'AbortError' || reason.name === 'CanceledError')
      ) {
        return
      }

      // バックグラウンド移行時の通信切断エラーは warn に抑制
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
