'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Address a friend types in. Bedrock clients ask for the address and port in separate boxes, so they are shown
 *     separately there.
 * JA: 友達が入力する接続先。統合版ではアドレスとポートを別々の欄に入力するため、分けて表示する。
 */
import CopyAddress from '@/components/ui/CopyAddress'
import { useI18n } from '@/contexts/I18nContext'
import { getConnectionAddress } from '@/lib/serverDetailFormat'

export default function InviteAddressRow({ host, port, bedrock }: { host: string; port: number | null; bedrock: boolean }) {
  const { t } = useI18n()
  if (!bedrock || port === null) {
    return <CopyAddress label={t('invite.address')} address={port === null ? host : getConnectionAddress(port, host, bedrock)} />
  }
  return (
    <div className="space-y-2.5">
      <CopyAddress label={t('invite.address')} address={host} />
      <CopyAddress label={t('invite.port')} address={String(port)} />
    </div>
  )
}
