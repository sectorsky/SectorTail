/**
 * 既存スケジューラ UI 用ヘルパー (旧形式と新形式の両方を扱える)。
 *
 * - schedulerTaskTypeOptions / schedulerTaskNeedsServer: 既存タスクエディタで使用
 * - buildSchedulerTriggerSummary: プロファイルカードのサマリ。新形式 (composite) と
 *   旧形式 (cron / resource) を自動判別して自然文を組み立てる。
 * - buildSchedulerLastRunLabel: 最終実行日時のラベル。
 */
import { I18nContextType } from '@/contexts/I18nContext'
import { describeConditions, describeSchedule, migrateTriggerConfig } from '@/lib/scheduler'

const TASKS_WITHOUT_SERVER = new Set(['wait', 'broadcast'])

type Translator = I18nContextType['t']

export function buildSchedulerTriggerSummary(
  t: Translator,
  triggerType: string,
  triggerConfig: string,
): string {
  try {
    const config = JSON.parse(triggerConfig || '{}') || {}
    if (config.version && Number(config.version) >= 2) {
      const normalized = migrateTriggerConfig(triggerType, triggerConfig)
      const sched = describeSchedule(t, normalized.schedule)
      const cond = describeConditions(t, normalized.conditions)
      if (cond && cond !== t('scheduler.desc.no_conditions')) {
        return `${sched} ／ ${cond}`
      }
      return sched
    }
    if (triggerType === 'cron') {
      return t('scheduler.trigger_summary_cron', { cron: config.cron || '0 3 * * *' })
    }
    if (triggerType === 'resource') {
      return t('scheduler.trigger_summary_resource', {
        metric: t(`scheduler.resource_metric_${config.metric || 'cpu'}`),
        threshold: Number(config.threshold ?? 90),
      })
    }
    return t('scheduler.trigger_summary_unknown')
  } catch {
    return t('common.error')
  }
}

export function buildSchedulerLastRunLabel(
  t: Translator,
  lastRun: string | undefined,
  formatDate: (value: string) => string,
): string {
  return t('scheduler.last_run_label', {
    date: lastRun ? formatDate(lastRun) : t('scheduler.never'),
  })
}

export function schedulerTaskTypeOptions(t: Translator) {
  return [
    { value: 'command', label: t('scheduler.task_types.command') },
    { value: 'start', label: t('scheduler.task_types.start') },
    { value: 'stop', label: t('scheduler.task_types.stop') },
    { value: 'restart', label: t('scheduler.task_types.restart') },
    { value: 'backup', label: t('scheduler.task_types.backup') },
    { value: 'wait', label: t('scheduler.task_types.wait') },
    { value: 'broadcast', label: t('scheduler.task_types.broadcast') },
  ]
}

export function schedulerTaskNeedsServer(type: string): boolean {
  return !TASKS_WITHOUT_SERVER.has(type)
}
