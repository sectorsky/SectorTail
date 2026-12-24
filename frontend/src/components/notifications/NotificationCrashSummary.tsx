// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Probable cause and suspected mods or plugins of a crash, shown inside its notification.
 * JA: クラッシュの推定原因と、関与が疑われる Mod・プラグインを通知の中に表示する。
 */
export default function NotificationCrashSummary({ rest, t }: { rest: Record<string, any>; t: (k: string, p?: any) => string }) {
  const suspects = Array.isArray(rest.suspects) ? rest.suspects.map(String) : []
  if (typeof rest.category !== 'string' && suspects.length === 0) return null
  return (
    <dl className="space-y-0.5 text-sm text-gray-700 dark:text-gray-200">
      {typeof rest.category === 'string' && (
        <div>
          <dt className="inline font-bold">{t('crash.probable_cause')}: </dt>
          <dd className="inline">{t(`crash.category.${rest.category}`)}</dd>
        </div>
      )}
      {suspects.length > 0 && (
        <div>
          <dt className="inline font-bold">{t('crash.suspects')}: </dt>
          <dd className="inline break-all">{suspects.join(', ')}</dd>
        </div>
      )}
    </dl>
  )
}
