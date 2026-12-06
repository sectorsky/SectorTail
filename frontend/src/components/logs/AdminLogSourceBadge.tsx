'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Source service badge and resolver identifying whether a log file originates from sectortail-backend, sectortail-frontend, browsers, or Minecraft servers.
 * JA: ログファイルが sectortail-backend、sectortail-frontend、ブラウザ、Minecraft サーバーのどれに由来するかを識別・描画するバッジコンポーネント。
 */

import { Archive, Cpu, Globe, Monitor, Server } from 'lucide-react'

import { cn, translateKeySafe } from '@/lib/utils'

export type AdminLogSourceKind = 'backend' | 'frontend' | 'browser' | 'minecraft' | 'archive'

const ARCHIVE_SUBDIR_RE = /^archive\/\d{4}-\d{2}\/([a-z]+)_\d{4}-\d{2}-\d{2}\.zip$/i

const SOURCE_STYLE: Record<AdminLogSourceKind, string> = {
  backend: 'bg-pastel-blue/25 text-blue-700 dark:bg-dream-neon-blue/15 dark:text-dream-neon-blue',
  frontend: 'bg-pastel-purple/30 text-purple-700 dark:bg-dream-neon-purple/15 dark:text-dream-neon-purple',
  browser: 'bg-pastel-green/35 text-emerald-700 dark:bg-dream-neon-green/15 dark:text-dream-neon-green',
  minecraft: 'bg-pastel-yellow/50 text-amber-800 dark:bg-dream-neon-yellow/15 dark:text-dream-neon-yellow',
  archive: 'bg-pastel-pink/25 text-pink-700 dark:bg-dream-neon-pink/20 dark:text-dream-neon-pink',
}

const SOURCE_FALLBACK: Record<AdminLogSourceKind, string> = {
  backend: 'sectortail-backend',
  frontend: 'sectortail-frontend',
  browser: 'Browser UI',
  minecraft: 'Minecraft Server',
  archive: 'Archive',
}

/**
 * EN: Determine the originating service or process kind and i18n label key from log category and relative path.
 * JA: ログカテゴリと相対ファイル名から出力元サービス種別および翻訳キーを判定する。
 */
export function resolveAdminLogSource(
  category: string,
  filename?: string,
): { kind: AdminLogSourceKind; labelKey: string } {
  let effective = category
  if (category === 'archive' && filename) {
    const match = ARCHIVE_SUBDIR_RE.exec(filename)
    if (match?.[1]) {
      effective = match[1].toLowerCase()
    }
  }

  if (effective === 'app' || effective === 'tasks' || effective === 'audit') {
    return { kind: 'backend', labelKey: 'admin_logs.source_backend' }
  }
  if (effective === 'server') {
    return { kind: 'frontend', labelKey: 'admin_logs.source_frontend' }
  }
  if (effective === 'client') {
    return { kind: 'browser', labelKey: 'admin_logs.source_browser' }
  }
  if (effective === 'instances') {
    return { kind: 'minecraft', labelKey: 'admin_logs.source_minecraft' }
  }
  return { kind: 'archive', labelKey: 'admin_logs.source_archive' }
}

interface AdminLogSourceBadgeProps {
  category: string
  filename?: string
  t: (key: string, params?: Record<string, string | number>) => string
  className?: string
}

/**
 * EN: Compact rounded pill badge displaying the originating service/process for a log item.
 * JA: ログ項目の出力元サービス／プロセスを示すコンパクトな角丸バッジ。
 */
export default function AdminLogSourceBadge({
  category,
  filename,
  t,
  className,
}: AdminLogSourceBadgeProps) {
  const { kind, labelKey } = resolveAdminLogSource(category, filename)
  const label = translateKeySafe(t, labelKey, SOURCE_FALLBACK[kind])
  const Icon =
    kind === 'backend'
      ? Cpu
      : kind === 'frontend'
        ? Monitor
        : kind === 'browser'
          ? Globe
          : kind === 'minecraft'
            ? Server
            : Archive

  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-lg px-1.5 py-0.5 text-[10px] font-bold',
        SOURCE_STYLE[kind],
        className,
      )}
    >
      <Icon size={10} className="shrink-0" />
      <span>{label}</span>
    </span>
  )
}
