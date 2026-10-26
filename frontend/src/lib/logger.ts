/**
 * フロントエンド共通ロガー (5段階ログレベル制御 + バックエンドエラー集約送信)。
 *
 * 仕様:
 *   - ルート `.env` の `NEXT_PUBLIC_LOG_LEVEL` (既定: `INFO`) を `.toUpperCase()` で正規化して参照
 *   - 5段階 (`DEBUG`, `INFO`, `WARN` / `WARNING`, `ERROR`, `FATAL` / `CRITICAL`、大小文字不問) に対応
 *   - 設定レベル未満のブラウザ `console` 出力を抑止
 *   - `error` / `fatal` 呼び出し時は `/api/system/client-logs` へ非同期送信
 *     (`navigator.sendBeacon` 優先、失敗・非対応時は `fetch(..., { keepalive: true })`)
 *   - 同一エラーの短時間連続送信を抑止するデバウンス(重複間引き)機構を内蔵
 */

export type LogLevel = 'DEBUG' | 'INFO' | 'WARN' | 'ERROR' | 'FATAL'
export type LogLevelInput =
  | LogLevel
  | Lowercase<LogLevel>
  | 'WARNING'
  | 'warning'
  | 'CRITICAL'
  | 'critical'
  | string

export interface ClientLogPayload {
  level: LogLevel
  message: string
  stack?: string
  url?: string
  timestamp: string
}

const LEVEL_PRIORITY: Record<LogLevel, number> = {
  DEBUG: 10,
  INFO: 20,
  WARN: 30,
  ERROR: 40,
  FATAL: 50,
}

const MAX_MESSAGE_LENGTH = 4000
const MAX_STACK_LENGTH = 2000
const DEDUPE_WINDOW_MS = 5000
const MAX_DEDUPE_ENTRIES = 200

const recentSentErrors = new Map<string, number>()
let isSendingClientLog = false

export function normalizeLogLevel(raw?: LogLevelInput | null): LogLevel {
  const cleaned = (raw ?? '').toString().trim().toUpperCase()
  switch (cleaned) {
    case 'DEBUG':
      return 'DEBUG'
    case 'INFO':
      return 'INFO'
    case 'WARN':
    case 'WARNING':
      return 'WARN'
    case 'ERROR':
      return 'ERROR'
    case 'FATAL':
    case 'CRITICAL':
      return 'FATAL'
    default:
      return 'INFO'
  }
}

export function getConfiguredLogLevel(): LogLevel {
  // Next.js の webpack DefinePlugin 置換を有効にするため静的プロパティ参照を行い、
  // 大文字・小文字どちらで定義されていても .toUpperCase() で統一正規化する。
  const rawEnv = (process.env.NEXT_PUBLIC_LOG_LEVEL ?? 'INFO').toUpperCase()
  return normalizeLogLevel(rawEnv)
}

function shouldOutputToConsole(level: LogLevel): boolean {
  return LEVEL_PRIORITY[level] >= LEVEL_PRIORITY[getConfiguredLogLevel()]
}

function resolveApiBase(): string {
  if (process.env.NEXT_PUBLIC_API_URL) {
    return process.env.NEXT_PUBLIC_API_URL.replace(/\/+$/, '')
  }
  if (typeof window !== 'undefined' && window.location?.origin) {
    return window.location.origin
  }
  return ''
}

function isErrorLike(
  value: unknown,
): value is { name?: string; message?: string; stack?: string } {
  if (value instanceof Error) return true
  if (value === null || typeof value !== 'object') return false
  const tag = Object.prototype.toString.call(value)
  if (tag === '[object Error]' || tag === '[object DOMException]') return true
  return (
    typeof (value as { message?: unknown }).message === 'string' &&
    typeof (value as { stack?: unknown }).stack === 'string'
  )
}

function stringifyArg(arg: unknown): string {
  if (arg === null) return 'null'
  if (arg === undefined) return 'undefined'
  if (typeof arg === 'string') return arg
  if (typeof arg === 'number' || typeof arg === 'boolean' || typeof arg === 'bigint') {
    return String(arg)
  }
  if (isErrorLike(arg)) {
    const errName = arg.name || 'Error'
    return arg.message ? `${errName}: ${arg.message}` : errName
  }
  try {
    return JSON.stringify(arg)
  } catch {
    return Object.prototype.toString.call(arg)
  }
}

