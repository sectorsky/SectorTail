/**
 * 管理者向けスケジューラの「対象サーバー解決」編集 UI。
 *  - single (現サーバーのみ)
 *  - all   (全サーバー)
 *  - list  (複数選択)
 *  - tags  (タグ一致 — server_type 等を簡易タグとして扱う)
 *  - status (状態でフィルタ)
 *
 * server 単位スケジューラでは表示しない (mode=single 固定)。
 */
'use client'
import { useI18n } from '@/contexts/I18nContext'
import type { TargetSelector } from '@/lib/scheduler'

interface Props {
  value: TargetSelector
  servers: Array<{ id: string; name: string; status?: string; server_type?: string }>
  onChange: (next: TargetSelector) => void
}

const INPUT_CLS =
  'rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-xs text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

export default function TargetsEditor({ value, servers, onChange }: Props) {
  const { t } = useI18n()
  const set = (patch: Partial<TargetSelector>) => onChange({ ...value, ...patch })
  const toggleServer = (id: string) => {
    const cur = new Set(value.server_ids || [])
    if (cur.has(id)) cur.delete(id)
    else cur.add(id)
    set({ server_ids: Array.from(cur) })
  }
  return (
    <div className="space-y-2">
      <div>
        <label className="mb-1 block text-xs font-bold text-gray-500">{t('scheduler.targets.mode')}</label>
        <select
          value={value.mode}
          onChange={(e) => set({ mode: e.target.value as TargetSelector['mode'] })}
          className={INPUT_CLS}
        >
          <option value="all">{t('scheduler.targets.all')}</option>
          <option value="list">{t('scheduler.targets.list')}</option>
          <option value="tags">{t('scheduler.targets.tags')}</option>
          <option value="status">{t('scheduler.targets.status')}</option>
        </select>
      </div>

      {value.mode === 'list' && (
        <div className="flex flex-wrap gap-1.5">
          {servers.map((s) => {
            const checked = (value.server_ids || []).includes(s.id)
            return (
              <button
                key={s.id}
                type="button"
                onClick={() => toggleServer(s.id)}
                className={`rounded-xl border px-2 py-1 text-xs font-bold ${
                  checked
                    ? 'border-pastel-pink bg-pastel-pink/30 text-gray-800'
                    : 'border-pastel-blue/30 bg-white/70 text-gray-500 dark:border-dream-border dark:bg-dream-bg/60 dark:text-gray-300'
                }`}
              >
                {s.name}
              </button>
            )
          })}
        </div>
      )}

      {value.mode === 'tags' && (
        <input
          value={(value.tags || []).join(', ')}
          onChange={(e) =>
            set({ tags: e.target.value.split(',').map((s) => s.trim()).filter(Boolean) })
          }
          className={INPUT_CLS}
          placeholder="vanilla, paper, fabric"
        />
      )}

      {value.mode === 'status' && (
        <div className="flex flex-wrap gap-1.5">
          {['running', 'stopped', 'starting', 'stopping', 'crashed'].map((st) => {
            const checked = (value.status || []).includes(st)
            return (
              <button
                key={st}
                type="button"
                onClick={() => {
                  const cur = new Set(value.status || [])
                  if (checked) cur.delete(st)
                  else cur.add(st)
                  set({ status: Array.from(cur) })
                }}
                className={`rounded-xl border px-2 py-1 text-xs font-bold ${
                  checked
                    ? 'border-pastel-pink bg-pastel-pink/30 text-gray-800'
                    : 'border-pastel-blue/30 bg-white/70 text-gray-500 dark:border-dream-border dark:bg-dream-bg/60 dark:text-gray-300'
                }`}
              >
                {t(`scheduler.targets.status_${st}`)}
              </button>
            )
          })}
        </div>
      )}
    </div>
  )
}
