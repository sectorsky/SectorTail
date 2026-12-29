'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unified backup storage destination dispatcher and re-export facade preserving backward compatibility.
 * JA: バックアップ保存先プロトコル別フォームのディスパッチャーおよび互換再エクスポート窓口。
 */

import { Server } from 'lucide-react'

import WebDavForm from '@/components/backup/destination/WebDavForm'
import { useI18n } from '@/contexts/I18nContext'
import { translateKeySafe } from '@/lib/utils'
import type { BackupStorageType } from '@/types'

import { DropboxForm, GoogleDriveForm, OneDriveForm } from './CloudOAuthDestinationForms'
import {
  DestinationAuthFooter,
  Field,
  type FormProps,
  INPUT,
  LocalForm,
  RootPathField,
  S3Form,
} from './DestinationFormPrimitives'
import { FtpForm, FtpsForm, SftpForm, SmbForm } from './FtpSftpDestinationForms'

export {
  DestinationAuthFooter,
  DropboxForm,
  Field,
  type FormProps,
  FtpForm,
  FtpsForm,
  GoogleDriveForm,
  INPUT,
  LocalForm,
  OneDriveForm,
  RootPathField,
  S3Form,
  SftpForm,
  SmbForm,
}

export function DestinationForm({ type, ...rest }: FormProps & { type: BackupStorageType }) {
  switch (type) {
    case 'local':
      return <LocalForm {...rest} />
    case 's3':
      return <S3Form {...rest} />
    case 'google_drive':
      return <GoogleDriveForm {...rest} />
    case 'onedrive':
      return <OneDriveForm {...rest} />
    case 'dropbox':
      return <DropboxForm {...rest} />
    case 'ftp':
      return <FtpForm {...rest} />
    case 'ftps':
      return <FtpsForm {...rest} />
    case 'sftp':
      return <SftpForm {...rest} />
    case 'smb':
    case 'cifs':
      return <SmbForm {...rest} />
    case 'webdav':
      return <WebDavForm {...rest} />
    default:
      return (
        <div className="rounded-2xl bg-red-50 px-4 py-3 text-sm font-bold text-red-600 dark:bg-red-500/10">
          <Server size={14} className="mr-1 inline" />
          Unknown destination type: {type}
        </div>
      )
  }
}

export const STORAGE_TYPE_LABELS: Record<string, string> = {
  local: 'Local Disk',
  google_drive: 'Google Drive',
  s3: 'Amazon S3 / S3 互換',
  onedrive: 'OneDrive',
  dropbox: 'Dropbox',
  ftp: 'FTP',
  ftps: 'FTPS',
  sftp: 'SFTP',
  smb: 'SMB / CIFS',
  cifs: 'SMB / CIFS',
  webdav: 'WebDAV',
}

export function useStorageTypeLabel() {
  const { t } = useI18n()
  return (type: BackupStorageType): string =>
    translateKeySafe(t, `backup.destination.typeLabels.${type}`, STORAGE_TYPE_LABELS[type] || type)
}

export const ALL_STORAGE_TYPES: BackupStorageType[] = [
  'google_drive',
  's3',
  'onedrive',
  'dropbox',
  'ftp',
  'ftps',
  'sftp',
  'smb',
  'webdav',
  'local',
]
