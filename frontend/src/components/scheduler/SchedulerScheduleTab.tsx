/**
 * スケジューラプロファイル編集モーダルの「スケジュール」タブ。
 * cron / interval / once / manual と、Cron GUI ビルダー / 遅延 / ジッター / TZ を扱う。
 *
 * [Fix ①] スケジュール種別 manual のラベルを i18n 経由で「条件 / 手動実行のみ」に整合。
 * [Fix ②] delay_seconds / jitter_seconds に、それぞれ意味を明示するヘルプ文と
 *         i アイコン (title 属性ツールチップ) を付与する。
 * [Fix ⑤] timezone を全体設定 UI と同じ TimezonePicker に統合し、初期値を全体設定から継承。
 *
 * [日時ズレ修正]
 *  ・「1回のみ」の `run_at` 入出力で、ブラウザのローカル TZ を当てにせず、
 *    `schedule.timezone` (空ならグローバル TZ = 既定 Asia/Tokyo) で解釈する。
 *  ・保存値はタイムゾーンオフセット付き ISO8601 ("...+09:00") に統一する。
 *  ・表示は対象 TZ で再フォーマットしてから `datetime-local` に流す
 *    (旧実装の `run_at.slice(0,16)` は UTC 文字列を切り取っていたため 9 時間ずれていた)。
 *  ・TZ が変更されたら、保存値も新 TZ で「同じ壁時計」を維持するよう再エンコードする。
 *
 * [今回修正 — 修正1: 数値欄の値削除を許容]
 *  ・interval_seconds / delay_seconds / jitter_seconds の数値 input は、
 *    旧実装 (`|| 60` や Number('') = 0) のせいで「空欄にした瞬間に初期値へ巻き戻る」
 *    挙動になっていた。useNumberDraft フックで「文字列ドラフトを保持し、
 *    数値として解釈できるときだけ親 state に反映する」方式に切り替えることで、
 *    ユーザーは値を一度空にしてから再入力できる。
 *  ・空値の必須チェックは保存 (submit) 時に親モーダル側で行う。
 *  ・初期表示・kind 切替・プロファイル再ロードでは外部値で再同期される
 *    (useNumberDraft が dirty フラグで判定)。
 *
 * [今回修正 — 修正2: Cron 時の timezone 二重表示解消]
 *  ・以前は CronDirectInput 内にも timezone のテキスト入力欄があり、
 *    本タブ下部の TimezonePicker と重複していた。CronDirectInput 側の
 *    timezone UI を撤去し、TZ 設定は本タブ下部の TimezonePicker
 *    (= 全体設定と同じプルダウン) に一本化した。
 */
'use client'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import CronBuilder from './cron/CronBuilder'
import TimezonePicker from '@/components/TimezonePicker'
import Tooltip from '@/components/Tooltip'
import { useNumberDraft } from './useNumberDraft'
import {
  datetimeLocalToIso,
  isoToDatetimeLocal,
  reencodeIsoForTimezone,
  resolveEffectiveTimezone,
  type CronPresetDef,
  type NormalizedProfileConfig,
  type ScheduleKindDef,
} from '@/lib/scheduler'

interface Props {
  config: NormalizedProfileConfig
  presets: CronPresetDef[]
  scheduleKinds?: ScheduleKindDef[]
  onChange: (next: Partial<NormalizedProfileConfig>) => void
}

const INPUT_CLS =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

/** ラベル + Tooltip (hover / focus / tap 全対応)。 */
function FieldLabel({ text, tip }: { text: string; tip?: string }) {
  return (
    <label className="mb-1 flex items-center gap-1 text-xs font-bold text-gray-500">
      <span>{text}</span>
      <Tooltip text={tip || ''} />
    </label>
  )
}

const DEFAULT_KINDS: ScheduleKindDef[] = [
  { id: 'cron', label_key: 'scheduler.kind.cron', description_key: 'scheduler.kind_desc.cron' },
  { id: 'interval', label_key: 'scheduler.kind.interval', description_key: 'scheduler.kind_desc.interval' },
  { id: 'once', label_key: 'scheduler.kind.once', description_key: 'scheduler.kind_desc.once' },
  { id: 'manual', label_key: 'scheduler.kind.manual', description_key: 'scheduler.kind_desc.manual' },
]

