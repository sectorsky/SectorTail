// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Heading that separates settings saved together from tools that take effect at once.
 * JA: まとめて保存する設定と、その場で反映される操作を区切る見出し。
 */
export default function ServerSettingsSectionDivider({ title, subtitle }: { title: string; subtitle: string }) {
  return (
    <header className="space-y-1 border-t-2 border-pastel-blue/40 pt-6 dark:border-dream-border">
      <h2 className="text-lg font-extrabold text-gray-800 dark:text-white">{title}</h2>
      <p className="text-sm text-gray-600 dark:text-gray-300">{subtitle}</p>
    </header>
  )
}
