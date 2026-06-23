/**
 * スケジューラ「タスク」タブ拡張 — 動的フォーム描画コンポーネント (第3回完成版)。
 *
 * 渡されたタスク定義 (TaskDefinition) のスキーマに従って、
 * params の編集 UI を組み立てる。
 *
 * [第1回基盤]
 *  - 値タイプごとに input/select/textarea を切替える
 *  - 既存スケジューラの Tooltip 実装 (@/components/Tooltip) を流用する
 *  - secret フィールドは type=password で表示し、UI からも盗み見しにくくする
 *
 * [第2回拡張]
 *  - show_when によるフィールド表示制御
 *  - 不要 field は描画しないだけでなく、送信 payload からも除外される
 *  - 基本フィールド / 詳細設定の二段表示
 *  - datetime / time / weekdays / headers 対応
 *
 * [第3回拡張 — 本ファイルで完成]
 *  - discord_credential / scheduler_profile / embed_fields / color の値タイプ
 *  - disabled_when 評価による input 非活性 (描画はする)
 *  - channel_id の特別制御: 選択中 Discord 資格情報セットに default_channel_id が
 *    含まれている場合、タスク側 channel_id 入力欄を非活性にし、補助説明文を出す
 *  - テンプレート選択 watcher: template が変わったら applyDiscordTemplate で
 *    既存ユーザー入力を壊さずに「空欄項目だけ」初期値を反映する
 *  - props で credentials / schedulerProfiles / discordTemplates を受け取り、
 *    対応する select コンポーネントに伝搬する
 */
'use client'
import { ChevronDown, ChevronRight } from 'lucide-react'
import { useEffect, useId, useMemo, useRef, useState } from 'react'

import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import {
  isDisabledWhenSatisfied,
  isShowWhenSatisfied,
  splitBasicAdvanced,
} from '@/lib/scheduler/taskDefinitions'
import {
  FALLBACK_DISCORD_TEMPLATES,
  applyDiscordTemplate,
  findDiscordTemplate,
} from '@/lib/scheduler/discordTemplates'
import type {
  DiscordCredentialSetSafe,
  DiscordTemplateDef,
  SchedulerProfileLite,
  SchedulerTaskItem,
  TaskDefinition,
  TaskFieldDef,
} from '@/lib/scheduler/taskTypes'

import {
  BackupProfileSelectInput,
  BoolInput,
  ColorInput,
  DateTimeInput,
  DiscordCredentialSelectInput,
  EmbedFieldsInput,
  EnumInput,
  HeadersInput,
  IntInput,
  SchedulerProfileSelectInput,
  SecretInput,
  ServerSelectInput,
  StringInput,
  TextareaInput,
  TimeInput,
  WeekdaysInput,
} from './TaskFieldInputs'

interface Props {
  task: SchedulerTaskItem
  definition: TaskDefinition
  servers: any[]
  backupProfiles: any[]
  /** context によりすでに server_scope_only / global_scope_only を絞った field 集合 */
  fields: TaskFieldDef[]
  /** [第3回] Discord 資格情報セット一覧 (全体 + サーバー専用 マージ済み) */
  credentials: DiscordCredentialSetSafe[]
  /** [第3回] スケジューラープロファイル一覧 (target_profile_id 用) */
  schedulerProfiles: SchedulerProfileLite[]
  /** [第3回] Discord 送信テンプレート定義 (API 取得 or フォールバック) */
  discordTemplates: DiscordTemplateDef[]
  onParamChange: (key: string, value: any) => void
  /** [第3回] 複数 params をまとめて差し替える (テンプレ適用時に使う) */
  onParamsReplace?: (next: Record<string, any>) => void
  onServerIdChange: (value: string) => void
}

