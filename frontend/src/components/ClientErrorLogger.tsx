'use client'

import { useEffect } from 'react'

import { logger } from '@/lib/logger'

const IGNORED_ERROR_PATTERNS = [
  'ResizeObserver loop limit exceeded',
  'ResizeObserver loop completed with undelivered notifications',
]

function isBenignBrowserError(message: string): boolean {
  return IGNORED_ERROR_PATTERNS.some((pattern) => message.includes(pattern))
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
      if (
        reason !== null &&
        typeof reason === 'object' &&
        (reason as { __sectorTailLogged?: boolean }).__sectorTailLogged
      ) {
        return
      }
      if (
        reason instanceof Error &&
        (reason.name === 'AbortError' || reason.name === 'CanceledError')
      ) {
        return
      }

      if (reason instanceof Error) {
        logger.error(`Unhandled promise rejection: ${reason.message}`, reason)
      } else {
        logger.error('Unhandled promise rejection', reason)
      }
    }

    window.addEventListener('error', handleWindowError)
    window.addEventListener('unhandledrejection', handleUnhandledRejection)
    return () => {
      window.removeEventListener('error', handleWindowError)
      window.removeEventListener('unhandledrejection', handleUnhandledRejection)
    }
  }, [])

  return null
}
