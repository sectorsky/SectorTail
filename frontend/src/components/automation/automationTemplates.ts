// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Ready-to-use automation templates grouped by trigger type.
 * JA: トリガー種別ごとに提示するオートメーションの定型テンプレート群。
 */

import { blankFormState, type AutomationFormState } from '@/components/automation/useAutomationProfileForm'
import {
  defaultCronFields,
  defaultSchedule,
  FALLBACK_TASK_META,
  GROUP_CATEGORY,
  migrateTaskArray,
  newConditionLeaf,
  newConditionGroup,
  newEventSpec,
  STATE_CHANGED,
  type AutomationTrigger,
  type ConditionLeaf,
  type TriggerType,
} from '@/lib/automation'
import { isProxyServerType } from '@/lib/serverTypes'

export type AutomationTemplateId =
  | 'nightly_backup'
  | 'idle_auto_restart'
  | 'countdown_restart'
  | 'periodic_save'
  | 'discord_daily_report'
  | 'player_join_discord_welcome'
  | 'crash_discord_alert'
  | 'after_play_backup'
  | 'empty_server_backup'
  | 'monthly_world_reset'
  | 'weekly_world_reset'
  | 'group_daily_restart'
  | 'group_idle_stop'
  | 'group_daily_start'
  | 'blank_custom'

/**
 * EN: Descriptor for a selectable quick-start automation template card.
 * JA: スケジュールテンプレート選択カードの表示・識別用定義。
 */
export interface AutomationTemplateMeta {
  id: AutomationTemplateId
  titleKey: string
  descKey: string
  /** EN: Trigger types offering this template. / JA: このテンプレートを提示するトリガー種別。 */
  types: readonly TriggerType[]
  hasConditionBadge?: boolean
  /** EN: Acts on a whole server group and is offered only there. JA: サーバーグループ全体に働き、グループでだけ提示する。 */
  forGroup?: boolean
}

export const AUTOMATION_TEMPLATES: readonly AutomationTemplateMeta[] = [
  {
    id: 'nightly_backup',
    titleKey: 'automation.templates.nightly_backup_title',
    descKey: 'automation.templates.nightly_backup_desc',
    types: ['schedule'],
  },
  {
    id: 'idle_auto_restart',
    titleKey: 'automation.templates.idle_auto_restart_title',
    descKey: 'automation.templates.idle_auto_restart_desc',
    types: ['schedule'],
    hasConditionBadge: true,
  },
  {
    id: 'countdown_restart',
    titleKey: 'automation.templates.countdown_restart_title',
    descKey: 'automation.templates.countdown_restart_desc',
    types: ['schedule'],
  },
  {
    id: 'periodic_save',
    titleKey: 'automation.templates.periodic_save_title',
    descKey: 'automation.templates.periodic_save_desc',
    types: ['schedule'],
  },
  {
    id: 'discord_daily_report',
    titleKey: 'automation.templates.discord_daily_report_title',
    descKey: 'automation.templates.discord_daily_report_desc',
    types: ['schedule'],
  },
  {
    id: 'player_join_discord_welcome',
    titleKey: 'automation.templates.player_join_discord_welcome_title',
    descKey: 'automation.templates.player_join_discord_welcome_desc',
    types: ['event'],
  },
  {
    id: 'crash_discord_alert',
    titleKey: 'automation.templates.crash_discord_alert_title',
    descKey: 'automation.templates.crash_discord_alert_desc',
    types: ['event'],
  },
  {
    id: 'after_play_backup',
    titleKey: 'automation.templates.after_play_backup_title',
    descKey: 'automation.templates.after_play_backup_desc',
    types: ['event'],
    hasConditionBadge: true,
  },
  {
    id: 'empty_server_backup',
    titleKey: 'automation.templates.empty_server_backup_title',
    descKey: 'automation.templates.empty_server_backup_desc',
    types: ['event'],
  },
  {
    id: 'monthly_world_reset',
    titleKey: 'automation.templates.monthly_world_reset_title',
    descKey: 'automation.templates.monthly_world_reset_desc',
    types: ['schedule'],
  },
  {
    id: 'weekly_world_reset',
    titleKey: 'automation.templates.weekly_world_reset_title',
    descKey: 'automation.templates.weekly_world_reset_desc',
    types: ['schedule'],
  },
  {
    id: 'group_daily_restart',
    titleKey: 'automation.templates.group_daily_restart_title',
    descKey: 'automation.templates.group_daily_restart_desc',
    types: ['schedule'],
    forGroup: true,
  },
  {
    id: 'group_daily_start',
    titleKey: 'automation.templates.group_daily_start_title',
    descKey: 'automation.templates.group_daily_start_desc',
    types: ['schedule'],
    forGroup: true,
  },
  {
    id: 'group_idle_stop',
    titleKey: 'automation.templates.group_idle_stop_title',
    descKey: 'automation.templates.group_idle_stop_desc',
    types: ['event'],
    forGroup: true,
  },
  {
    id: 'blank_custom',
    titleKey: 'automation.templates.blank_custom_title',
    descKey: 'automation.templates.blank_custom_desc',
    types: ['schedule', 'event'],
  },
] as const

