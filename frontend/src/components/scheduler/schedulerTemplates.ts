// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Ready-to-use scheduler profile templates and advanced-option detection helpers.
 * JA: スケジューラプロファイル作成用の定型テンプレート群および詳細設定使用判定ヘルパー。
 */

import type { SchedulerFormState } from '@/components/scheduler/useSchedulerProfileForm'
import {
  defaultConditions,
  defaultCronFields,
  defaultExecutionControl,
  defaultProfileConfig,
  FALLBACK_TASK_META,
  migrateTaskArray,
  newId,
  type NormalizedProfileConfig,
} from '@/lib/scheduler'

export type SchedulerTemplateId =
  | 'nightly_backup'
  | 'idle_auto_restart'
  | 'countdown_restart'
  | 'periodic_save'
  | 'discord_daily_report'
  | 'player_join_discord_welcome'
  | 'blank_custom'

/**
 * EN: Descriptor for a selectable quick-start scheduler template card.
 * JA: スケジュールテンプレート選択カードの表示・識別用定義。
 */
export interface SchedulerTemplateMeta {
  id: SchedulerTemplateId
  titleKey: string
  descKey: string
  hasConditionBadge?: boolean
}

export const SCHEDULER_TEMPLATES: readonly SchedulerTemplateMeta[] = [
  {
    id: 'nightly_backup',
    titleKey: 'scheduler.templates.nightly_backup_title',
    descKey: 'scheduler.templates.nightly_backup_desc',
  },
  {
    id: 'idle_auto_restart',
    titleKey: 'scheduler.templates.idle_auto_restart_title',
    descKey: 'scheduler.templates.idle_auto_restart_desc',
    hasConditionBadge: true,
  },
  {
    id: 'countdown_restart',
    titleKey: 'scheduler.templates.countdown_restart_title',
    descKey: 'scheduler.templates.countdown_restart_desc',
  },
  {
    id: 'periodic_save',
    titleKey: 'scheduler.templates.periodic_save_title',
    descKey: 'scheduler.templates.periodic_save_desc',
  },
  {
    id: 'discord_daily_report',
    titleKey: 'scheduler.templates.discord_daily_report_title',
    descKey: 'scheduler.templates.discord_daily_report_desc',
  },
  {
    id: 'player_join_discord_welcome',
    titleKey: 'scheduler.templates.player_join_discord_welcome_title',
    descKey: 'scheduler.templates.player_join_discord_welcome_desc',
    hasConditionBadge: true,
  },
  {
    id: 'blank_custom',
    titleKey: 'scheduler.templates.blank_custom_title',
    descKey: 'scheduler.templates.blank_custom_desc',
  },
] as const

/**
 * EN: Build complete SchedulerFormState from template choice, resolving default server and backup targets.
 * JA: テンプレート選択に基づき、初期サーバー・バックアップ設定を反映した完全なフォーム状態を生成する。
 */
