'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: WebDAV storage destination form supporting Nextcloud, ownCloud, Synology NAS, and generic WebDAV endpoints.
 * JA: Nextcloud / ownCloud / Synology NAS および汎用 WebDAV サーバー接続を設定する保存先フォームコンポーネント。
 */

import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import { SECRET_MASK } from '@/lib/authState'
import {
  DestinationAuthFooter,
  Field,
  type FormProps,
  INPUT,
  RootPathField,
} from './DestinationFormPrimitives'

const WEBDAV_PRESETS = [
  { id: 'nextcloud', label: 'Nextcloud', url: 'https://cloud.example.com/remote.php/dav/files/username' },
  { id: 'owncloud', label: 'ownCloud', url: 'https://owncloud.example.com/remote.php/dav/files/username' },
  { id: 'synology', label: 'Synology NAS', url: 'https://nas.local:5006/' },
] as const

export default function WebDavForm(props: FormProps) {
  const { credentials, onCredentialsChange, authState, authHint } = props
  const { t } = useI18n()
  const savedHint = t('googleDrive.help.savedSecretPlaceholder')

  return (
    <div className="grid gap-3 md:grid-cols-2">
      <div className="md:col-span-2 flex flex-wrap items-center gap-1.5">
        <span className="text-[11px] font-bold text-gray-500 dark:text-gray-400">{t('webdav.preset_label')}</span>
        {WEBDAV_PRESETS.map((preset) => (
          <button
            key={preset.id}
            type="button"
            onClick={() => onCredentialsChange({ url: preset.url })}
            className="rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 text-[11px] font-bold text-gray-700 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200"
          >
            {preset.label}
          </button>
        ))}
      </div>
      <div className="md:col-span-2">
        <Field label={t('webdav.form.url')}>
          <input
            value={credentials.url || ''}
            onChange={(ev) => onCredentialsChange({ url: ev.target.value })}
            className={INPUT}
            placeholder="https://cloud.example.com/remote.php/dav/files/username"
          />
        </Field>
      </div>
      <Field label={t('webdav.form.username')}>
        <input
          value={credentials.username || ''}
          onChange={(ev) => onCredentialsChange({ username: ev.target.value })}
          className={INPUT}
          placeholder="username"
        />
      </Field>
      <Field
        label={t('webdav.form.password')}
        hint={credentials.password === SECRET_MASK ? savedHint : undefined}
      >
        <input
          type="password"
          value={credentials.password || ''}
          onChange={(ev) => onCredentialsChange({ password: ev.target.value })}
          className={INPUT}
          placeholder="••••••••"
        />
      </Field>
      <div className="md:col-span-2">
        <label className="flex cursor-pointer items-center gap-2 text-xs font-bold text-gray-700 dark:text-gray-200">
          <input
            type="checkbox"
            checked={credentials.verify_ssl !== false}
            onChange={(e) => onCredentialsChange({ verify_ssl: e.target.checked })}
            className="h-4 w-4 rounded accent-pink-500"
          />
          <span>{t('webdav.form.verify_ssl')}</span>
          <Tooltip variant="warning" text={t('webdav.tip_verify_ssl')} />
        </label>
      </div>
      <div className="md:col-span-2">
        <RootPathField
          {...props}
          storageType="webdav"
          placeholder="/MinecraftBackups"
          browseDisabled={!credentials.url || !credentials.username}
          browseDisabledReason={
            !credentials.url || !credentials.username ? t('webdav.help.credentialsRequired') : undefined
          }
        />
      </div>
      <div className="md:col-span-2">
        <DestinationAuthFooter state={authState} hint={authHint} />
      </div>
    </div>
  )
}
