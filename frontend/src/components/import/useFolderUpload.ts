// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Follows the folder upload of this tab.
 * JA: このタブのフォルダのアップロードの状態を取得する。
 */
import { useSyncExternalStore } from 'react'
import { getFolderUpload, getIdleFolderUpload, subscribeFolderUpload } from '@/lib/import/folderUpload'

export const useFolderUpload = () => useSyncExternalStore(subscribeFolderUpload, getFolderUpload, getIdleFolderUpload)
