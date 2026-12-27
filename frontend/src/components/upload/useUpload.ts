// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Follows the state of one upload of this tab.
 * JA: このタブの、1 件のアップロードの状態を取得する。
 */
import { useSyncExternalStore } from 'react'
import type { UploadJob, UploadState } from '@/lib/upload/uploadJob'

export const useUpload = <S extends UploadState>(job: UploadJob<S>): S =>
  useSyncExternalStore(job.subscribe, job.getState, job.getIdleState)
