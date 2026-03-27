'use client'
import { useEffect, useState } from 'react'
import { useParams } from 'next/navigation'
import AppLayout from '@/components/layout/AppLayout'
import BackButton from '@/components/BackButton'
import { serverApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import FileManager from '@/components/files/FileManager'

export default function FilesPage() {
  const { t } = useI18n()
  const params = useParams()
  const serverId = params.id as string
  const [serverName, setServerName] = useState('')

  useEffect(() => {
    serverApi.get(serverId)
      .then(res => setServerName(res.data.display_name || res.data.name))
      .catch(() => {})
  }, [serverId])

  return (
    <AppLayout title={t('files.title')}>
      <div className="space-y-4">
        <BackButton serverId={serverId} />
        <FileManager serverId={serverId} serverName={serverName} t={t} />
      </div>
    </AppLayout>
  )
}
