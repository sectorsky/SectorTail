'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Users, roles, permissions, and servers to choose from. Lists the reader may not see stay empty.
 * JA: 選択肢として使う、ユーザー・ロール・権限・サーバーの一覧。閲覧権限のないものは空のままにする。
 */
import { useEffect, useState } from 'react'
import type { ServerOption } from '@/components/rbac/grantTypes'
import { roleApi, serverApi, userApi } from '@/lib/api'
import type { Permission, Role, User } from '@/types'

interface AccessMaster {
  users: User[]
  roles: Role[]
  permissions: Permission[]
  servers: ServerOption[]
}

export function useAccessMaster(): AccessMaster {
  const [master, setMaster] = useState<AccessMaster>({ users: [], roles: [], permissions: [], servers: [] })
  useEffect(() => {
    let active = true
    void Promise.allSettled([userApi.list(), roleApi.list(), roleApi.permissions(), serverApi.list()]).then((results) => {
      const [users, roles, permissions, servers] = results.map((result) => (result.status === 'fulfilled' ? result.value.data : []))
      if (active) setMaster({ users, roles, permissions, servers })
    })
    return () => { active = false }
  }, [])
  return master
}
