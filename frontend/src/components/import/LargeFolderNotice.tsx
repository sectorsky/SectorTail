'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shown before a large folder is sent: how much it is, how long it may take, and ways that avoid the browser.
 * JA: 大きなフォルダを送る前の確認。量と時間の目安、ブラウザを通さない方法を示す。
 */
import { FolderUp, HardDrive } from 'lucide-react'
import ChoiceCard from '@/components/ui/ChoiceCard'
import { useI18n } from '@/contexts/I18nContext'
import type { FolderUploadState } from '@/lib/import/folderUpload'
import { formatBytes } from '@/lib/utils'
import { formatRemaining } from './importProgress'

const WIRED_BYTES_PER_SECOND = 90_000_000
const WIRELESS_BYTES_PER_SECOND = 25_000_000
/** EN: Counting, listing, and creating files takes time even when they are small. JA: 小さなファイルでも、一覧の登録や作成に時間がかかる。 */
const FILES_PER_SECOND = 5000
const LOCAL_HOSTS = ['localhost', '127.0.0.1', '[::1]']

interface Props {
  folder: FolderUploadState
  onStart: () => void
  onUseLocal: () => void
  onCancel: () => void
}

export default function LargeFolderNotice({ folder, onStart, onUseLocal, onCancel }: Props) {
  const { t } = useI18n()
  const sameDevice = LOCAL_HOSTS.includes(window.location.hostname)
  const free = folder.session?.storage?.free_bytes
  const expected = (bytesPerSecond: number) => formatRemaining(folder.bytes / bytesPerSecond + folder.files / FILES_PER_SECOND, t)
  const facts = [
    [t('import.fact_amount'), t('import.amount', { count: folder.files.toLocaleString(), size: formatBytes(folder.bytes) })],
    ...(free != null ? [[t('import.fact_free'), formatBytes(free)]] : []),
    ...(sameDevice ? [] : [[t('import.fact_time'), t('import.time_estimate', {
      wired: expected(WIRED_BYTES_PER_SECOND),
      wireless: expected(WIRELESS_BYTES_PER_SECOND),
    })]]),
  ]

  return (
    <div className="space-y-4">
      <p className="text-base font-bold text-gray-800 dark:text-white">{t('import.large_title', { name: folder.folderName })}</p>
      <dl className="surface-inset space-y-2 rounded-2xl p-4 text-sm">
        {facts.map(([label, value]) => (
          <div key={label} className="flex flex-wrap justify-between gap-x-4 gap-y-0.5">
            <dt className="font-medium text-gray-600 dark:text-gray-300">{label}</dt>
            <dd className="font-bold tabular-nums text-gray-800 dark:text-white">{value}</dd>
          </div>
        ))}
      </dl>
      <div className="grid gap-3">
        <ChoiceCard
          onSelect={onUseLocal}
          title={t(sameDevice ? 'import.large_same_device' : 'import.large_copy')}
          description={t(sameDevice ? 'import.large_same_device_desc' : 'import.large_copy_desc')}
          badge={sameDevice ? t('import.fastest') : undefined}
          icon={<HardDrive size={26} className="text-blue-600 dark:text-dream-neon-blue" />}
        />
        <ChoiceCard
          onSelect={onStart}
          title={t('import.large_send')}
          description={t('import.large_send_desc')}
          icon={<FolderUp size={26} className="text-blue-600 dark:text-dream-neon-blue" />}
        />
      </div>
      <button type="button" onClick={onCancel} className="btn-plain min-h-11 px-4 text-sm">{t('import.choose_again')}</button>
    </div>
  )
}
