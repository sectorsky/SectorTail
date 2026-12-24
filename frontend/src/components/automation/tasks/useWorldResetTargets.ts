'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Loads the worlds a reset action can select and aligns its settings with the server's edition.
 * JA: リセットのアクションで選べるワールドを取得し、設定をサーバーのエディションに合わせるフック。
 */

import { useEffect, useRef, useState } from 'react'

import { serverApi } from '@/lib/api'
import type { WorldResetTarget } from '@/types'

export interface WorldResetTargetsState {
  status: 'no_server' | 'loading' | 'ready' | 'error'
  isBedrock: boolean
  targets: WorldResetTarget[]
  /** EN: Translatable reason why the worlds are unclear. / JA: ワールドを判別できない理由（翻訳キー）。 */
  problem: string
}

const IDLE: WorldResetTargetsState = { status: 'no_server', isBedrock: false, targets: [], problem: '' }

export function useWorldResetTargets(
  serverId: string | null | undefined,
  params: Record<string, unknown>,
  onReplaceParams: (next: Record<string, unknown>) => void,
): WorldResetTargetsState {
  const [state, setState] = useState<WorldResetTargetsState>(IDLE)

  useEffect(() => {
    if (!serverId) {
      setState(IDLE)
      return
    }
    let active = true
    setState({ ...IDLE, status: 'loading' })
    serverApi
      .listWorldResetTargets(serverId)
      .then(({ data }) => {
        if (active) setState({ status: 'ready', isBedrock: data.is_bedrock, targets: data.targets, problem: data.error })
      })
      .catch(() => { if (active) setState({ ...IDLE, status: 'error' }) })
    return () => { active = false }
  }, [serverId])

  // EN: Bedrock keeps every dimension and player in one database, so the only valid values are filled in.
  // JA: 統合版は全次元とプレイヤーデータを 1 つの DB に保存するため、選べる唯一の値を自動で設定する。
  const latest = useRef({ params, onReplaceParams })
  useEffect(() => { latest.current = { params, onReplaceParams } })
  useEffect(() => {
    if (!state.isBedrock) return
    const { params: current, onReplaceParams: replace } = latest.current
    replace({ ...current, targets: ['overworld'], keep_player_data: false })
  }, [state.isBedrock])

  return state
}
