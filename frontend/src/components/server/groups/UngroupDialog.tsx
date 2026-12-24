'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Confirms breaking up a server group. Its servers and the history stay; its automations are deleted with it, so
 *     they are named here and can be saved first.
 * JA: サーバーグループを解除する確認。サーバーと実行履歴は残るが、グループのオートメーションは一緒に消えるため、
 *     ここに名前を並べ、先に保存できるようにする。
 */
import { useEffect, useState } from 'react'
import { Download } from 'lucide-react'
import toast from 'react-hot-toast'
import LoadingSpinner from '@/components/LoadingSpinner'
import Dialog from '@/components/ui/Dialog'
import { useI18n } from '@/contexts/I18nContext'
import { automationApi } from '@/lib/api'
import { serverGroupApi, type ServerGroup } from '@/lib/api/serverGroups'
import type { Automation } from '@/lib/automation'
import { downloadAutomation } from '@/lib/downloadAutomation'
import { extractErrorMessage } from '@/lib/utils'

interface UngroupDialogProps {
  group: ServerGroup
  onClose: () => void
  onDone: () => void
}

export default function UngroupDialog({ group, onClose, onDone }: UngroupDialogProps) {
  const { t } = useI18n()
  const [busy, setBusy] = useState(false)
  // EN: Null until loaded, so that nothing is deleted before its name has been shown.
  // JA: 読み込むまでは null とし、名前を示す前に削除できないようにする。
  const [automations, setAutomations] = useState<Automation[] | null>(group.automations?.total === 0 ? [] : null)

  useEffect(() => {
    if (group.automations?.total === 0) return
    let active = true
    automationApi.list({ groupId: group.id })
      .then((res) => { if (active) setAutomations(res.data) })
      .catch((err) => {
        toast.error(extractErrorMessage(err, t('automation.load_error'), t))
        if (active) onClose()
      })
    return () => { active = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [group.id])

  const run = async () => {
    if (!automations) return
    setBusy(true)
    try {
      await serverGroupApi.remove(group.id, automations.length)
      toast.success(t('server_groups.ungrouped'))
      onDone()
      onClose()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
      setBusy(false)
    }
  }
  const save = (item: Automation) => {
    downloadAutomation(item).catch((err) => toast.error(extractErrorMessage(err, t('common.error'), t)))
  }

  return (
    <Dialog
      open
      onClose={onClose}
      title={t('server_groups.ungroup')}
      footer={(
        <>
          <button type="button" onClick={onClose} className="btn-plain ml-auto min-h-11 px-4 text-sm">{t('common.cancel')}</button>
          <button type="button" disabled={busy || !automations} onClick={() => void run()} className={`btn-puffy ${automations?.length ? 'btn-puffy-danger' : ''} min-h-11 px-6 text-sm`}>
            {t(automations?.length ? 'server_groups.ungroup_with_automations' : 'server_groups.ungroup')}
          </button>
        </>
      )}
    >
      <div className="space-y-4">
        <p className="text-sm leading-relaxed text-gray-700 dark:text-gray-200">{t('server_groups.ungroup_confirm', { name: group.name })}</p>
        {!automations && <LoadingSpinner className="py-6" />}
        {automations && automations.length > 0 && (
          <section aria-label={t('server_groups.lost_automations')} className="space-y-2.5 rounded-3xl surface-inset p-4">
            <h3 className="text-sm font-bold text-gray-800 dark:text-white">{t('server_groups.lost_automations')}</h3>
            <p className="text-sm text-gray-600 dark:text-gray-300">{t('server_groups.lost_automations_hint')}</p>
            <ul className="space-y-1.5">
              {automations.map((item) => (
                <li key={item.id} className="flex items-center gap-2 rounded-2xl border border-line bg-white py-1 pl-3.5 pr-1 dark:bg-dream-surface">
                  <span className="min-w-0 flex-1 break-words text-sm font-bold text-gray-800 dark:text-white">{item.name}</span>
                  <button type="button" onClick={() => save(item)} aria-label={t('server_groups.save_automation', { name: item.name })} className="inline-flex min-h-11 shrink-0 items-center gap-1.5 rounded-2xl px-3 text-sm font-bold text-blue-700 hover:bg-pastel-blue/30 dark:text-dream-neon-blue dark:hover:bg-dream-border/50">
                    <Download size={16} aria-hidden="true" /> JSON
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </Dialog>
  )
}
