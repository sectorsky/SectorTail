/**
 * 実行制御 (サーバー状態 / メンテナンス / 重複実行 / 排他グループ /
 * 最大実行回数 / 確認待ち / 対象サーバータグ / 除外サーバータグ) の編集 UI。
 *
 * [今回修正]
 *  ・「アイドル時のみ」(host idle メトリクス未実装) を削除。
 *    プレイヤー無人時のフラグは「only_when_empty (= プレイヤーがいない時のみ)」が
 *    既にあり、ラベルも整理する。
 *  ・「ユーザー承認を必要とする」(require_user_approval) を削除し、
 *    「手動確認を必要とする」(require_confirmation) と統合。
 *    statu「メンテナンス中は除外」(skip_when_maintenance) は
 *    「メンテナンス中のみ」と意味が裏返しの重複だったため削除。
 *  ・各項目に i ボタン Tooltip を導入し、用途・ON にした際の挙動・
 *    他項目との関係を説明する。
 *  ・「排他グループ」「対象サーバータグ」「除外サーバータグ」を
 *    プルダウン候補から選ぶ UI に変更 (実在の候補のみ)。
 *  ・モバイル / タブレットで横はみ出しが起きないよう、すべての行を
 *    grid + min-w-0 + flex-wrap で組み、ラベル・入力・補助テキスト・
 *    Tooltip すべてが安全に折り返すようにする。
 *  ・ロジック (候補集計) は execution/useExecutionCandidates に分離。
 */
'use client'
import { useI18n } from '@/contexts/I18nContext'
import Tooltip from '@/components/Tooltip'
import type { ExecutionControl } from '@/lib/scheduler'
import { useExecutionCandidates } from './execution/useExecutionCandidates'
import TagSelector from './execution/TagSelector'
import ExclusiveGroupPicker from './execution/ExclusiveGroupPicker'

interface Props {
  value: ExecutionControl
  servers?: Array<{ id?: string; server_type?: string; status?: string }>
  onChange: (next: ExecutionControl) => void
}

const INPUT_CLS =
  'w-full min-w-0 rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-xs text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

interface FlagDef {
  key: keyof ExecutionControl
  labelKey: string
  helpKey: string
}

const FLAGS: FlagDef[] = [
  { key: 'only_when_empty', labelKey: 'scheduler.exec.only_when_empty', helpKey: 'scheduler.exec.only_when_empty_help' },
  { key: 'only_when_running', labelKey: 'scheduler.exec.only_when_running', helpKey: 'scheduler.exec.only_when_running_help' },
  { key: 'only_when_stopped', labelKey: 'scheduler.exec.only_when_stopped', helpKey: 'scheduler.exec.only_when_stopped_help' },
  { key: 'only_when_healthy', labelKey: 'scheduler.exec.only_when_healthy', helpKey: 'scheduler.exec.only_when_healthy_help' },
  { key: 'only_when_unhealthy', labelKey: 'scheduler.exec.only_when_unhealthy', helpKey: 'scheduler.exec.only_when_unhealthy_help' },
  { key: 'only_when_maintenance', labelKey: 'scheduler.exec.only_when_maintenance', helpKey: 'scheduler.exec.only_when_maintenance_help' },
  { key: 'require_confirmation', labelKey: 'scheduler.exec.require_confirmation', helpKey: 'scheduler.exec.require_confirmation_help' },
]

/** ラベル + i ボタン Tooltip を 1 行で組むヘルパー。 */
function FieldLabel({ text, tip }: { text: string; tip?: string }) {
  return (
    <label className="mb-1 flex flex-wrap items-center gap-1 text-xs font-bold text-gray-500">
      <span className="break-words">{text}</span>
      <Tooltip text={tip || ''} />
    </label>
  )
}

export default function ExecutionControlEditor({ value, servers, onChange }: Props) {
  const { t } = useI18n()
  const { exclusiveGroups, serverTags } = useExecutionCandidates(servers)
  const set = (patch: Partial<ExecutionControl>) => onChange({ ...value, ...patch })

  return (
    <div className="space-y-3">
      {/* 状態フラグ群 */}
      <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
        {FLAGS.map((f) => (
          <label
            key={f.key}
            className="flex min-w-0 cursor-pointer items-center gap-2 rounded-2xl border border-pastel-blue/30 bg-white/70 px-3 py-2 text-xs font-bold text-gray-700 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
          >
            <input
              type="checkbox"
              checked={!!value[f.key]}
              onChange={(e) => set({ [f.key]: e.target.checked } as any)}
              className="h-4 w-4 shrink-0 accent-pink-500"
            />
            <span className="min-w-0 break-words">{t(f.labelKey)}</span>
            <span className="ml-auto shrink-0">
              <Tooltip text={t(f.helpKey)} />
            </span>
          </label>
        ))}
      </div>

      {/* 重複実行時の挙動 + 排他グループ + 最大実行回数 */}
      <div className="grid gap-2 md:grid-cols-3">
        <div className="min-w-0">
          <FieldLabel
            text={t('scheduler.exec.if_already_running')}
            tip={t('scheduler.exec.if_already_running_help')}
          />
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
        <div className="min-w-0">
          <FieldLabel
            text={t('scheduler.exec.exclusive_group')}
            tip={t('scheduler.exec.exclusive_group_help')}
          />
          <ExclusiveGroupPicker
            value={value.exclusive_group || ''}
            candidates={exclusiveGroups}
            onChange={(next) => set({ exclusive_group: next })}
            placeholder={t('scheduler.exec.exclusive_group_placeholder')}
            noneLabel={t('scheduler.exec.exclusive_group_none')}
            customLabel={t('scheduler.exec.exclusive_group_custom')}
          />
        </div>
        <div className="grid min-w-0 grid-cols-2 gap-2">
          <div className="min-w-0">
            <FieldLabel
              text={t('scheduler.exec.max_runs_per_period')}
              tip={t('scheduler.exec.max_runs_per_period_help')}
            />
            <input
              type="number"
              min={0}
              value={value.max_runs_per_period}
              onChange={(e) => set({ max_runs_per_period: Number(e.target.value) })}
              className={INPUT_CLS}
            />
          </div>
          <div className="min-w-0">
            <FieldLabel
              text={t('scheduler.exec.period_seconds')}
              tip={t('scheduler.exec.period_seconds_help')}
            />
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

      {/* 対象サーバータグ / 除外サーバータグ */}
      <div className="grid gap-2 md:grid-cols-2">
        <div className="min-w-0">
          <FieldLabel
            text={t('scheduler.exec.include_tags')}
            tip={t('scheduler.exec.include_tags_help')}
          />
          <TagSelector
            value={value.include_tags || []}
            candidates={serverTags}
            placeholder={t('scheduler.exec.tags_placeholder')}
            emptyHint={t('scheduler.exec.tags_empty_hint')}
            onChange={(next) => set({ include_tags: next })}
          />
        </div>
        <div className="min-w-0">
          <FieldLabel
            text={t('scheduler.exec.exclude_tags')}
            tip={t('scheduler.exec.exclude_tags_help')}
          />
          <TagSelector
            value={value.exclude_tags || []}
            candidates={serverTags}
            placeholder={t('scheduler.exec.tags_placeholder')}
            emptyHint={t('scheduler.exec.tags_empty_hint')}
            onChange={(next) => set({ exclude_tags: next })}
          />
        </div>
      </div>
    </div>
  )
}