interface TemplateOptions {
  t: (key: string) => string
  type: TriggerType
  serverId?: string
  servers: { id?: string; server_type?: string }[]
  backupProfiles: { id?: string; server_id?: string }[]
}

interface TemplateContent {
  trigger: AutomationTrigger
  conditions?: ConditionLeaf[]
  tasks: Record<string, unknown>[]
}

function dailyAt(hour: number): AutomationTrigger {
  return {
    ...defaultSchedule(),
    cron: `0 ${hour} * * *`,
    builder_state: {
      mode: 'easy',
      fields: { ...defaultCronFields(), hour: { mode: 'single', value: hour } },
    },
  }
}

const EMPTY_SECONDS = 5 * 60
const STOPPED_SECONDS = 60
const MIN_PLAYED_MINUTES = 10

/**
 * EN: Fires when nobody has been online for five minutes, or a minute after the server stopped. The delay keeps a quick
 *     reconnect from counting, and a stop missed by powering off is noticed at the next start.
 * JA: 5 分間だれもいない場合と、停止して 1 分たった場合に発火する。待ち時間を置くことで一瞬の再接続を除き、
 *     電源を切って見逃した停止も、次に起動したときに検知する。
 */
function afterPlay(targetServerId: string): AutomationTrigger {
  const when = (leaf: Partial<ConditionLeaf>) => ({
    ...newEventSpec(STATE_CHANGED, targetServerId),
    condition: { ...newConditionGroup(), children: [newConditionLeaf({ target_server_id: targetServerId, ...leaf })] },
  })
  return {
    type: 'event',
    events: [
      when({ operator: 'eq', value: 0, duration_seconds: EMPTY_SECONDS }),
      when({ category: 'server_state', kind: 'status', operator: 'one_of', value: 'stopped,crashed', debounce_seconds: STOPPED_SECONDS }),
    ],
  }
}

const GROUP_IDLE_SECONDS = 30 * 60

/**
 * EN: Fires once the group has been up, and empty, for half an hour. Both parts need the time: an idle group that has
 *     only just been started would otherwise count the time it was off and stop again at once.
 * JA: グループが稼働したまま、だれもいない状態が 30 分続くと発火する。両方の条件に時間が必要なのは、起動した直後の
 *     グループが、停止していた時間まで「だれもいない」と数えて、すぐに停止してしまうことを防ぐため。
 */
function groupIdle(): AutomationTrigger {
  const lasting = (kind: string, operator: string, value: number) =>
    newConditionLeaf({ category: GROUP_CATEGORY, kind, operator, value, duration_seconds: GROUP_IDLE_SECONDS })
  return {
    type: 'event',
    events: [{
      ...newEventSpec(STATE_CHANGED),
      condition: { ...newConditionGroup(), children: [lasting('running_count', 'ge', 1), lasting('player_count', 'eq', 0)] },
    }],
  }
}

const RESET_HOUR = 4

function monthlyReset(): AutomationTrigger {
  const hour = { mode: 'single' as const, value: RESET_HOUR }
  const day = { mode: 'single' as const, value: 1 }
  return {
    ...defaultSchedule(),
    cron: `0 ${RESET_HOUR} 1 * *`,
    builder_state: { mode: 'easy', fields: { ...defaultCronFields(), hour, day } },
  }
}

function weeklyReset(): AutomationTrigger {
  const hour = { mode: 'single' as const, value: RESET_HOUR }
  const weekday = { mode: 'single' as const, value: 1 }
  return {
    ...defaultSchedule(),
    cron: `0 ${RESET_HOUR} * * 1`,
    builder_state: { mode: 'easy', fields: { ...defaultCronFields(), hour, weekday } },
  }
}

const WORLD_RESET_DEFAULTS = {
  mode: 'terrain',
  targets: ['overworld', 'nether', 'the_end'],
  announce_minutes: 5,
  backup_enabled: true,
  backup_keep: 3,
  on_start_failure: 'block',
}

const DISCORD_EMBED_DEFAULTS = {
  mode: 'webhook',
  embed_enabled: true,
  embed_footer: '{server_name}',
  embed_footer_icon_url: '{server_icon_url}',
  embed_timestamp: true,
}

/**
 * EN: Build a complete form state from a template, resolving default server and backup targets.
 * JA: テンプレートから、初期サーバー・バックアップ設定を反映した完全なフォーム状態を生成する。
 */
