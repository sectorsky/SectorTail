// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

import { translateKeySafe } from '@/lib/utils'

/**
 * EN: Name of a permission in the reader's language, or its description or key when there is no translation.
 * JA: 権限の名前を表示言語で返す。訳がない場合は、説明文か権限キーを使う。
 */
export function getPermissionLabel(key: string, description: string | undefined | null, t: (key: string) => string): string {
  return translateKeySafe(t, `perm_desc.${key}`, description || key)
}
