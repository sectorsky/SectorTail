/**
 * 実行制御 (サーバー状態 / メンテナンス / 重複実行 / 排他グループ /
 * 最大実行回数 / 確認待ち / 対象サーバータグ / 除外サーバータグ) の編集 UI。
 *
 * [既存修正]
 *  ・サーバー単位スケジューラ (serverId が与えられているケース) では、
 *    対象サーバーが当該サーバーに固定されるため「対象サーバータグ /
 *    除外サーバータグ」は意味を持たない。
 *    → コンテキスト (props.isAdminMode) で表示・入力可否を制御し、
 *       サーバー単位のときは当該セクションを非表示にする。
 *    → 共通コンポーネントはそのまま使い続け、画面ごとに別実装を
 *       複製しない方針。
 *  ・タグ候補は種別 / 状態 / ユーザー定義 の 3 グループに分類して
 *    TagSelector に渡す。ステータス系タグは現状の在席に依らず常時表示。
 *  ・モバイル/タブレット幅でも横はみ出しが起きないよう、全行を
 *    grid + min-w-0 + flex-wrap で組み、Tooltip は portal 描画 (Tooltip 側で対応)。
 *  ・ロジック (候補集計) は execution/useExecutionCandidates に分離。
 *
 * [今回修正 — 数値欄の値削除許容]
 *  ・max_runs_per_period / period_seconds は旧実装
 *      value={value.x}   onChange={e => set({ x: Number(e.target.value) })}
 *    のため、空欄に編集した瞬間に Number('') = 0 が親 state へ流れ込み、
 *    結果として「初期値 (0) に即時巻き戻ったように見える」UX バグがあった。
 *    これを共通の NumberDraftInput に置換し、編集中は空欄を保持できる
 *    ようにする (= 親 state は前回値のまま、ドラフトは空)。
 *  ・必須チェックはここでは行わず、SchedulerProfileModal の submit ハンドラに
 *    委譲する (= 入力中の空値を許容)。
 *  ・既存仕様で「0 = 制限なし / 上限なし」の意味は変えない。
 */
'use client'
import { useI18n } from '@/contexts/I18nContext'
import Tooltip from '@/components/Tooltip'
import type { ExecutionControl } from '@/lib/scheduler'
import { useExecutionCandidates } from './execution/useExecutionCandidates'
import TagSelector from './execution/TagSelector'
import ExclusiveGroupPicker from './execution/ExclusiveGroupPicker'
import NumberDraftInput from './NumberDraftInput'

interface Props {
  value: ExecutionControl
  servers?: Array<{ id?: string; server_type?: string; status?: string }>
  /**
   * 管理者用グローバル版なら true、サーバー単位スケジューラ編集中なら false。
   * 未指定時は従来挙動 (= true) を維持して既存呼び出しを壊さない。
   */
  isAdminMode?: boolean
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

export default function ExecutionControlEditor({ value, servers, isAdminMode = true, onChange }: Props) {
  const { t } = useI18n()
  const { exclusiveGroups, serverTags, serverTagGroups } = useExecutionCandidates(servers)
  const set = (patch: Partial<ExecutionControl>) => onChange({ ...value, ...patch })

  // [既存修正] サーバー単位スケジューラでは対象/除外サーバータグを設定しても
  //   対象サーバー (= 当該サーバー自身) に縛られて無意味になるため、UI ごと
  //   非表示にする。保存値は触らない (既存値があれば describe / 再編集時の
  //   整合性を維持。グローバル版に切り替えた場合に復活する)。
  const showTagsSection = isAdminMode

  // TagSelector 用のグループ見出しを i18n 翻訳で組み立てる。
  const tagGroupLabels = {
    type: t('scheduler.exec.tags_group_type'),
    status: t('scheduler.exec.tags_group_status'),
    custom: t('scheduler.exec.tags_group_custom'),
    saved: t('scheduler.exec.tags_group_saved'),
  }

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
            {/*
              [今回修正] 旧 `Number(e.target.value)` から NumberDraftInput に置換。
              空欄を一時的に許容し、削除→再入力ができるようにする。
              保存時の最終正規化は親側 (submit) で行う方針。
            */}
            <NumberDraftInput
              value={value.max_runs_per_period}
              onChange={(n) => set({ max_runs_per_period: n })}
              min={0}
              className={INPUT_CLS}
              placeholder="0"
              ariaLabel={t('scheduler.exec.max_runs_per_period')}
            />
          </div>
          <div className="min-w-0">
            <FieldLabel
              text={t('scheduler.exec.period_seconds')}
              tip={t('scheduler.exec.period_seconds_help')}
            />
            <NumberDraftInput
              value={value.period_seconds}
              onChange={(n) => set({ period_seconds: n })}
              min={0}
              className={INPUT_CLS}
              placeholder="0"
              ariaLabel={t('scheduler.exec.period_seconds')}
            />
          </div>
        </div>
      </div>

      {/*
        対象サーバータグ / 除外サーバータグ。
        サーバー単位スケジューラ (isAdminMode=false) では非表示。
        保存値は触らないので、グローバル版に切り替えれば再表示される。
      */}
      {showTagsSection ? (
        <div className="grid gap-2 md:grid-cols-2">
          <div className="min-w-0">
            <FieldLabel
              text={t('scheduler.exec.include_tags')}
              tip={t('scheduler.exec.include_tags_help')}
            />
            <TagSelector
              value={value.include_tags || []}
              candidates={serverTags}
              groups={serverTagGroups}
              groupLabels={tagGroupLabels}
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
              groups={serverTagGroups}
              groupLabels={tagGroupLabels}
              placeholder={t('scheduler.exec.tags_placeholder')}
              emptyHint={t('scheduler.exec.tags_empty_hint')}
              onChange={(next) => set({ exclude_tags: next })}
            />
          </div>
        </div>
      ) : (
        <p className="rounded-2xl border border-pastel-blue/30 bg-pastel-blue/10 px-3 py-2 text-[11px] text-gray-500 dark:border-dream-border dark:bg-dream-bg/40 dark:text-gray-400 break-words">
          {t('scheduler.exec.tags_hidden_in_server_scope')}
        </p>
      )}
    </div>
  )
}
