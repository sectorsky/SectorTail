/**
 * datetime-local <-> ISO8601(タイムゾーン付き) 双方向変換ヘルパー。
 *
 * 「1回のみ (once)」スケジュールの実行日時 (`schedule.run_at`) など、
 * "壁時計の時刻" を意味する値の扱いを一元化する。
 *
 * 旧実装の問題:
 *   - `new Date("YYYY-MM-DDTHH:mm").toISOString()` で保存していたため、
 *     ブラウザのローカル TZ で解釈 → UTC 化 → "...Z" として保存され、
 *     表示は ISO 文字列の先頭 16 文字 (UTC) を切り取って `datetime-local`
 *     に流していたので、JST 18:00 が UTC 09:00 として表示・実行されていた
 *     (9 時間ずれる)。
 *
 * 本ヘルパーの方針:
 *   1. ユーザーが UI で入力した「壁時計の時刻」は、`schedule.timezone`
 *      (空ならグローバル TZ = 既定 Asia/Tokyo) で解釈する。
 *   2. 保存値はタイムゾーンオフセット付きの ISO8601
 *      (`2026-06-23T18:00:00+09:00`) に統一する。
 *      バックエンドの `_parse_iso` / `parse_local_datetime` /
 *      APScheduler `DateTrigger` がいずれも正しく扱える。
 *   3. 表示は ISO 文字列を一旦パースし、対象 TZ の壁時計に再フォーマット
 *      してから `YYYY-MM-DDTHH:MM` 形式で datetime-local に流す。
 *      決して UTC 文字列を `slice(0, 16)` してはならない。
 *   4. タイムゾーンが変更された場合、保存値も新 TZ で「同じ壁時計」になる
 *      よう再フォーマットする (= 数字としての壁時計を維持する)。
 *
 * すべての関数はピュア関数で、副作用を持たない。
 */

export const FALLBACK_TIMEZONE = 'Asia/Tokyo'

/** `schedule.timezone` が空でも必ず有効な IANA 名を返す。 */
export function resolveEffectiveTimezone(scheduleTz: string, globalTz?: string): string {
  return (scheduleTz && scheduleTz.trim()) || (globalTz && globalTz.trim()) || FALLBACK_TIMEZONE
}

/**
 * Intl.DateTimeFormat を使って、指定 ISO 値 (UTC / オフセット付き / naive どれでも可)
 * を、対象 TZ における壁時計の各成分に分解する。
 *
 * 失敗した場合は null を返す。
 */
function getZonedParts(
  iso: string,
  timezone: string,
):
  | {
      year: string
      month: string
      day: string
      hour: string
      minute: string
      second: string
    }
  | null {
  if (!iso) return null
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return null
  try {
    const fmt = new Intl.DateTimeFormat('en-US', {
      timeZone: timezone,
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: false,
    })
    const parts = fmt.formatToParts(d)
    const out: Record<string, string> = {}
    for (const p of parts) {
      if (p.type !== 'literal') out[p.type] = p.value
    }
    // `hour` が "24" になることがあるので "00" に補正
    if (out.hour === '24') out.hour = '00'
    return {
      year: out.year,
      month: out.month,
      day: out.day,
      hour: out.hour,
      minute: out.minute,
      second: out.second || '00',
    }
  } catch {
    return null
  }
}

/**
 * 指定 TZ における ISO のオフセット (分) を求める。
 * 例: Asia/Tokyo, 任意日時 → +540
 *     UTC 任意日時          → 0
 *     America/Los_Angeles, 任意日時 → -480 (DST 期間中は -420)
 */
function getTimezoneOffsetMinutes(iso: string, timezone: string): number {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return 0
  const parts = getZonedParts(iso, timezone)
  if (!parts) return 0
  // 対象 TZ で見た壁時計を UTC として一旦解釈
  const asUtc = Date.UTC(
    Number(parts.year),
    Number(parts.month) - 1,
    Number(parts.day),
    Number(parts.hour),
    Number(parts.minute),
    Number(parts.second),
  )
  // 元の時刻 (絶対時刻) との差 = 対象 TZ のオフセット (ミリ秒)
  const diffMs = asUtc - d.getTime()
  return Math.round(diffMs / 60000)
}

function pad2(n: number | string): string {
  const s = String(n)
  return s.length >= 2 ? s : '0' + s
}

