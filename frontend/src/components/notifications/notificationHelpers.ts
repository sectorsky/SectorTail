/**
 * EN: Shared notification item types, detail JSON parsers, ETA formatting, and i18n message token resolution helpers.
 * JA: 通知アイテム型定義、detail JSON 解析、ETA 整形、および i18n トークン解決のための共通ヘルパー。
 */

export interface NotificationItem {
  id: string
  type: string
  status: 'running' | 'success' | 'failed' | 'cancelling' | 'cancelled'
  title: string
  message: string
  detail: string
  group_id: string
  progress: number
  created_at: string
  server_id?: string | null
}

export interface SubProgressShape {
  sub_progress?: number
  sub_label_key?: string
  sub_label_params?: Record<string, string | number>
  sub_eta_seconds?: number
  task_index?: number
  task_total?: number
}

const LEGACY_OTHER_LABELS = new Set(['その他', 'Other', 'Otros', '其他', '기타'])

export function parseNotificationDetail(raw: string): { sub: SubProgressShape; rest: Record<string, any> } {
  if (!raw || raw === '{}') return { sub: {}, rest: {} }
  try {
    const data = JSON.parse(raw)
    if (typeof data !== 'object' || data === null) return { sub: {}, rest: {} }
    const sub: SubProgressShape = {}
    const rest: Record<string, any> = {}
    for (const k of Object.keys(data)) {
      if (
        k === 'sub_progress' ||
        k === 'sub_label_key' ||
        k === 'sub_label_params' ||
        k === 'sub_eta_seconds' ||
        k === 'task_index' ||
        k === 'task_total'
      ) {
        ;(sub as Record<string, any>)[k] = data[k]
      } else {
        rest[k] = data[k]
      }
    }
    return { sub, rest }
  } catch {
    return { sub: {}, rest: {} }
  }
}

export function formatNotificationEta(
  seconds: number | undefined,
  t: (k: string, p?: any) => string,
): string {
  if (seconds == null || !Number.isFinite(seconds)) return ''
  const s = Math.max(0, Math.floor(seconds))
  if (s <= 0) return t('notifications.eta_zero')
  if (s < 60) return t('notifications.eta_seconds', { seconds: s })
  const m = Math.floor(s / 60)
  const rs = s % 60
  if (m < 60) return t('notifications.eta_minutes', { minutes: m, seconds: rs })
  const h = Math.floor(m / 60)
  const rm = m % 60
  return t('notifications.eta_hours', { hours: h, minutes: rm })
}

export function resolveNotificationText(
  raw: string,
  t: (k: string, p?: any) => string,
): string {
  if (!raw) return ''
  if (!raw.startsWith('i18n:')) return raw
  const body = raw.slice('i18n:'.length)
  const qIndex = body.indexOf('?')
  const key = qIndex >= 0 ? body.slice(0, qIndex) : body
  const params: Record<string, string | number> = {}
  if (qIndex >= 0) {
    try {
      const sp = new URLSearchParams(body.slice(qIndex + 1))
      sp.forEach((value, name) => {
        params[name] = value
      })
    } catch {
      /* noop */
    }
  }
  const isOther = (v: unknown) => v === '__other__' || LEGACY_OTHER_LABELS.has(String(v ?? ''))
  if (isOther(params.profile_key) || isOther(params.profile)) {
    params.profile = t('backup.other_profile')
  }
  return t(key, params) || key
}

export function resolveApiErrorDetail(
  raw: any,
  fallbackKey: string,
  t: (k: string, p?: any) => string,
): string {
  if (raw == null) return t(fallbackKey)
  let s = ''
  if (typeof raw === 'string') s = raw
  else if (typeof raw === 'object' && typeof raw.detail === 'string') s = raw.detail
  else {
    try {
      s = JSON.stringify(raw)
    } catch {
      s = String(raw)
    }
  }
  if (s.startsWith('i18n:')) return resolveNotificationText(s, t)
  return s || t(fallbackKey)
}
