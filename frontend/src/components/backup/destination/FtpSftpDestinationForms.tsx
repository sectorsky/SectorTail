'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: FTP, FTPS, SFTP, and SMB/CIFS destination forms with security and mode tooltips.
 * JA: FTP / FTPS / SFTP / SMB・CIFS 保存先フォーム群（モード・TLS・ホスト鍵検証ツールチップ付き）。
 */

import { Lock } from 'lucide-react'

import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'

import {
  DestinationAuthFooter,
  Field,
  type FormProps,
  INPUT,
  RootPathField,
} from './DestinationFormPrimitives'

function FtpCommonFields(props: FormProps & { tls?: boolean }) {
  const { credentials, onCredentialsChange, tls } = props
  const { t } = useI18n()
  return (
    <div className="grid gap-3 md:grid-cols-2">
      <Field label={t('ftp.form.host')}>
        <input value={credentials.host || ''} onChange={(ev) => onCredentialsChange({ host: ev.target.value })} className={INPUT} placeholder={t('ftp.form.hostPlaceholder')} />
      </Field>
      <Field label={t('ftp.form.port')} hint={tls ? t('ftp.form.portHintTls') : t('ftp.form.portHintPlain')}>
        <input type="number" value={credentials.port ?? 21} onChange={(ev) => onCredentialsChange({ port: Number(ev.target.value) })} className={INPUT} />
      </Field>
      <Field label={t('ftp.form.username')}>
        <input value={credentials.username || ''} onChange={(ev) => onCredentialsChange({ username: ev.target.value })} className={INPUT} placeholder={t('ftp.form.usernamePlaceholder')} />
      </Field>
      <Field label={t('ftp.form.password')}>
        <input type="password" value={credentials.password || ''} onChange={(ev) => onCredentialsChange({ password: ev.target.value })} className={INPUT} placeholder={t('ftp.form.passwordPlaceholder')} />
      </Field>
      <label className="flex items-center gap-2 text-sm font-bold text-gray-700 md:col-span-2 dark:text-gray-100">
        <input type="checkbox" checked={credentials.active_mode === true} onChange={(ev) => onCredentialsChange({ active_mode: ev.target.checked })} className="h-5 w-5 shrink-0 accent-pink-500" />
        <span>{t('ftp.form.activeMode')}</span>
        <Tooltip text={t('ftp.tip_active_mode')} />
      </label>
    </div>
  )
}

export function FtpForm(props: FormProps) {
  const { credentials, authState, authHint } = props
  const { t } = useI18n()
  const browseDisabled = !credentials.host
  return (
    <div className="space-y-3">
      <p className="rounded-2xl bg-amber-100 px-4 py-3 text-sm font-bold text-amber-800 dark:bg-amber-500/10 dark:text-amber-200">
        <Lock size={15} className="mr-1 inline" />
        {t('ftp.form.insecureNote')}
      </p>
      <FtpCommonFields {...props} />
      <RootPathField {...props} storageType="ftp" placeholder={t('ftp.form.rootPlaceholder')} browseDisabled={browseDisabled} browseDisabledReason={browseDisabled ? t('ftp.help.hostRequired') : undefined} />
      <DestinationAuthFooter state={authState} hint={authHint} />
    </div>
  )
}

export function FtpsForm(props: FormProps) {
  const { credentials, onCredentialsChange, authState, authHint } = props
  const { t } = useI18n()
  const browseDisabled = !credentials.host
  return (
    <div className="space-y-3">
      <FtpCommonFields {...props} tls />
      <div className="grid gap-3 md:grid-cols-2">
        <label className="flex items-center gap-2 text-sm font-bold text-gray-700 dark:text-gray-100">
          <input type="checkbox" checked={credentials.implicit_tls === true} onChange={(ev) => onCredentialsChange({ implicit_tls: ev.target.checked })} className="h-5 w-5 shrink-0 accent-pink-500" />
          <span>{t('ftp.form.implicitTls')}</span>
          <Tooltip text={t('ftp.tip_implicit_tls')} />
        </label>
        <label className="flex items-center gap-2 text-sm font-bold text-gray-700 dark:text-gray-100">
          <input type="checkbox" checked={credentials.tls_verify !== false} onChange={(ev) => onCredentialsChange({ tls_verify: ev.target.checked })} className="h-5 w-5 shrink-0 accent-pink-500" />
          <span>{t('ftp.form.tlsVerify')}</span>
          <Tooltip variant="warning" text={t('ftp.tip_tls_verify')} />
        </label>
      </div>
      <RootPathField {...props} storageType="ftps" placeholder={t('ftp.form.rootPlaceholder')} browseDisabled={browseDisabled} browseDisabledReason={browseDisabled ? t('ftp.help.hostRequired') : undefined} />
      <DestinationAuthFooter state={authState} hint={authHint} />
    </div>
  )
}

