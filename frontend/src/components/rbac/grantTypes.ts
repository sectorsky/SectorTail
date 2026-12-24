// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shapes shared by the individual permissions of users and groups.
 * JA: ユーザーとグループの「個別の権限」で共通に使うデータの形。
 */
export interface GrantDraft {
  permission_key: string
  effect: 'allow' | 'deny'
  server_id: string | null
  expires_at: string | null
  reason: string
}

/** EN: Added on screen but not saved yet. JA: 画面で追加したが、まだ保存していないもの。 */
export interface PendingGrant extends GrantDraft {
  tempId: string
}

export interface SavedGrant {
  id: string
  permission_key: string
  effect: 'allow' | 'deny'
  server_id?: string | null
  server_name?: string | null
  expires_at?: string | null
  is_active: boolean
}

export interface ServerOption {
  id: string
  name: string
  display_name?: string
}
