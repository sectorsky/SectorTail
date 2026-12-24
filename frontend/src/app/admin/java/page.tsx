'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Java versions used by the Minecraft servers. The right one is installed when a server starts, so this screen is
 *     for checking, preparing ahead, and tidying up.
 * JA: Minecraft サーバーが使う Java の画面。サーバーの起動時に合うものが自動で入るため、ここでは確認、前もっての準備、
 *     片付けを行う。
 */
import { RefreshCw } from 'lucide-react'
import JavaFinderCard from '@/components/admin/JavaFinderCard'
import JavaInstallCard from '@/components/admin/JavaInstallCard'
import JavaInstalledList from '@/components/admin/JavaInstalledList'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import { JavaCupIcon } from '@/components/icons/JavaCupIcon'
import AppLayout from '@/components/layout/AppLayout'
import PageIntro from '@/components/ui/PageIntro'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { useJavaManager } from '@/hooks/useJavaManager'

export default function JavaManagementPage() {
  const { t } = useI18n()
  const java = useJavaManager(t)
  const { deleteTarget, deletingVersion, setDeleteTarget, loading, isTermux } = java

  return (
    <AppLayout requiredPermission="menu.settings.read" title={t('java.page_title')} maxWidth="form">
      <div className="space-y-5">
        <PageIntro description={t(isTermux ? 'java.description_termux' : 'java.description')} />
        <SectionCard
          title={t('java.installed.title')}
          icon={JavaCupIcon}
          actions={(
            <button type="button" onClick={() => void java.loadInstalled()} disabled={loading} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
              <RefreshCw size={16} aria-hidden="true" className={loading ? 'animate-spin' : undefined} /> {t('common.refresh')}
            </button>
          )}
        >
          <JavaInstalledList
            javas={java.javas}
            loading={loading}
            platform={isTermux ? t('java.platform.termux') : java.systemInfo?.os ?? ''}
            deletingVersion={deletingVersion}
            onRequestDelete={java.requestDelete}
          />
        </SectionCard>
        <JavaFinderCard java={java} />
        <JavaInstallCard java={java} />
      </div>

      <ConfirmActionModal
        open={Boolean(deleteTarget)}
        tone="danger"
        title={t('java.delete.title')}
        description={deleteTarget?.version ? t('java.delete.confirm', { version: deleteTarget.version }) : ''}
        confirmLabel={t('java.action.delete')}
        loading={Boolean(deleteTarget && deletingVersion === deleteTarget.version)}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => void java.confirmDelete()}
      />
    </AppLayout>
  )
}
