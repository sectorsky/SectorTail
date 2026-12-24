'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shows what the reader, or another user, can do once roles, groups, and individual permissions are combined.
 * JA: ロール・グループ・個別の権限をすべて合わせた結果、自分またはほかのユーザーに何ができるかを表示する。
 */
import { useEffect, useState } from 'react'
import toast from 'react-hot-toast'
import LoadingSpinner from '@/components/LoadingSpinner'
import PermissionResultList, { type PermissionResult } from '@/components/rbac/PermissionResultList'
import Dialog from '@/components/ui/Dialog'
import { useI18n } from '@/contexts/I18nContext'
import { userApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import type { EffectivePermission } from '@/types'

export type EffectivePermissionsTarget = { mode: 'self' } | { mode: 'user'; userId: string; username: string }

export default function EffectivePermissionsModal({ target, onClose }: { target: EffectivePermissionsTarget | null; onClose: () => void }) {
  const { t } = useI18n()
  const [results, setResults] = useState<PermissionResult[] | null>(null)

  useEffect(() => {
    if (!target) return
    let active = true
    setResults(null)
    const request = target.mode === 'self' ? userApi.myEffectivePermissions() : userApi.effectivePermissions(target.userId)
    request
      .then(({ data }) => {
        const found: EffectivePermission[] = Array.isArray(data?.permissions) ? data.permissions : []
        if (active) setResults(found.map((item) => ({ ...item, serverCount: item.is_server_scoped ? item.grant?.allow_server_ids?.length : undefined })))
      })
      .catch((err) => {
        if (!active) return
        setResults([])
        toast.error(extractErrorMessage(err, t('common.error'), t))
      })
    return () => { active = false }
  }, [target, t])

  return (
    <Dialog
      open={target !== null}
      onClose={onClose}
      fill
      title={target?.mode === 'user' ? t('security.effective_permissions_user_title', { user: target.username }) : t('security.effective_permissions_self_title')}
      description={t('security.effective_permissions_desc')}
    >
      {results ? <PermissionResultList results={results} className="flex-1" /> : <LoadingSpinner className="py-12" />}
    </Dialog>
  )
}
