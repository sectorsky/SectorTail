'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: QR code for an authenticator app, with the key to type in when the code cannot be scanned.
 * JA: 認証アプリで読み取る QR コードと、読み取れないときに入力するキー。
 */
import QrCode from '@/components/security/QrCode'
import AdvancedSection from '@/components/ui/AdvancedSection'
import CopyField from '@/components/ui/CopyField'
import { useI18n } from '@/contexts/I18nContext'

export default function MfaQrSecretBox({ uri, secret }: { uri: string; secret: string }) {
  const { t } = useI18n()
  return (
    <div className="space-y-4">
      <div className="mx-auto w-fit rounded-2xl border-2 border-pastel-blue/40 bg-white p-3">
        <QrCode value={uri} size={188} />
      </div>
      <CopyField label={t('mfa.setup_secret_label')} value={secret} hint={t('mfa.save_hint')} />
      <AdvancedSection title={t('mfa.show_otpauth_uri')} contents={[]}>
        <CopyField label={t('mfa.setup_uri_label')} value={uri} />
      </AdvancedSection>
    </div>
  )
}
