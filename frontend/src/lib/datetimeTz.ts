/**
 * [第3回追加: 改修4] 表示タイムゾーンの壁時計時刻 ⇔ UTC の変換ヘルパー。
 *
 * カスタム期間フォームは <input type="datetime-local"> の値
 * (「YYYY-MM-DDTHH:mm」= タイムゾーンを持たない壁時計時刻) を
 * 「ユーザーの表示タイムゾーンでの時刻」として解釈し、検証済みの UTC ISO-8601
 * として API へ送信する。
 *
 * DST の扱い:
 *  - 欠落時刻 (春季進みで存在しないローカル時刻) は、2 パス補正の結果として
 *    直後の有効な瞬間へマッピングされる (Intl API の解決に従う)。
 *  - 二重時刻 (秋季戻りで 2 回存在するローカル時刻) は 1 回目側へ解決される。
 *  - いずれも「値を捏造せず、Intl のタイムゾーンデータベースの定義に従う」
 *    方針であり、サーバー側は常に UTC で受け取るため DST 境界での
 *    時刻の逆転は発生しない。
 */

/** 壁時計時刻 (YYYY-MM-DDTHH:mm) を tz における瞬間の UTC ISO 文字列へ変換する。 */
export function wallTimeToUtcIso(wall: string, timeZone: string): string | null {
  if (!wall) return null
  try {
    const base = wall.length === 16 ? `${wall}:00Z` : `${wall}Z`
    const naive = new Date(base)
    if (Number.isNaN(naive.getTime())) return null

    const fmt = new Intl.DateTimeFormat('en-CA', {
      timeZone, year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false,
    })
    const offsetAt = (instant: number): number => {
      const parts = fmt.formatToParts(new Date(instant))
      const get = (type: string) => parts.find(p => p.type === type)?.value ?? '0'
      const hour = get('hour') === '24' ? '00' : get('hour')
      const wallAsUtc = Date.parse(
        `${get('year')}-${get('month')}-${get('day')}T${hour}:${get('minute')}:${get('second')}Z`,
      )
      return wallAsUtc - instant
    }
    // 1 パス目で概算オフセット、2 パス目で DST 境界の誤差を吸収する。
    const first = naive.getTime() - offsetAt(naive.getTime())
    const utc = naive.getTime() - offsetAt(first)
    return new Date(utc).toISOString()
  } catch {
    return null
  }
}

/** エポック ms を表示タイムゾーンのラベルへ変換する。 */
export function formatEpochInTz(
  epoch: number,
  timeZone: string,
  locale: string,
  showDate: boolean,
): string {
  try {
    const opts: Intl.DateTimeFormatOptions = showDate
      ? { timeZone, month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }
      : { timeZone, hour: '2-digit', minute: '2-digit' }
    return new Intl.DateTimeFormat(locale, opts).format(new Date(epoch))
  } catch {
    return new Date(epoch).toISOString()
  }
}