export default function TaskDynamicForm({
  task,
  definition,
  servers,
  backupProfiles,
  fields,
  credentials,
  schedulerProfiles,
  discordTemplates,
  onParamChange,
  onParamsReplace,
  onServerIdChange,
}: Props) {
  const { t } = useI18n()
  const [showAdvanced, setShowAdvanced] = useState(false)
  // [今回修正] aria-controls 用に安定した ID を用意。
  //   開閉トリガー button と、その対象である詳細設定パネル <div> を結びつける。
  const advancedPanelId = useId()

  // サーバー連動: server_id が指定されていればバックアッププロファイルを絞る
  const effectiveBackups = useMemo(() => {
    if (!task.server_id) return backupProfiles
    return backupProfiles.filter((bp: any) => bp.server_id === task.server_id)
  }, [backupProfiles, task.server_id])

  // show_when を満たす field のみに絞り、basic / advanced に仕分け
  const visibleFields = useMemo(
    () =>
      fields.filter((f) => isShowWhenSatisfied(f.show_when, task.params || {})),
    [fields, task.params],
  )
  const { basic, advanced } = useMemo(
    () => splitBasicAdvanced(visibleFields),
    [visibleFields],
  )

  // ── テンプレート選択 watcher (Discord送信タスク) ───────────────────────
  // template が変わった瞬間に空欄だけ埋める
  const prevTemplateRef = useRef<string>(String(task.params?.template || ''))
  useEffect(() => {
    if (definition.task_type !== 'discord_send') return
    const cur = String(task.params?.template || '')
    if (cur === prevTemplateRef.current) return
    prevTemplateRef.current = cur
    if (!cur) return
    const tplList = discordTemplates && discordTemplates.length
      ? discordTemplates
      : FALLBACK_DISCORD_TEMPLATES
    const tpl = findDiscordTemplate(tplList, cur)
    if (!tpl) return
    const nextParams = applyDiscordTemplate(tpl, task.params || {}, t)
    if (onParamsReplace) {
      onParamsReplace(nextParams)
    } else {
      // フォールバック: 1 件ずつ反映
      for (const [k, v] of Object.entries(nextParams)) {
        if ((task.params || {})[k] !== v) onParamChange(k, v)
      }
    }
    // [意図] discordTemplates / t の変更で再発火しないよう deps を絞る
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [task.params?.template])

  // ── channel_id の特別制御 (Bot 方式 + 資格情報セット.default_channel_id) ─
  const channelIdHelper = useMemo(
    () => computeChannelIdHelper(task, credentials, t),
    [task, credentials, t],
  )

  // [第3回修正] 資格情報セット側に default_channel_id があるなら、
  // タスク側 params.channel_id に古い値が残っていてもクリアする (実行時の
  // 二重指定を防ぐ)。逆に inherited → manual に切り替わった瞬間は値を維持する。
  const lastInheritedRef = useRef<boolean>(false)
  useEffect(() => {
    if (definition.task_type !== 'discord_send') return
    const isInherited = channelIdHelper.mode === 'inherited'
    if (isInherited && !lastInheritedRef.current) {
      // inherited に切り替わった瞬間: 値をクリアする (UI 入力欄は非活性で見えなくなる)
      if (task.params?.channel_id) {
        onParamChange('channel_id', '')
      }
    }
    lastInheritedRef.current = isInherited
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [channelIdHelper.mode])

  if (visibleFields.length === 0) {
    return (
      <p className="rounded-2xl bg-pastel-blue/10 px-3 py-2 text-xs text-gray-500 dark:bg-dream-bg dark:text-gray-400">
        {t('scheduler.task_no_fields')}
      </p>
    )
  }

  const renderField = (field: TaskFieldDef) => (
    <FieldRow
      key={field.name}
      field={field}
      task={task}
      servers={servers}
      backupProfiles={effectiveBackups}
      credentials={credentials}
      schedulerProfiles={schedulerProfiles}
      channelIdHelper={channelIdHelper}
      onParamChange={onParamChange}
      onServerIdChange={onServerIdChange}
    />
  )

  return (
    <div className="space-y-2">
      {basic.map(renderField)}

      {advanced.length > 0 && (
        <div className="rounded-2xl border border-pastel-blue/20 bg-white/40 p-2 dark:border-dream-border dark:bg-dream-bg/40">
          {/*
            [今回修正 — nested button hydration error 対応]
            旧構造: <button> の子に <Tooltip>(中身 <button>) を入れていたため、
              「<button> cannot be a descendant of <button>」hydration error が発生。
            新構造: ヘッダ行を 1 つの flex 行として、左側に「開閉用 <button>」を、
              右側に <Tooltip> を兄弟として並べる。これで Tooltip 共通部品の
              実装にかかわらず DOM 上 nested button が起きない。
            a11y: 開閉トリガーには aria-expanded / aria-controls を付与し、
              Tooltip も独立してフォーカス可能なので、両方をキーボード操作できる。
          */}
          <div className="flex w-full items-center gap-1 px-2 py-1 text-[11px] font-black text-gray-500 dark:text-gray-300">
            <button
              type="button"
              onClick={() => setShowAdvanced((v) => !v)}
              aria-expanded={showAdvanced}
              aria-controls={advancedPanelId}
              className="-mx-2 -my-1 flex flex-1 items-center gap-1 rounded-2xl px-2 py-1 text-left transition hover:bg-pastel-blue/20 dark:hover:bg-dream-surface"
            >
              {showAdvanced ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
              <span>{t('scheduler.task_advanced_section')}</span>
            </button>
            <Tooltip text={t('scheduler.task_advanced_section_tip')} />
          </div>
          {showAdvanced && (
            <div id={advancedPanelId} className="mt-2 space-y-2">
              {advanced.map(renderField)}
            </div>
          )}
        </div>
      )}

      {!definition.implemented && (
        <p className="rounded-2xl bg-amber-50 px-3 py-2 text-[11px] text-amber-700 dark:bg-amber-500/10 dark:text-amber-200">
          {t('scheduler.task_pending_impl')}
        </p>
      )}
    </div>
  )
}

// ─────────────────────────────────────────────────────────────────────
// channel_id helper 計算
// ─────────────────────────────────────────────────────────────────────
interface ChannelIdHelper {
  mode: 'inherited' | 'manual' | 'missing' | 'na'
  message: string | null
  inheritedChannelId?: string
}

function computeChannelIdHelper(
  task: SchedulerTaskItem,
  credentials: DiscordCredentialSetSafe[],
  t: (k: string, p?: any) => string,
): ChannelIdHelper {
  const params = task.params || {}
  if (task.task_type !== 'discord_send') return { mode: 'na', message: null }
  if ((params.mode || 'webhook') !== 'bot') return { mode: 'na', message: null }
  const credId = String(params.bot_credential_id || '')
  if (!credId) {
    return {
      mode: 'manual',
      message: t('scheduler.discord_channel_helper.no_credential_selected'),
    }
  }
  const cred = (credentials || []).find((c) => c.id === credId && c.kind === 'bot')
  if (!cred) {
    return {
      mode: 'manual',
      message: t('scheduler.discord_channel_helper.credential_not_found'),
    }
  }
  if (cred.has_default_channel_id) {
    return {
      mode: 'inherited',
      inheritedChannelId: cred.default_channel_id,
      message: t('scheduler.discord_channel_helper.inherited_from_credential', {
        channel_id: cred.default_channel_id,
      }),
    }
  }
  return {
    mode: 'manual',
    message: t('scheduler.discord_channel_helper.requires_manual_input'),
  }
}

// ─────────────────────────────────────────────────────────────────────
// 1 フィールド行
// ─────────────────────────────────────────────────────────────────────
interface FieldRowProps {
  field: TaskFieldDef
  task: SchedulerTaskItem
  servers: any[]
  backupProfiles: any[]
  credentials: DiscordCredentialSetSafe[]
  schedulerProfiles: SchedulerProfileLite[]
  channelIdHelper: ChannelIdHelper
  onParamChange: (key: string, value: any) => void
  onServerIdChange: (value: string) => void
}

function FieldRow({
  field,
  task,
  servers,
  backupProfiles,
  credentials,
  schedulerProfiles,
  channelIdHelper,
  onParamChange,
  onServerIdChange,
}: FieldRowProps) {
  const { t } = useI18n()
  const label = t(field.label_key)
  const tip = t(field.tooltip_key)
  const example = t(`${field.tooltip_key}_example`)
  const value =
    field.name === 'server_id'
      ? task.server_id ?? ''
      : task.params?.[field.name] ?? ''

  // disabled_when の評価
  let disabled = isDisabledWhenSatisfied(field.disabled_when, task.params || {})
  // channel_id 特殊制御
  if (
    task.task_type === 'discord_send' &&
    field.name === 'channel_id' &&
    channelIdHelper.mode === 'inherited'
  ) {
    disabled = true
  }

  const labelEl = (
    <label className="mb-1 flex items-center gap-1 text-[11px] font-bold text-gray-500 dark:text-gray-300">
      <span>
        {label}
        {field.required ? ' *' : ''}
      </span>
      {tip && tip !== field.tooltip_key && (
        <Tooltip
          text={tip}
          example={example && example !== `${field.tooltip_key}_example` ? example : undefined}
        />
      )}
    </label>
  )

  let input: React.ReactNode = null
  const kindFilter = (field.meta && field.meta.credential_kind) as
    | 'webhook'
    | 'bot'
    | undefined

  if (field.value_type === 'server') {
    input = (
      <ServerSelectInput
        value={value || ''}
        servers={servers}
        onChange={onServerIdChange}
        disabled={disabled}
      />
    )
  } else if (field.value_type === 'backup_profile') {
    input = (
      <BackupProfileSelectInput
        value={value || ''}
        backupProfiles={backupProfiles}
        onChange={(v) => onParamChange(field.name, v)}
        disabled={disabled}
      />
    )
  } else if (field.value_type === 'discord_credential') {
    input = (
      <DiscordCredentialSelectInput
        value={value || ''}
        credentials={credentials}
        kindFilter={kindFilter}
        onChange={(v) => onParamChange(field.name, v)}
        disabled={disabled}
      />
    )
  } else if (field.value_type === 'scheduler_profile') {
    input = (
      <SchedulerProfileSelectInput
        value={value || ''}
        profiles={schedulerProfiles}
        servers={servers}
        onChange={(v) => onParamChange(field.name, v)}
        disabled={disabled}
      />
    )
  } else if (field.value_type === 'embed_fields') {
    input = (
      <EmbedFieldsInput
        field={field}
        value={value}
        onChange={(v) => onParamChange(field.name, v)}
        disabled={disabled}
      />
    )
  } else if (field.value_type === 'color') {
    input = (
      <ColorInput
        field={field}
        value={value}
        onChange={(v) => onParamChange(field.name, v)}
        disabled={disabled}
      />
    )
  } else if (field.value_type === 'enum') {
    input = (
      <EnumInput
        field={field}
        value={value}
        onChange={(v) => onParamChange(field.name, v)}
        disabled={disabled}
      />
    )
  } else if (field.value_type === 'bool') {
    input = (
      <BoolInput
        field={field}
        value={value}
        onChange={(v) => onParamChange(field.name, v)}
        disabled={disabled}
      />
    )
  } else if (field.value_type === 'int') {
    input = (
      <IntInput
        field={field}
        value={value}
        onChange={(v) => onParamChange(field.name, v)}
        disabled={disabled}
      />
    )
  } else if (field.value_type === 'textarea') {
    input = (
      <TextareaInput
        field={field}
        value={value}
        onChange={(v) => onParamChange(field.name, v)}
        disabled={disabled}
      />
    )
  } else if (field.value_type === 'secret' || field.secret) {
    input = (
      <SecretInput
        field={field}
        value={value}
        onChange={(v) => onParamChange(field.name, v)}
        disabled={disabled}
      />
    )
  } else if (field.value_type === 'datetime') {
    input = (
      <DateTimeInput
        field={field}
        value={value}
        onChange={(v) => onParamChange(field.name, v)}
        disabled={disabled}
      />
    )
  } else if (field.value_type === 'time') {
    input = (
      <TimeInput
        field={field}
        value={value}
        onChange={(v) => onParamChange(field.name, v)}
        disabled={disabled}
      />
    )
  } else if (field.value_type === 'weekdays') {
    input = (
      <WeekdaysInput
        field={field}
        value={value}
        onChange={(v) => onParamChange(field.name, v)}
        disabled={disabled}
      />
    )
  } else if (field.value_type === 'headers') {
    input = (
      <HeadersInput
        field={field}
        value={value}
        onChange={(v) => onParamChange(field.name, v)}
        disabled={disabled}
      />
    )
  } else {
    input = (
      <StringInput
        field={field}
        value={value}
        onChange={(v) => onParamChange(field.name, v)}
        disabled={disabled}
      />
    )
  }

  // channel_id 補助説明
  const showChannelHelper =
    task.task_type === 'discord_send' &&
    field.name === 'channel_id' &&
    channelIdHelper.message

  return (
    <div className="min-w-0">
      {labelEl}
      {input}
      {showChannelHelper && (
        <p
          className={`mt-1 rounded-2xl px-3 py-1.5 text-[10.5px] ${
            channelIdHelper.mode === 'inherited'
              ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-200'
              : 'bg-amber-50 text-amber-700 dark:bg-amber-500/10 dark:text-amber-200'
          }`}
        >
          {channelIdHelper.message}
        </p>
      )}
    </div>
  )
}