export default function SchedulerScheduleTab({ config, presets, scheduleKinds, onChange }: Props) {
  const { t } = useI18n()
  const { timezone: globalTz } = useAppSettings()
  const kinds = scheduleKinds && scheduleKinds.length ? scheduleKinds : DEFAULT_KINDS
  const setSched = (patch: any) =>
    onChange({ schedule: { ...config.schedule, ...patch } })

  const currentKindDef = kinds.find((k) => k.id === config.schedule.kind)
  const kindHelp = currentKindDef?.description_key ? t(currentKindDef.description_key) : ''

  // 1回のみ実行日時の解釈に使う実効タイムゾーン
  // (schedule.timezone が空ならグローバル TZ にフォールバック)
  const effectiveTz = resolveEffectiveTimezone(config.schedule.timezone, globalTz)

  /** datetime-local input の表示値 (対象 TZ の壁時計 "YYYY-MM-DDTHH:MM")。 */
  const runAtLocal = isoToDatetimeLocal(config.schedule.run_at, effectiveTz)

  /** datetime-local input の onChange ハンドラ。対象 TZ で解釈し、オフセット付き ISO で保存。 */
  const handleRunAtChange = (value: string) => {
    setSched({ run_at: value ? datetimeLocalToIso(value, effectiveTz) : '' })
  }

  /** TimezonePicker の onChange ハンドラ。
   *  TZ 変更前後で「壁時計」を維持するため、once の run_at は新 TZ で再エンコードする。
   */
  const handleTimezoneChange = (newTz: string) => {
    const oldEffective = effectiveTz
    const newEffective = resolveEffectiveTimezone(newTz, globalTz)
    const patch: any = { timezone: newTz }
    if (
      config.schedule.kind === 'once' &&
      config.schedule.run_at &&
      oldEffective !== newEffective
    ) {
      patch.run_at = reencodeIsoForTimezone(config.schedule.run_at, oldEffective, newEffective)
    }
    setSched(patch)
  }

  // --- 修正1: 数値欄を「文字列ドラフト」で扱う ---------------------------
  // interval_seconds は kind === 'interval' のときだけ表示するが、
  // フックはレンダリングに依存せず常時呼ぶ (React Hooks ルール)。
  const intervalDraft = useNumberDraft({
    value: config.schedule.interval_seconds,
    onChange: (n) => setSched({ interval_seconds: n }),
    min: 1,
  })
  const delayDraft = useNumberDraft({
    value: config.schedule.delay_seconds,
    onChange: (n) => setSched({ delay_seconds: n }),
    min: 0,
  })
  const jitterDraft = useNumberDraft({
    value: config.schedule.jitter_seconds,
    onChange: (n) => setSched({ jitter_seconds: n }),
    min: 0,
  })

  return (
    <div className="space-y-3">
      <div>
        <FieldLabel
          text={t('scheduler.schedule_kind')}
          tip={t('scheduler.schedule_kind_help')}
        />
        <select
          value={config.schedule.kind}
          onChange={(e) => setSched({ kind: e.target.value as any })}
          className={INPUT_CLS}
        >
          {kinds.map((k) => (
            <option key={k.id} value={k.id}>
              {t(k.label_key)}
            </option>
          ))}
        </select>
        {kindHelp && (
          <p className="mt-1 text-xs text-gray-400">{kindHelp}</p>
        )}
      </div>

      {config.schedule.kind === 'cron' && (
        <CronBuilder
          cron={config.schedule.cron}
          seconds={config.schedule.seconds}
          year={config.schedule.year}
          timezone={config.schedule.timezone}
          fields={config.schedule.builder_state?.fields}
          mode={config.schedule.builder_state?.mode || 'easy'}
          presetId={config.schedule.builder_state?.preset}
          presets={presets}
          onChange={(next) =>
            setSched({
              cron: next.cron,
              seconds: next.seconds,
              year: next.year,
              timezone: next.timezone,
              builder_state: { fields: next.fields, mode: next.mode, preset: next.presetId },
            })
          }
        />
      )}

      {config.schedule.kind === 'interval' && (
        <div>
          <FieldLabel
            text={t('scheduler.interval_seconds')}
            tip={t('scheduler.interval_seconds_help')}
          />
          <input
            type="number"
            inputMode="numeric"
            min={1}
            value={intervalDraft.text}
            onChange={(e) => intervalDraft.setText(e.target.value)}
            className={INPUT_CLS}
            placeholder="60"
          />
          {intervalDraft.isEmpty && (
            <p className="mt-1 text-xs text-amber-500">
              {t('scheduler.interval_seconds_required_hint')}
            </p>
          )}
        </div>
      )}

      {config.schedule.kind === 'once' && (
        <div>
          <FieldLabel
            text={t('scheduler.run_at')}
            tip={t('scheduler.run_at_help')}
          />
          <input
            type="datetime-local"
            value={runAtLocal}
            onChange={(e) => handleRunAtChange(e.target.value)}
            className={INPUT_CLS}
          />
          <p className="mt-1 text-xs text-gray-400">
            {t('scheduler.run_at_tz_hint', { tz: effectiveTz })}
          </p>
        </div>
      )}

      <div className="grid gap-2 md:grid-cols-3">
        <div>
          <FieldLabel
            text={t('scheduler.delay_seconds')}
            tip={t('scheduler.delay_seconds_help')}
          />
          <input
            type="number"
            inputMode="numeric"
            min={0}
            value={delayDraft.text}
            onChange={(e) => delayDraft.setText(e.target.value)}
            className={INPUT_CLS}
            placeholder="0"
          />
          <p className="mt-1 text-xs text-gray-400">{t('scheduler.delay_seconds_help_short')}</p>
        </div>
        <div>
          <FieldLabel
            text={t('scheduler.jitter_seconds')}
            tip={t('scheduler.jitter_seconds_help')}
          />
          <input
            type="number"
            inputMode="numeric"
            min={0}
            value={jitterDraft.text}
            onChange={(e) => jitterDraft.setText(e.target.value)}
            className={INPUT_CLS}
            placeholder="0"
          />
          <p className="mt-1 text-xs text-gray-400">{t('scheduler.jitter_seconds_help_short')}</p>
        </div>
        <div>
          <TimezonePicker
            value={config.schedule.timezone}
            onChange={handleTimezoneChange}
            label={t('scheduler.timezone_label')}
            helperText={t('scheduler.timezone_help')}
          />
        </div>
      </div>
    </div>
  )
}
