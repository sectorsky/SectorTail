'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal dialog for duplicating an existing Minecraft server instance with port and tag options.
 * JA: ポート割当方式およびタグ継承設定を指定して既存サーバーを複製するクローンモーダルダイアログ。
 */

import React, { useId, useState } from 'react'
import { Copy } from 'lucide-react'
import { useRouter } from 'next/navigation'
import toast from 'react-hot-toast'
import ChoiceCard from '@/components/ui/ChoiceCard'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { cloneServer } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import type { MinecraftServer } from '@/types'

interface Props {
  sourceServer: MinecraftServer
  onClose: () => void
}

export default function ServerCloneModal({ sourceServer, onClose }: Props) {
  const { t } = useI18n()
  const router = useRouter()
  const formId = useId()

  const defaultName = `${sourceServer.display_name || sourceServer.name} - Copy`
  const [newName, setNewName] = useState(defaultName)
  const [portMode, setPortMode] = useState<'auto' | 'inherit' | 'manual'>('auto')
  const [manualPort, setManualPort] = useState<string>('')
  const [copyTags, setCopyTags] = useState(true)
  const [isCloning, setIsCloning] = useState(false)

  // EN: Validate inputs and trigger the clone API endpoint.
  // JA: 入力値を検証した上でサーバークローンAPIを呼び出す。
  const handleClone = async (e: React.FormEvent) => {
    e.preventDefault()
    const trimmedName = newName.trim()
    if (!trimmedName) {
      toast.error(t('server_settings.clone_name_required'))
      return
    }

    let parsedPort: number | null = null
    if (portMode === 'manual') {
      parsedPort = parseInt(manualPort.trim(), 10)
      if (!Number.isFinite(parsedPort) || parsedPort < 1 || parsedPort > 65535) {
        toast.error(t('server_settings.clone_port_invalid'))
        return
      }
    }

    setIsCloning(true)
    try {
      const res = await cloneServer(sourceServer.id, {
        new_name: trimmedName,
        port_mode: portMode,
        manual_port: parsedPort,
        copy_tags: copyTags,
      })
      toast.success(t('server_settings.clone_success'))
      onClose()
      const clonedId = res.data?.id
      if (clonedId) {
        router.push(`/servers/${clonedId}`)
      }
    } catch (err) {
      toast.error(extractErrorMessage(err, t('server_settings.clone_failed'), t))
    } finally {
      setIsCloning(false)
    }
  }

  return (
    <Dialog
      open
      onClose={() => { if (!isCloning) onClose() }}
      closeOnBackdrop={false}
      title={t('server_settings.clone_modal_title')}
      description={t('server_settings.clone_modal_desc', { source: sourceServer.display_name || sourceServer.name })}
      footer={(
        <>
          <button type="button" onClick={onClose} disabled={isCloning} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.cancel')}</button>
          <button type="submit" form={formId} disabled={isCloning} className="btn-puffy inline-flex min-h-12 flex-1 items-center justify-center gap-2 px-5 text-base disabled:opacity-50">
            <Copy size={18} aria-hidden="true" /> {t(isCloning ? 'server_settings.clone_executing' : 'server_settings.clone_execute_btn')}
          </button>
        </>
      )}
    >
      <form id={formId} onSubmit={handleClone} className="space-y-5">
        <Field label={t('server_settings.clone_new_name_label')}>
          <input value={newName} onChange={(e) => setNewName(e.target.value)} disabled={isCloning} className={INPUT_CLASS} required />
        </Field>
        <section role="radiogroup" aria-label={t('server_settings.clone_port_mode_label')} className="space-y-2.5">
          <h3 className="text-sm font-bold text-gray-700 dark:text-gray-100">{t('server_settings.clone_port_mode_label')}</h3>
          <ChoiceCard selected={portMode === 'auto'} disabled={isCloning} onSelect={() => setPortMode('auto')} title={t('server_settings.clone_port_mode_auto')} description={t('server_settings.clone_port_mode_auto_desc')} />
          <ChoiceCard selected={portMode === 'inherit'} disabled={isCloning} onSelect={() => setPortMode('inherit')} title={t('server_settings.clone_port_mode_inherit', { port: sourceServer.port })} description={t('server_settings.clone_port_mode_inherit_warn')} />
          <ChoiceCard selected={portMode === 'manual'} disabled={isCloning} onSelect={() => setPortMode('manual')} title={t('server_settings.clone_port_mode_manual')} description={t('server_settings.clone_port_mode_manual_desc')} />
          {portMode === 'manual' && (
            <input type="number" min={1} max={65535} value={manualPort} onChange={(e) => setManualPort(e.target.value)} placeholder="25565" aria-label={t('server_settings.port')} disabled={isCloning} className={INPUT_CLASS} required />
          )}
        </section>
        <Switch checked={copyTags} onChange={setCopyTags} disabled={isCloning} label={t('server_settings.clone_copy_tags')} />
      </form>
    </Dialog>
  )
}
