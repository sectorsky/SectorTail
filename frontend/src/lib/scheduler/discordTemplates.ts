/**
 * Discord 送信テンプレート — フロントエンド側定義 (第3回追加)。
 *
 * バックエンドの services/scheduler_engine/discord_templates.py と同期。
 * API レスポンス /api/scheduler/definitions の discord_templates を優先利用し、
 * 取得できない場合のフォールバックとしてここに定義しておく。
 */
import type { DiscordTemplateDef } from './taskTypes'

export const FALLBACK_DISCORD_TEMPLATES: DiscordTemplateDef[] = [
  {
    id: 'server_restart',
    label_key: 'scheduler.discord_template.server_restart',
    title_key: 'scheduler.discord_template.server_restart_title',
    description_key: 'scheduler.discord_template.server_restart_description',
    content_key: 'scheduler.discord_template.server_restart_content',
    color_hex: '#5865F2',
  },
  {
    id: 'server_stop',
    label_key: 'scheduler.discord_template.server_stop',
    title_key: 'scheduler.discord_template.server_stop_title',
    description_key: 'scheduler.discord_template.server_stop_description',
    content_key: 'scheduler.discord_template.server_stop_content',
    color_hex: '#ED4245',
  },
  {
    id: 'server_start',
    label_key: 'scheduler.discord_template.server_start',
    title_key: 'scheduler.discord_template.server_start_title',
    description_key: 'scheduler.discord_template.server_start_description',
    content_key: 'scheduler.discord_template.server_start_content',
    color_hex: '#57F287',
  },
  {
    id: 'backup_success',
    label_key: 'scheduler.discord_template.backup_success',
    title_key: 'scheduler.discord_template.backup_success_title',
    description_key: 'scheduler.discord_template.backup_success_description',
    content_key: 'scheduler.discord_template.backup_success_content',
    color_hex: '#3BA55D',
  },
  {
    id: 'backup_failed',
    label_key: 'scheduler.discord_template.backup_failed',
    title_key: 'scheduler.discord_template.backup_failed_title',
    description_key: 'scheduler.discord_template.backup_failed_description',
    content_key: 'scheduler.discord_template.backup_failed_content',
    color_hex: '#FEE75C',
  },
  {
    id: 'custom',
    label_key: 'scheduler.discord_template.custom',
    title_key: '',
    description_key: '',
    content_key: '',
    color_hex: '#5865F2',
  },
]

export function findDiscordTemplate(
  templates: DiscordTemplateDef[] | undefined | null,
  id: string,
): DiscordTemplateDef | undefined {
  if (!id) return undefined
  const list = templates && templates.length ? templates : FALLBACK_DISCORD_TEMPLATES
  return list.find((t) => t.id === id)
}

/**
 * テンプレ選択時の自動反映: 既存 params に対し、空欄項目だけ埋める。
 * (ユーザーが既に入力した値は壊さない)
 *
 * t は useI18n() の翻訳関数。i18n キーが未定義なら値もセットしない。
 */
export function applyDiscordTemplate(
  template: DiscordTemplateDef | undefined,
  params: Record<string, any>,
  t: (key: string) => string,
): Record<string, any> {
  if (!template) return params
  const out: Record<string, any> = { ...params }
  const tryFill = (key: string, src: string | undefined) => {
    if (!src) return
    const cur = out[key]
    const isEmpty =
      cur === undefined ||
      cur === null ||
      (typeof cur === 'string' && cur.trim() === '')
    if (!isEmpty) return
    const translated = t(src)
    if (translated && translated !== src) {
      out[key] = translated
    }
  }
  tryFill('embed_title', template.title_key)
  tryFill('embed_description', template.description_key)
  tryFill('content', template.content_key)
  // 色は templ 値が必ずある (#5865F2 等)
  const colorCur = out['embed_color']
  if (!colorCur) out['embed_color'] = template.color_hex
  return out
}
