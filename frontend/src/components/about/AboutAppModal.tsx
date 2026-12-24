'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: About dialog: the application itself, and the software it is built on. It also works before signing in.
 * JA: 「アプリについて」のダイアログ。アプリ自体の情報と、使っているソフトウェアを表示する。ログイン前でも開ける。
 */
import { useState } from 'react'
import AppInfoTab from '@/components/about/AppInfoTab'
import LicenseList from '@/components/about/LicenseList'
import Dialog from '@/components/ui/Dialog'
import TabNav from '@/components/ui/TabNav'
import { useI18n } from '@/contexts/I18nContext'
import { useLicenses } from '@/hooks/useLicenses'

type TabKey = 'app' | 'node' | 'python'

export default function AboutAppModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t } = useI18n()
  const [tab, setTab] = useState<TabKey>('app')
  const licenses = useLicenses(open)

  return (
    <Dialog open={open} onClose={onClose} title={t('about.title')} size="lg" fill>
      <TabNav
        label={t('about.title')}
        active={tab}
        onSelect={(key) => setTab(key as TabKey)}
        items={[{ key: 'app', label: t('about.tab_app') }, { key: 'node', label: t('about.tab_node') }, { key: 'python', label: t('about.tab_python') }]}
      />
      <div className="custom-scrollbar mt-4 min-h-0 flex-1 overflow-y-auto overscroll-contain pr-1">
        {tab === 'app' ? <AppInfoTab stored={licenses.summary?.app} onNavigate={onClose} /> : <LicenseList key={tab} ecosystem={tab} licenses={licenses} />}
      </div>
    </Dialog>
  )
}
