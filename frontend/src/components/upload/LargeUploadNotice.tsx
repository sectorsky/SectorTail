'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shown before a large upload starts: how much it is, how long it may take, and ways that avoid the browser.
 * JA: 大きなアップロードを始める前の確認。量と時間の目安、ブラウザを通さない方法を示す。
 */
import type { ReactNode } from 'react'
import { FolderUp } from 'lucide-react'
import ChoiceCard from '@/components/ui/ChoiceCard'
import { useI18n } from '@/contexts/I18nContext'
import type { UploadState } from '@/lib/upload/uploadJob'
import { formatBytes } from '@/lib/utils'
import { formatRemaining } from './uploadProgress'

const WIRED_BYTES_PER_SECOND = 90_000_000
const WIRELESS_BYTES_PER_SECOND = 25_000_000
/** EN: Counting, listing, and creating files takes time even when they are small. JA: 小さなファイルでも、一覧の登録や作成に時間がかかる。 */
const FILES_PER_SECOND = 5000
const LOCAL_HOSTS = ['localhost', '127.0.0.1', '[::1]']

/** EN: Whether SectorTail runs on the device that shows this page. JA: この画面を表示している端末で SectorTail が動いているかどうか。 */
export const isSameDevice = () => LOCAL_HOSTS.includes(window.location.hostname)

interface Props {
  state: UploadState
  title: string
  /** EN: Ways that avoid the browser. JA: ブラウザを通さない方法。 */
  alternative: ReactNode
  onStart: () => void
  onCancel: () => void
}

export default function LargeUploadNotice({ state, title, alternative, onStart, onCancel }: Props) {
  const { t } = useI18n()
  const sameDevice = isSameDevice()
  const free = state.session?.storage?.free_bytes
  const expected = (bytesPerSecond: number) => formatRemaining(state.bytes / bytesPerSecond + state.files / FILES_PER_SECOND, t)
  const facts = [
    [t('import.fact_amount'), t('import.amount', { count: state.files.toLocaleString(), size: formatBytes(state.bytes) })],
    ...(free != null ? [[t('import.fact_free'), formatBytes(free)]] : []),
    ...(sameDevice ? [] : [[t('import.fact_time'), t('import.time_estimate', {
      wired: expected(WIRED_BYTES_PER_SECOND),
      wireless: expected(WIRELESS_BYTES_PER_SECOND),
    })]]),
  ]

  return (
    <div className="space-y-4">
      <p className="text-base font-bold text-gray-800 dark:text-white">{title}</p>
      <dl className="surface-inset space-y-2 rounded-2xl p-4 text-sm">
        {facts.map(([label, value]) => (
          <div key={label} className="flex flex-wrap justify-between gap-x-4 gap-y-0.5">
            <dt className="font-medium text-gray-600 dark:text-gray-300">{label}</dt>
            <dd className="font-bold tabular-nums text-gray-800 dark:text-white">{value}</dd>
          </div>
        ))}
      </dl>
      <div className="grid gap-3">
        {alternative}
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