function extractMessageAndStack(args: unknown[]): { message: string; stack?: string } {
  let stack: string | undefined

  for (const arg of args) {
    if (isErrorLike(arg) && typeof arg.stack === 'string' && arg.stack.trim()) {
      stack = arg.stack.slice(0, MAX_STACK_LENGTH)
      break
    }
    if (
      arg !== null &&
      typeof arg === 'object' &&
      'stack' in arg &&
      typeof (arg as { stack?: unknown }).stack === 'string'
    ) {
      const candidate = ((arg as { stack: string }).stack || '').trim()
      if (candidate) {
        stack = candidate.slice(0, MAX_STACK_LENGTH)
        break
      }
    }
  }

  const rawMessage = args.map(stringifyArg).filter(Boolean).join(' ').trim() || 'Unknown frontend error'
  return {
    message: rawMessage.slice(0, MAX_MESSAGE_LENGTH),
    stack,
  }
}

function shouldSendWithDebounce(payload: ClientLogPayload): boolean {
  const now = Date.now()
  if (recentSentErrors.size >= MAX_DEDUPE_ENTRIES) {
    for (const [key, ts] of recentSentErrors.entries()) {
      if (now - ts >= DEDUPE_WINDOW_MS) {
        recentSentErrors.delete(key)
      }
    }
    if (recentSentErrors.size >= MAX_DEDUPE_ENTRIES) {
      const oldestKey = recentSentErrors.keys().next().value
      if (oldestKey !== undefined) {
        recentSentErrors.delete(oldestKey)
      }
    }
  }

  const signature = `${payload.level}|${payload.message}`
  const lastSentAt = recentSentErrors.get(signature)
  if (lastSentAt !== undefined && now - lastSentAt < DEDUPE_WINDOW_MS) {
    return false
  }
  recentSentErrors.set(signature, now)
  return true
}

function dispatchToBackend(level: 'ERROR' | 'FATAL', args: unknown[]): void {
  if (typeof window === 'undefined' || isSendingClientLog) return

  const { message, stack } = extractMessageAndStack(args)
  const payload: ClientLogPayload = {
    level,
    message,
    ...(stack ? { stack } : {}),
    ...(window.location?.href ? { url: window.location.href.slice(0, 2048) } : {}),
    timestamp: new Date().toISOString(),
  }

  if (!shouldSendWithDebounce(payload)) return

  isSendingClientLog = true
  try {
    const endpoint = `${resolveApiBase()}/api/system/client-logs`
    const serialized = JSON.stringify(payload)

    if (typeof navigator !== 'undefined' && typeof navigator.sendBeacon === 'function') {
      try {
        const blob = new Blob([serialized], { type: 'application/json' })
        if (navigator.sendBeacon(endpoint, blob)) {
          return
        }
      } catch {
        // sendBeacon 失敗時は fetch keepalive にフォールバックする
      }
    }

    if (typeof window.fetch === 'function') {
      void window
        .fetch(endpoint, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: serialized,
          keepalive: true,
        })
        .catch(() => {
          // ログ送信エラーによる無限再送ループ・unhandledrejection 再発火を防止
        })
    }
  } catch {
    // JSON 化やブラウザ API 例外がアプリ本体を停止させないよう保護
  } finally {
    isSendingClientLog = false
  }
}

function writeConsole(level: LogLevel, args: unknown[]): void {
  if (!shouldOutputToConsole(level)) return
  const tag = `[${level}]`
  switch (level) {
    case 'DEBUG':
      console.debug(tag, ...args)
      break
    case 'INFO':
      console.info(tag, ...args)
      break
    case 'WARN':
      console.warn(tag, ...args)
      break
    case 'ERROR':
    case 'FATAL':
      console.error(tag, ...args)
      break
  }
}

export const logger = {
  debug(...args: unknown[]): void {
    writeConsole('DEBUG', args)
  },
  info(...args: unknown[]): void {
    writeConsole('INFO', args)
  },
  warn(...args: unknown[]): void {
    writeConsole('WARN', args)
  },
  warning(...args: unknown[]): void {
    writeConsole('WARN', args)
  },
  error(...args: unknown[]): void {
    writeConsole('ERROR', args)
    dispatchToBackend('ERROR', args)
  },
  fatal(...args: unknown[]): void {
    writeConsole('FATAL', args)
    dispatchToBackend('FATAL', args)
  },
  critical(...args: unknown[]): void {
    writeConsole('FATAL', args)
    dispatchToBackend('FATAL', args)
  },
}

export default logger
