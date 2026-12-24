// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

import type { Role } from '@/types'

/** EN: Text stored with the built-in roles when the database is created. JA: データベースの作成時に、標準のロールへ保存される説明。 */
const STORED_TEXT: Record<string, string> = {
  admin: '全権限を持つシステム管理者ロール (削除不可)',
  user: '一般ユーザー用のシステムロール (削除不可)',
}

/**
 * EN: Description of a role. The stored text of the built-in roles exists in one language only, so it is translated
 *     here unless someone has rewritten it.
 * JA: ロールの説明。標準のロールに保存されている説明は 1 つの言語だけなので、書き換えられていない限り、
 *     ここで表示言語に合わせる。
 */
export function roleDescription(role: Pick<Role, 'name' | 'description' | 'is_system_role'>, t: (key: string) => string): string {
  return role.is_system_role && STORED_TEXT[role.name] === role.description ? t(`roles.built_in_${role.name}`) : role.description
}