export function buildFormStateFromTemplate(templateId: AutomationTemplateId, options: TemplateOptions): AutomationFormState {
  const { t, type, serverId, servers, backupProfiles } = options
  const targetServerId = serverId ?? servers[0]?.id ?? ''
  const eventTarget = serverId ? '' : targetServerId
  const base = blankFormState(type, eventTarget)
  if (templateId === 'blank_custom') return base

  const task = (task_type: string, params: Record<string, unknown> = {}) => ({
    task_type,
    server_id: targetServerId || null,
    params: { ...(targetServerId ? { server_id: targetServerId } : {}), ...params },
  })
  const onEvent = (kind: string): AutomationTrigger => ({ type: 'event', events: [newEventSpec(kind, eventTarget)] })
  const backupTask = () => {
    const match = backupProfiles.find((p) => !targetServerId || p.server_id === targetServerId) || backupProfiles[0]
    return task('backup_run_profile', { profile_id: match?.id || '' })
  }

  const builders: Record<Exclude<AutomationTemplateId, 'blank_custom'>, () => TemplateContent> = {
    nightly_backup: () => ({ trigger: dailyAt(4), tasks: [backupTask()] }),
    idle_auto_restart: () => ({
      trigger: dailyAt(5),
      conditions: [newConditionLeaf({ operator: 'eq', value: 0, target_server_id: eventTarget })],
      tasks: [task('server_restart')],
    }),
    countdown_restart: () => ({
      trigger: dailyAt(5),
      tasks: [
        task('command', { command: t('automation.templates.countdown_msg_5m') }),
        task('wait', { seconds: 240 }),
        task('command', { command: t('automation.templates.countdown_msg_1m') }),
        task('wait', { seconds: 60 }),
        task('server_restart'),
      ],
    }),
    periodic_save: () => ({
      trigger: { ...defaultSchedule(), kind: 'interval', interval_seconds: 1800 },
      tasks: [task('command', { command: 'save-all' })],
    }),
    discord_daily_report: () => ({
      trigger: dailyAt(9),
      tasks: [
        task('discord_send', {
          mode: 'webhook',
          embed_enabled: true,
          embed_title: '📊 {server_name} Daily Status',
          embed_description:
            'Players: **{online_players}/{max_players}**\nTPS: **{tps}** • CPU: **{cpu_percent}** • RAM: **{memory_mb}**',
          embed_color: '#5865F2', // design-allow: discord ブランド色 (外部固定色)
          embed_thumbnail_url: '{server_icon_url}',
          embed_footer: 'SectorTail • {timestamp}',
          embed_timestamp: true,
        }),
      ],
    }),
    player_join_discord_welcome: () => ({
      trigger: onEvent('player.join'),
      tasks: [
        task('discord_send', {
          ...DISCORD_EMBED_DEFAULTS,
          embed_title: '👋 {player} joined {server_name}!',
          embed_description: 'Edition: **{player_edition}** • Online: **{online_players}/{max_players}**',
          embed_color: '#57F287', // design-allow: discord 埋め込み緑 (外部固定色)
          embed_thumbnail_url: '{player_avatar_3d_url}',
        }),
      ],
    }),
    crash_discord_alert: () => ({
      trigger: onEvent('server_state.crashed'),
      tasks: [
        task('discord_send', {
          ...DISCORD_EMBED_DEFAULTS,
          embed_title: '🚨 {server_name} crashed',
          embed_description: 'Detected at {discord_timestamp}',
          embed_color: '#ED4245', // design-allow: discord 埋め込み赤 (外部固定色)
        }),
      ],
    }),
    monthly_world_reset: () => ({
      trigger: monthlyReset(),
      tasks: [task('world_reset', { ...WORLD_RESET_DEFAULTS, timing: 'next_start' })],
    }),
    weekly_world_reset: () => ({
      trigger: weeklyReset(),
      tasks: [task('world_reset', { ...WORLD_RESET_DEFAULTS, timing: 'scheduled' })],
    }),
    after_play_backup: () => ({
      trigger: afterPlay(eventTarget),
      conditions: [newConditionLeaf({ kind: 'played_minutes', operator: 'ge', value: MIN_PLAYED_MINUTES, target_server_id: eventTarget })],
      tasks: [backupTask()],
    }),
    empty_server_backup: () => ({ trigger: onEvent('player.last_left'), tasks: [backupTask()] }),
    group_daily_restart: () => ({
      trigger: dailyAt(5),
      tasks: [
        ...servers
          .filter((server) => server.id && !isProxyServerType(server.server_type))
          .map((server) => ({
            task_type: 'command',
            server_id: server.id,
            continue_on_failure: true,
            params: { server_id: server.id, command: t('automation.templates.countdown_msg_5m') },
          })),
        { task_type: 'wait', params: { seconds: 300 } },
        { task_type: 'group_restart', params: {} },
      ],
    }),
    group_daily_start: () => ({ trigger: dailyAt(17), tasks: [{ task_type: 'group_start', params: {} }] }),
    group_idle_stop: () => ({ trigger: groupIdle(), tasks: [{ task_type: 'group_stop', params: {} }] }),
  }

  const content = builders[templateId]()
  return {
    ...base,
    name: t(`automation.templates.${templateId}_name`),
    definition: {
      ...base.definition,
      trigger: content.trigger,
      conditions: { ...base.definition.conditions, children: content.conditions ?? [] },
    },
    tasks: migrateTaskArray(content.tasks, FALLBACK_TASK_META, serverId ?? null),
  }
}
