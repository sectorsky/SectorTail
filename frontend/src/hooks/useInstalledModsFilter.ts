'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook filtering and categorizing installed mods and plugins by type and status.
 * JA: インストール済みModおよびプラグインを種別やステータスでフィルタリング・分類するカスタムフック。
 */

import { useState, useMemo } from 'react'
import { InstalledMod, UpdateInfo } from '@/types/mods'
import { ModStatusFilter, ModSortOption } from '@/components/server/InstalledModFilterBar'

export function useInstalledModsFilter(
  mods: InstalledMod[],
  updates: Record<string, UpdateInfo>,
  selectedMods: Set<string>,
  toggleSelection: (filename: string) => void
) {
  const [searchQuery, setSearchQuery] = useState('')
  const [statusFilter, setStatusFilter] = useState<ModStatusFilter>('all')
  const [sortBy, setSortBy] = useState<ModSortOption>('name_asc')

  const filteredMods = useMemo(() => {
    let result = [...mods]

    // 検索語句フィルタ
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase().trim()
      result = result.filter(
        (m) =>
          m.filename.toLowerCase().includes(q) ||
          (m.name && m.name.toLowerCase().includes(q)) ||
          (m.authors && m.authors.some((a: string) => a.toLowerCase().includes(q)))
      )
    }

    // ステータスフィルタ
    if (statusFilter === 'enabled') {
      result = result.filter((m) => m.status === 'enabled')
    } else if (statusFilter === 'disabled') {
      result = result.filter((m) => m.status === 'disabled')
    } else if (statusFilter === 'updates') {
      result = result.filter((m) => updates[m.filename]?.status === 'update_available')
    }

    // ソート
    result.sort((a, b) => {
      const nameA = a.name || a.filename
      const nameB = b.name || b.filename
      if (sortBy === 'name_asc') return nameA.localeCompare(nameB)
      if (sortBy === 'name_desc') return nameB.localeCompare(nameA)
      if (sortBy === 'size_desc') return (b.size || 0) - (a.size || 0)
      if (sortBy === 'size_asc') return (a.size || 0) - (b.size || 0)
      return 0
    })

    return result
  }, [mods, searchQuery, statusFilter, sortBy, updates])

  const allFilteredSelected =
    filteredMods.length > 0 && filteredMods.every((m) => selectedMods.has(m.filename))

  const handleToggleAll = () => {
    if (allFilteredSelected) {
      filteredMods.forEach((m) => {
        if (selectedMods.has(m.filename)) toggleSelection(m.filename)
      })
    } else {
      filteredMods.forEach((m) => {
        if (!selectedMods.has(m.filename)) toggleSelection(m.filename)
      })
    }
  }

  return {
    searchQuery,
    setSearchQuery,
    statusFilter,
    setStatusFilter,
    sortBy,
    setSortBy,
    filteredMods,
    allFilteredSelected,
    handleToggleAll,
  }
}