export function buildFormStateFromTemplate(
  templateId: SchedulerTemplateId,
  options: {
    t: (key: string) => string
    serverId?: string
    servers: { id?: string }[]
    backupProfiles: { id?: string; server_id?: string }[]
  },
): SchedulerFormState {
  const { t, serverId, servers, backupProfiles } = options
  const targetServerId = serverId ?? servers[0]?.id ?? null
  const cfg = defaultProfileConfig(serverId)

  const baseCron = (hour: number) => ({
    ...cfg.schedule,
    kind: 'cron' as const,
    cron: `0 ${hour} * * *`,
    builder_state: {
      mode: 'easy' as const,
      fields: {
        ...defaultCronFields(),
        minute: { mode: 'single' as const, value: 0 },
        hour: { mode: 'single' as const, value: hour },
      },
    },
  })

  if (templateId === 'nightly_backup') {
    const matchingBackup =
      backupProfiles.find((p) => !targetServerId || p.server_id === targetServerId) || backupProfiles[0]
    return {
      name: t('scheduler.templates.nightly_backup_name'),
      is_enabled: true,
      config: { ...cfg, schedule: baseCron(4) },
      tasks: migrateTaskArray(
        [
          {
            task_type: 'backup',
            server_id: targetServerId,
            params: {
              ...(targetServerId ? { server_id: targetServerId } : {}),
              profile_id: matchingBackup?.id || '',
            },
          },
        ],
        FALLBACK_TASK_META,
        serverId ?? null,
      ),
    }
  }

  if (templateId === 'idle_auto_restart') {
    const emptyConditions = {
      ...defaultConditions(),
      children: [
        {
          id: newId('c'),
          type: 'leaf' as const,
          category: 'player',
          kind: 'count',
          operator: 'eq',
          value: 0,
          ...(!serverId && targetServerId ? { target_server_id: targetServerId } : {}),
        },
      ],
    }
    return {
      name: t('scheduler.templates.idle_auto_restart_name'),
      is_enabled: true,
      config: {
        ...cfg,
        schedule: baseCron(5),
        conditions: emptyConditions,
        execution: { ...defaultExecutionControl(), only_when_empty: true },
      },
      tasks: migrateTaskArray(
        [
          {
            task_type: 'server_restart',
            server_id: targetServerId,
            params: targetServerId ? { server_id: targetServerId } : {},
          },
        ],
        FALLBACK_TASK_META,
        serverId ?? null,
      ),
    }
  }

  if (templateId === 'countdown_restart') {
    const srvParam = targetServerId ? { server_id: targetServerId } : {}
    return {
      name: t('scheduler.templates.countdown_restart_name'),
      is_enabled: true,
      config: { ...cfg, schedule: baseCron(5) },
      tasks: migrateTaskArray(
        [
          {
            task_type: 'command',
            server_id: targetServerId,
            params: { ...srvParam, command: t('scheduler.templates.countdown_msg_5m') },
          },
          { task_type: 'wait', server_id: targetServerId, params: { seconds: 240 } },
          {
            task_type: 'command',
            server_id: targetServerId,
            params: { ...srvParam, command: t('scheduler.templates.countdown_msg_1m') },
          },
          { task_type: 'wait', server_id: targetServerId, params: { seconds: 60 } },
          { task_type: 'server_restart', server_id: targetServerId, params: srvParam },
        ],
        FALLBACK_TASK_META,
        serverId ?? null,
      ),
    }
  }

  if (templateId === 'periodic_save') {
    return {
      name: t('scheduler.templates.periodic_save_name'),
      is_enabled: true,
      config: {
        ...cfg,
        schedule: { ...cfg.schedule, kind: 'interval', interval_seconds: 1800 },
      },
      tasks: migrateTaskArray(
        [
          {
            task_type: 'command',
            server_id: targetServerId,
            params: {
              ...(targetServerId ? { server_id: targetServerId } : {}),
              command: 'save-all',
            },
          },
        ],
        FALLBACK_TASK_META,
        serverId ?? null,
      ),
    }
  }

  if (templateId === 'discord_daily_report') {
    return {
      name: t('scheduler.templates.discord_daily_report_name'),
      is_enabled: true,
      config: { ...cfg, schedule: baseCron(9) },
      tasks: migrateTaskArray(
        [
          {
            task_type: 'discord_send',
            server_id: targetServerId,
            params: {
              ...(targetServerId ? { server_id: targetServerId } : {}),
              mode: 'webhook',
              embed_enabled: true,
              embed_title: '📊 {server_name} Daily Status',
              embed_description:
                'Players: **{online_players}/{max_players}**\nTPS: **{tps}** • CPU: **{cpu_percent}** • RAM: **{memory_mb}**',
              embed_color: '#5865F2', // design-allow: discord ブランド色 (外部固定色)
              embed_thumbnail_url: '{server_icon_url}',
              embed_footer: 'SectorTail • {timestamp}',
              embed_timestamp: true,
            },
          },
        ],
        FALLBACK_TASK_META,
        serverId ?? null,
      ),
    }
  }

  if (templateId === 'player_join_discord_welcome') {
    const joinConditions = {
      ...defaultConditions(),
      children: [
        {
          id: newId('c'),
          type: 'leaf' as const,
          category: 'player',
          kind: 'join',
          operator: 'eq',
          value: true,
          ...(!serverId && targetServerId ? { target_server_id: targetServerId } : {}),
        },
      ],
    }
    return {
      name: t('scheduler.templates.player_join_discord_welcome_name'),
      is_enabled: true,
      config: {
        ...cfg,
        schedule: { ...cfg.schedule, kind: 'interval', interval_seconds: 15 },
        conditions: joinConditions,
      },
      tasks: migrateTaskArray(
        [
          {
            task_type: 'discord_send',
            server_id: targetServerId,
            params: {
              ...(targetServerId ? { server_id: targetServerId } : {}),
              mode: 'webhook',
              embed_enabled: true,
              embed_title: '👋 {player} joined {server_name}!',
              embed_description:
                'Edition: **{player_edition}** • Online: **{online_players}/{max_players}**',
              embed_color: '#57F287', // design-allow: discord 埋め込み緑 (外部固定色)
              embed_thumbnail_url: '{player_avatar_3d_url}',
              embed_footer: '{server_name}',
              embed_footer_icon_url: '{server_icon_url}',
              embed_timestamp: true,
            },
          },
        ],
        FALLBACK_TASK_META,
        serverId ?? null,
      ),
    }
  }

  return {
    name: '',
    is_enabled: true,
    config: defaultProfileConfig(serverId),
    tasks: [],
  }
}

/**
 * EN: Determine whether a profile config uses conditions or non-default execution policies.
 * JA: プロファイル設定が発火条件または既定以外の実行制御オプションを使用しているか判定する。
 */
export function hasAdvancedSchedulerConfig(cfg: NormalizedProfileConfig, _serverId?: string): boolean {
  void _serverId
  if ((cfg.conditions?.children?.length ?? 0) > 0) return true
  const ex = cfg.execution
  if (
    ex.only_when_empty ||
    ex.only_when_running ||
    ex.only_when_stopped ||
    ex.only_when_healthy ||
    ex.only_when_unhealthy ||
    ex.only_when_maintenance ||
    ex.if_already_running !== 'skip' ||
    Boolean(ex.exclusive_group) ||
    ex.max_runs_per_period > 0 ||
    ex.period_seconds > 0 ||
    ex.require_confirmation
  ) {
    return true
  }
  return false
}
