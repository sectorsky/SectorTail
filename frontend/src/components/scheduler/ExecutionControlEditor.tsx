/**
 * 実行制御 (アイドル時のみ / 無人時のみ / 排他グループ / 最大実行回数 / 確認待ち / タグ等) の編集 UI。
 */
'use client'
import { useI18n } from '@/contexts/I18nContext'
import type { ExecutionControl } from '@/lib/scheduler'

interface Props {
  value: ExecutionControl
  onChange: (next: ExecutionControl) => void
}

const INPUT_CLS =
  'rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-xs text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

const FLAGS: { key: keyof ExecutionControl; labelKey: string }[] = [
  { key: 'only_when_idle', labelKey: 'scheduler.exec.only_when_idle' },
  { key: 'only_when_empty', labelKey: 'scheduler.exec.only_when_empty' },
  { key: 'only_when_running', labelKey: 'scheduler.exec.only_when_running' },
  { key: 'only_when_stopped', labelKey: 'scheduler.exec.only_when_stopped' },
  { key: 'only_when_healthy', labelKey: 'scheduler.exec.only_when_healthy' },
  { key: 'only_when_unhealthy', labelKey: 'scheduler.exec.only_when_unhealthy' },
  { key: 'only_when_maintenance', labelKey: 'scheduler.exec.only_when_maintenance' },
  { key: 'skip_when_maintenance', labelKey: 'scheduler.exec.skip_when_maintenance' },
  { key: 'require_confirmation', labelKey: 'scheduler.exec.require_confirmation' },
  { key: 'require_user_approval', labelKey: 'scheduler.exec.require_user_approval' },
]

export default function ExecutionControlEditor({ value, onChange }: Props) {
  const { t } = useI18n()
  const set = (patch: Partial<ExecutionControl>) => onChange({ ...value, ...patch })
  const setTags = (key: 'include_tags' | 'exclude_tags', raw: string) =>
    set({ [key]: raw.split(',').map((s) => s.trim()).filter(Boolean) } as Partial<ExecutionControl>)

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 gap-1.5 md:grid-cols-2">
        {FLAGS.map((f) => (
          <label
            key={f.key}
            className="flex cursor-pointer items-center gap-2 rounded-2xl border border-pastel-blue/30 bg-white/70 px-3 py-2 text-xs font-bold text-gray-700 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
          >
            <input
              type="checkbox"
              checked={!!value[f.key]}
              onChange={(e) => set({ [f.key]: e.target.checked } as any)}
              className="h-4 w-4 accent-pink-500"
            />
            {t(f.labelKey)}
          </label>
        ))}
      </div>

      <div className="grid gap-2 md:grid-cols-3">
        <div>
          <label className="mb-1 block text-xs font-bold text-gray-500">{t('scheduler.exec.if_already_running')}</label>
          <select
            value={value.if_already_running}
            onChange={(e) => set({ if_already_running: e.target.value as any })}
            className={INPUT_CLS}
          >
            <option value="skip">{t('scheduler.exec.if_skip')}</option>
            <option value="wait">{t('scheduler.exec.if_wait')}</option>
            <option value="cancel_previous">{t('scheduler.exec.if_cancel_previous')}</option>
          </select>
        </div>
        <div>
          <label className="mb-1 block text-xs font-bold text-gray-500">{t('scheduler.exec.exclusive_group')}</label>
          <input
            value={value.exclusive_group}
            onChange={(e) => set({ exclusive_group: e.target.value })}
            className={INPUT_CLS}
            placeholder={t('scheduler.exec.exclusive_group_placeholder')}
          />
        </div>
        <div className="flex items-end gap-2">
          <div className="flex-1">
            <label className="mb-1 block text-xs font-bold text-gray-500">{t('scheduler.exec.max_runs_per_period')}</label>
            <input
              type="number"
              min={0}
              value={value.max_runs_per_period}
              onChange={(e) => set({ max_runs_per_period: Number(e.target.value) })}
              className={INPUT_CLS}
            />
          </div>
          <div className="flex-1">
            <label className="mb-1 block text-xs font-bold text-gray-500">{t('scheduler.exec.period_seconds')}</label>
            <input
              type="number"
              min={0}
              value={value.period_seconds}
              onChange={(e) => set({ period_seconds: Number(e.target.value) })}
              className={INPUT_CLS}
            />
          </div>
        </div>
      </div>

      <div className="grid gap-2 md:grid-cols-2">
        <div>
          <label className="mb-1 block text-xs font-bold text-gray-500">{t('scheduler.exec.include_tags')}</label>
          <input
            value={value.include_tags.join(', ')}
            onChange={(e) => setTags('include_tags', e.target.value)}
            className={INPUT_CLS}
            placeholder="tag1, tag2"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-bold text-gray-500">{t('scheduler.exec.exclude_tags')}</label>
          <input
            value={value.exclude_tags.join(', ')}
            onChange={(e) => setTags('exclude_tags', e.target.value)}
            className={INPUT_CLS}
            placeholder="tag1, tag2"
          />
        </div>
      </div>
    </div>
  )
}
