'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Folder chooser for the server that receives the files. The folder on display is the destination.
 * JA: 送り先サーバーのフォルダを選ぶ部品。表示中のフォルダが送り先になる。
 */
import { useCallback, useEffect, useState } from 'react'
import { ChevronRight, Folder } from 'lucide-react'
import toast from 'react-hot-toast'
import FileBreadcrumbs from '@/components/files/FileBreadcrumbs'
import LoadingSpinner from '@/components/LoadingSpinner'
import { fileApi } from '@/lib/api'
import type { FileItem } from '@/types'

interface Props {
  serverId: string
  serverName: string
  path: string
  onChange: (path: string) => void
  t: (key: string, params?: Record<string, string | number>) => string
}

export default function FolderPicker({ serverId, serverName, path, onChange, t }: Props) {
  const [folders, setFolders] = useState<FileItem[] | null>(null)

  const open = useCallback(async (target: string) => {
    setFolders(null)
    try {
      const { data } = await fileApi.list(serverId, target)
      setFolders((data.items ?? []).filter((item: FileItem) => item.is_dir))
      onChange(target)
    } catch {
      setFolders([])
      toast.error(t('files.list_error'))
    }
  }, [onChange, serverId, t])

  useEffect(() => { void open('') }, [open])

  return (
    <div className="rounded-3xl bg-pastel-blue/15 p-3 dark:bg-dream-bg/60">
      <FileBreadcrumbs serverName={serverName} currentPath={path} label={t('transfer.dest_dir_label')} onNavigate={(target) => void open(target)} />
      <div className="custom-scrollbar mt-1 max-h-56 overflow-y-auto">
        {folders === null ? <LoadingSpinner className="py-8" /> : folders.length === 0 ? (
          <p className="px-2 py-6 text-center text-sm font-semibold text-gray-600 dark:text-gray-300">{t('transfer.dest_empty_dir')}</p>
        ) : (
          <ul className="space-y-1">
            {folders.map((folder) => (
              <li key={folder.path}>
                <button type="button" onClick={() => void open(folder.path)} className="flex min-h-11 w-full items-center gap-2.5 rounded-xl px-3 text-left text-sm font-bold text-gray-800 hover:bg-white/80 dark:text-gray-100 dark:hover:bg-dream-border/50">
                  <Folder size={18} aria-hidden="true" className="shrink-0 text-amber-500" />
                  <span className="min-w-0 flex-1 break-all">{folder.name}</span>
                  <ChevronRight size={16} aria-hidden="true" className="shrink-0 text-gray-500 dark:text-gray-300" />
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