export function SftpForm(props: FormProps) {
  const { credentials, onCredentialsChange, authState, authHint } = props
  const { t } = useI18n()
  const authMethod = credentials.auth_method || (credentials.private_key ? 'key' : 'password')
  const browseDisabled = !credentials.host || !credentials.username
  return (
    <div className="space-y-3">
      <div className="grid gap-3 md:grid-cols-2">
        <Field label={t('ftp.form.host')}>
          <input value={credentials.host || ''} onChange={(ev) => onCredentialsChange({ host: ev.target.value })} className={INPUT} placeholder="sftp.example.com" />
        </Field>
        <Field label={t('ftp.form.port')} hint={t('ftp.form.portHintSftp')}>
          <input type="number" value={credentials.port ?? 22} onChange={(ev) => onCredentialsChange({ port: Number(ev.target.value) })} className={INPUT} />
        </Field>
        <Field label={t('ftp.form.username')}>
          <input value={credentials.username || ''} onChange={(ev) => onCredentialsChange({ username: ev.target.value })} className={INPUT} placeholder={t('ftp.form.usernamePlaceholder')} />
        </Field>
        <Field label={t('sftp.form.authMethod')}>
          <select value={authMethod} onChange={(ev) => onCredentialsChange({ auth_method: ev.target.value })} className={INPUT}>
            <option value="password">{t('sftp.form.authPassword')}</option>
            <option value="key">{t('sftp.form.authKey')}</option>
          </select>
        </Field>
      </div>
      {authMethod === 'password' ? (
        <Field label={t('ftp.form.password')}>
          <input type="password" value={credentials.password || ''} onChange={(ev) => onCredentialsChange({ password: ev.target.value })} className={INPUT} placeholder={t('ftp.form.passwordPlaceholder')} />
        </Field>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          <Field label={t('sftp.form.privateKey')} hint={t('sftp.form.privateKeyHint')}>
            <textarea value={credentials.private_key || ''} onChange={(ev) => onCredentialsChange({ private_key: ev.target.value })} className={`${INPUT} h-28 tabular-nums`} placeholder={t('sftp.form.privateKeyPlaceholder')} />
          </Field>
          <div className="space-y-3">
            <Field label={t('sftp.form.passphrase')}>
              <input type="password" value={credentials.passphrase || ''} onChange={(ev) => onCredentialsChange({ passphrase: ev.target.value })} className={INPUT} placeholder={t('sftp.form.passphrasePlaceholder')} />
            </Field>
            <input type="file" accept=".pem,.key,.ppk,.txt" onChange={(ev) => { const file = ev.target.files?.[0]; if (!file) return; file.text().then((txt) => onCredentialsChange({ private_key: txt })) }} className="text-xs" />
          </div>
        </div>
      )}
      <div className="grid gap-3 md:grid-cols-2">
        <label className="flex items-center gap-2 text-sm font-bold text-gray-700 dark:text-gray-100">
          <input type="checkbox" checked={credentials.strict_host_key === true} onChange={(ev) => onCredentialsChange({ strict_host_key: ev.target.checked })} className="h-5 w-5 shrink-0 accent-pink-500" />
          <span>{t('sftp.form.strictHostKey')}</span>
          <Tooltip text={t('sftp.tip_strict_host_key')} />
        </label>
        <Field label={t('sftp.form.hostKey')} hint={t('sftp.form.hostKeyHint')} tooltip={t('sftp.tip_host_key')}>
          <input value={credentials.host_key || ''} onChange={(ev) => onCredentialsChange({ host_key: ev.target.value })} className={INPUT} placeholder={t('sftp.form.hostKeyPlaceholder')} />
        </Field>
      </div>
      <RootPathField {...props} storageType="sftp" placeholder={t('sftp.form.rootPlaceholder')} browseDisabled={browseDisabled} browseDisabledReason={browseDisabled ? t('ftp.help.hostRequired') : undefined} />
      <DestinationAuthFooter state={authState} hint={authHint} />
    </div>
  )
}

export function SmbForm(props: FormProps) {
  const { credentials, onCredentialsChange, authState, authHint } = props
  const { t } = useI18n()
  const browseDisabled = !(credentials.server && credentials.share)
  return (
    <div className="space-y-3">
      <div className="grid gap-3 md:grid-cols-2">
        <Field label={t('smb.form.server')}>
          <input value={credentials.server || ''} onChange={(ev) => onCredentialsChange({ server: ev.target.value })} className={INPUT} placeholder={t('smb.form.serverPlaceholder')} />
        </Field>
        <Field label={t('smb.form.share')}>
          <input value={credentials.share || ''} onChange={(ev) => onCredentialsChange({ share: ev.target.value })} className={INPUT} placeholder={t('smb.form.sharePlaceholder')} />
        </Field>
        <Field label={t('ftp.form.username')}>
          <input value={credentials.username || ''} onChange={(ev) => onCredentialsChange({ username: ev.target.value })} className={INPUT} placeholder={t('smb.form.usernamePlaceholder')} />
        </Field>
        <Field label={t('ftp.form.password')}>
          <input type="password" value={credentials.password || ''} onChange={(ev) => onCredentialsChange({ password: ev.target.value })} className={INPUT} placeholder={t('ftp.form.passwordPlaceholder')} />
        </Field>
        <Field label={t('ftp.form.port')} hint={t('ftp.form.portHintSmb')}>
          <input type="number" value={credentials.port ?? 445} onChange={(ev) => onCredentialsChange({ port: Number(ev.target.value) })} className={INPUT} />
        </Field>
      </div>
      <RootPathField {...props} storageType="smb" placeholder={t('smb.form.rootPlaceholder')} browseDisabled={browseDisabled} browseDisabledReason={browseDisabled ? t('smb.help.serverRequired') : undefined} />
      <DestinationAuthFooter state={authState} hint={authHint} />
    </div>
  )
}