function formatOffset(offsetMinutes: number): string {
  const sign = offsetMinutes >= 0 ? '+' : '-'
  const abs = Math.abs(offsetMinutes)
  const h = Math.floor(abs / 60)
  const m = abs % 60
  return `${sign}${pad2(h)}:${pad2(m)}`
}

/**
 * 保存値 (ISO8601: タイムゾーン付き / UTC `Z` / オフセット付き / naive いずれも可) を、
 * 指定 TZ における `datetime-local` 用文字列 ("YYYY-MM-DDTHH:MM") に変換する。
 *
 * 入力が空のときは "" を返す。
 * パースできない場合は "" を返す (UI 側で空表示)。
 */
export function isoToDatetimeLocal(iso: string, timezone: string): string {
  if (!iso) return ''
  // naive (タイムゾーン無し) はそのまま壁時計として返す (旧データ互換)
  // 例: "2026-06-23T18:00" → そのまま "2026-06-23T18:00"
  if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?$/.test(iso)) {
    return iso.slice(0, 16)
  }
  const parts = getZonedParts(iso, timezone)
  if (!parts) return ''
  return `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}`
}

/**
 * `datetime-local` の入力値 ("YYYY-MM-DDTHH:MM") を、指定 TZ における壁時計として解釈し、
 * タイムゾーンオフセット付き ISO8601 ("YYYY-MM-DDTHH:MM:SS+09:00") へ変換する。
 *
 * 入力が空のときは "" を返す。
 *
 * 重要: 「ローカル壁時計をそのまま埋め込む」のがポイント。
 *       `new Date(...)` を経由するとブラウザのローカル TZ で解釈されてしまう。
 */
export function datetimeLocalToIso(value: string, timezone: string): string {
  if (!value) return ''
  // 期待フォーマット: YYYY-MM-DDTHH:MM (秒は無いのが普通)
  const m = value.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2}))?$/)
  if (!m) return ''
  const [, y, mo, d, hh, mm, ss] = m
  const second = ss ?? '00'
  // 一旦 UTC として解釈して、対象 TZ のオフセットを得る
  // (DST 境界の正確さよりも、入力した壁時計をそのまま保持することを優先)
  const probe = `${y}-${mo}-${d}T${hh}:${mm}:${second}Z`
  const offsetMin = getTimezoneOffsetMinutes(probe, timezone)
  // probe は UTC 解釈のため、対象 TZ から見たオフセットを「ユーザー入力時刻のオフセット」に
  // 流用する: ユーザーが「対象 TZ で hh:mm」と言ったので、そのまま +offset を付ける
  const offsetStr = formatOffset(offsetMin)
  return `${y}-${mo}-${d}T${hh}:${mm}:${second}${offsetStr}`
}

/**
 * タイムゾーンが変更されたとき、保存値の「壁時計」を維持したまま、
 * 新 TZ で再エンコードする。
 *
 * 例: "2026-06-23T18:00:00+09:00" を America/Los_Angeles に変えると
 *     "2026-06-23T18:00:00-07:00" (またはその季節の正しいオフセット) になる。
 *
 * これにより、TZ を切り替えても UI 上に出ている数字が動かない (ユーザーが入力した
 * 値が勝手に書き換えられたように見えない)。
 *
 * 入力が空のときは "" を返す。
 */
export function reencodeIsoForTimezone(
  iso: string,
  oldTimezone: string,
  newTimezone: string,
): string {
  if (!iso) return ''
  // 旧 TZ における壁時計を取得 → 新 TZ で同じ壁時計として再エンコード
  const local = isoToDatetimeLocal(iso, oldTimezone)
  if (!local) return ''
  return datetimeLocalToIso(local, newTimezone)
}

/**
 * 自然文表示用: ISO 値を「対象 TZ の壁時計 + TZ 名」として読みやすくフォーマットする。
 *
 * 例: "2026-06-23T18:00:00+09:00", "Asia/Tokyo"
 *     → "2026-06-23 18:00 (Asia/Tokyo)"
 *
 * パース失敗時は元の文字列をそのまま返す (壊さない)。
 */
export function formatIsoForDisplay(iso: string, timezone: string): string {
  if (!iso) return ''
  const parts = getZonedParts(iso, timezone)
  if (!parts) return iso
  return `${parts.year}-${parts.month}-${parts.day} ${parts.hour}:${parts.minute} (${timezone})`
}
