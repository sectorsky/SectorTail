// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Works out which part of SectorTail wrote a log file, also for daily logs inside a monthly archive.
 * JA: ログファイルを書いたのが SectorTail のどの部分かを調べる。月ごとのアーカイブに入った日別ログにも対応する。
 */
export type AdminLogSource = 'backend' | 'frontend' | 'browser' | 'minecraft' | 'archive'

const ARCHIVED_FILE = /^archive\/\d{4}-\d{2}\/([a-z]+)_\d{4}-\d{2}-\d{2}\.zip$/i
const SOURCES: Record<string, AdminLogSource> = { app: 'backend', tasks: 'backend', audit: 'backend', server: 'frontend', client: 'browser', instances: 'minecraft' }

export function resolveAdminLogSource(category: string, filename = ''): AdminLogSource {
  const archived = category === 'archive' ? ARCHIVED_FILE.exec(filename)?.[1]?.toLowerCase() : undefined
  return SOURCES[archived ?? category] ?? 'archive'
}
