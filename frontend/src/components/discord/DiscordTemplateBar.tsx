'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Reusable Discord template bar supporting built-in presets, custom template save/delete, and overwrite confirmation.
 * JA: 組み込みプリセット適用、カスタムテンプレート保存・削除、および非空時の上書き確認を備えた共通テンプレートバー。
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import { LayoutTemplate, Save, Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { discordTemplatesApi } from '@/lib/api'
import { createDefaultDiscordTemplate, isDiscordTemplateNonEmpty } from '@/lib/discordHelpers'
import { PERM } from '@/lib/permissions'
import { extractErrorMessage } from '@/lib/utils'
import type {
  DiscordMessageTemplatePayload,
  DiscordTemplateCategory,
  DiscordTemplateItem,
} from '@/types'

import DiscordTemplateSaveModal from './DiscordTemplateSaveModal'

interface Props {
  category?: DiscordTemplateCategory
  serverId?: string
  currentTemplate: DiscordMessageTemplatePayload
  onApply: (nextTemplate: DiscordMessageTemplatePayload) => void
  templates?: DiscordTemplateItem[]
  disabled?: boolean
}

export default function DiscordTemplateBar({
  category,
  serverId,
  currentTemplate,
  onApply,
  templates: templatesProp,
  disabled = false,
}: Props) {
  const { t } = useI18n()
  const { user, hasPermission, hasServerPermission } = useAuth()
  const isAdmin = user?.role === 'admin'
  const canSaveGlobal = isAdmin || hasPermission(PERM.MENU_SETTINGS_WRITE)
  const canSaveServer = Boolean(
    serverId &&
      (isAdmin ||
        hasServerPermission(PERM.DISCORD_MANAGE, serverId) ||
        hasServerPermission(PERM.SERVER_SETTINGS_WRITE, serverId)),
  )

  const [items, setItems] = useState<DiscordTemplateItem[]>(templatesProp ?? [])
  const [selectedId, setSelectedId] = useState('')
  const [pendingApply, setPendingApply] = useState<DiscordTemplateItem | null>(null)
  const [pendingDelete, setPendingDelete] = useState<DiscordTemplateItem | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [saveOpen, setSaveOpen] = useState(false)

  const loadTemplates = useCallback(async () => {
    if (templatesProp) {
      setItems(templatesProp)
      return
    }
    try {
      const res = serverId
        ? await discordTemplatesApi.listServer(serverId, { include_builtin: true })
        : await discordTemplatesApi.listGlobal({ include_builtin: true })
      if (Array.isArray(res.data)) {
        setItems(res.data as DiscordTemplateItem[])
      }
    } catch {
      // EN: Keep current list silently when template metadata fetch fails.
      // JA: テンプレート一覧の取得失敗時は現行表示を維持する。
    }
  }, [serverId, templatesProp])

  useEffect(() => {
    void loadTemplates()
  }, [loadTemplates])

  const { builtins, customs } = useMemo(() => {
    const builtinList = items.filter((i) => i.is_builtin)
    const customList = items.filter((i) => !i.is_builtin)
    return { builtins: builtinList, customs: customList }
  }, [items])

  const selectedItem = useMemo(
    () => items.find((i) => i.id === selectedId) ?? null,
    [items, selectedId],
  )

  const canDeleteSelected = Boolean(
    selectedItem &&
      !selectedItem.is_builtin &&
      (selectedItem.scope === 'global' ? canSaveGlobal : canSaveServer),
  )

  const displayName = (item: DiscordTemplateItem) => {
    if (item.is_builtin && item.label_key) {
      const label = t(item.label_key)
      return label !== item.label_key ? label : item.name
    }
    const scopeTag =
      item.scope === 'server'
        ? t('discord_ui.tpl_scope_server')
        : t('discord_ui.tpl_scope_global')
    return `${item.name} [${scopeTag}]`
  }

  const doApply = (item: DiscordTemplateItem) => {
    onApply(createDefaultDiscordTemplate(item.template))
    toast.success(t('discord_ui.template_applied'))
    setPendingApply(null)
  }

  const handleApplyClick = () => {
    if (!selectedItem || disabled) return
    if (isDiscordTemplateNonEmpty(currentTemplate)) {
      setPendingApply(selectedItem)
      return
    }
    doApply(selectedItem)
  }

  const handleDeleteConfirm = async () => {
    if (!pendingDelete || deleting) return
    setDeleting(true)
    try {
      if (pendingDelete.scope === 'server' && serverId) {
        await discordTemplatesApi.deleteServer(serverId, pendingDelete.id)
      } else {
        await discordTemplatesApi.deleteGlobal(pendingDelete.id)
      }
      setItems((prev) => prev.filter((i) => i.id !== pendingDelete.id))
      if (selectedId === pendingDelete.id) setSelectedId('')
      setPendingDelete(null)
      toast.success(t('discord_ui.tpl_deleted_toast'))
    } catch (err) {
      toast.error(extractErrorMessage(err, t('discord_ui.tpl_delete_error'), t))
    } finally {
      setDeleting(false)
    }
  }

  return (
    <div className="space-y-2 rounded-2xl border border-pastel-pink/35 bg-pastel-pink/5 p-2.5 dark:border-dream-border dark:bg-dream-bg/40">
      <div className="flex flex-wrap items-center gap-2">
        <span className="inline-flex items-center gap-1.5 text-[11px] font-black text-gray-700 dark:text-gray-200">
          <LayoutTemplate size={13} className="text-pastel-pink dark:text-dream-neon-pink" />
          <span>{t('discord_ui.tpl_bar_label')}</span>
        </span>
        <select
          value={selectedId}
          disabled={disabled}
          onChange={(e) => setSelectedId(e.target.value)}
          aria-label={t('discord_ui.tpl_bar_label')}
          className="min-w-[180px] flex-1 rounded-xl border-2 border-pastel-blue/35 bg-white px-2.5 py-1.5 text-xs font-semibold text-gray-800 outline-none focus:border-pastel-blue disabled:opacity-50 dark:border-dream-border dark:bg-dream-surface dark:text-white"
        >
          <option value="">{t('discord_ui.tpl_select_ph')}</option>
          {builtins.length > 0 && (
            <optgroup label={t('discord_ui.tpl_group_builtin')}>
              {builtins.map((item) => (
                <option key={item.id} value={item.id}>
                  {displayName(item)}
                </option>
              ))}
            </optgroup>
          )}
          {customs.length > 0 && (
            <optgroup label={t('discord_ui.tpl_group_custom')}>
              {customs.map((item) => (
                <option key={item.id} value={item.id}>
                  {displayName(item)}
                </option>
              ))}
            </optgroup>
          )}
        </select>

        <button
          type="button"
          disabled={disabled || !selectedItem}
          onClick={handleApplyClick}
          className="btn-puffy rounded-xl px-3 py-1.5 text-xs font-bold text-gray-800 disabled:opacity-45 dark:text-dream-bg"
        >
          {t('discord_ui.tpl_apply_btn')}
        </button>

        {(canSaveGlobal || canSaveServer) && (
          <button
            type="button"
            disabled={disabled}
            onClick={() => setSaveOpen(true)}
            className="inline-flex items-center gap-1 rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1.5 text-xs font-bold text-gray-700 hover:bg-pastel-blue/15 disabled:opacity-45 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
          >
            <Save size={12} />
            <span>{t('discord_ui.tpl_save_btn')}</span>
          </button>
        )}

        {canDeleteSelected && selectedItem && (
          <button
            type="button"
            disabled={disabled}
            onClick={() => setPendingDelete(selectedItem)}
            aria-label={t('discord_ui.tpl_delete_btn')}
            className="inline-flex items-center justify-center rounded-xl border border-red-200 bg-white p-1.5 text-red-500 hover:bg-red-50 disabled:opacity-45 dark:border-red-700/40 dark:bg-dream-surface dark:text-red-300"
          >
            <Trash2 size={13} />
          </button>
        )}
      </div>

      <DiscordTemplateSaveModal
        open={saveOpen}
        defaultCategory={category ?? 'custom'}
        serverId={serverId}
        canSaveGlobal={canSaveGlobal}
        canSaveServer={canSaveServer}
        template={currentTemplate}
        onSaved={(created) => {
          setItems((prev) => [...prev, created])
          setSelectedId(created.id)
        }}
        onClose={() => setSaveOpen(false)}
      />

      <ConfirmActionModal
        open={pendingApply !== null}
        title={t('discord_ui.tpl_overwrite_title')}
        description={t('discord_ui.tpl_overwrite_desc')}
        confirmLabel={t('discord_ui.tpl_overwrite_confirm')}
        tone="warning"
        zIndexClass="z-[70]"
        onConfirm={() => {
          if (pendingApply) doApply(pendingApply)
        }}
        onCancel={() => setPendingApply(null)}
      />

      <ConfirmActionModal
        open={pendingDelete !== null}
        title={t('discord_ui.tpl_delete_title')}
        description={t('discord_ui.tpl_delete_desc', { name: pendingDelete?.name ?? '' })}
        confirmLabel={t('common.delete')}
        tone="danger"
        loading={deleting}
        zIndexClass="z-[70]"
        onConfirm={() => void handleDeleteConfirm()}
        onCancel={() => setPendingDelete(null)}
      />
    </div>
  )
}
