'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal dialog for persisting the current Discord message editor payload as a reusable custom template.
 * JA: 現在の Discord メッセージ編集内容を再利用可能なカスタムテンプレートとして保存するモーダル。
 */

import { useEffect, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { Save, X } from 'lucide-react'
import toast from 'react-hot-toast'

import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { discordTemplatesApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import type {
  DiscordMessageTemplatePayload,
  DiscordTemplateCategory,
  DiscordTemplateItem,
} from '@/types'

const CATEGORIES: readonly DiscordTemplateCategory[] = [
  'server_event',
  'player',
  'chat_relay',
  'automation',
  'alert',
  'custom',
]

interface Props {
  open: boolean
  defaultCategory?: DiscordTemplateCategory
  serverId?: string
  canSaveGlobal: boolean
  canSaveServer: boolean
  template: DiscordMessageTemplatePayload
  onSaved: (created: DiscordTemplateItem) => void
  onClose: () => void
}

export default function DiscordTemplateSaveModal({
  open,
  defaultCategory = 'custom',
  serverId,
  canSaveGlobal,
  canSaveServer,
  template,
  onSaved,
  onClose,
}: Props) {
  const { t } = useI18n()
  const [name, setName] = useState('')
  const [category, setCategory] = useState<DiscordTemplateCategory>(defaultCategory)
  const [scope, setScope] = useState<'global' | 'server'>(
    serverId && canSaveServer ? 'server' : 'global',
  )
  const [description, setDescription] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (!open) return
    setName('')
    setDescription('')
    setCategory(defaultCategory)
    setScope(serverId && canSaveServer ? 'server' : 'global')
  }, [open, defaultCategory, serverId, canSaveServer])

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !saving) onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, saving, onClose])

  const inputCls =
    'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm text-gray-800 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    const cleanName = name.trim()
    if (!cleanName || saving) return
    setSaving(true)
    try {
      const payload = {
        name: cleanName,
        category,
        scope,
        server_id: scope === 'server' ? serverId : null,
        description: description.trim(),
        template,
      }
      const res =
        scope === 'server' && serverId
          ? await discordTemplatesApi.createServer(serverId, payload)
          : await discordTemplatesApi.createGlobal(payload)
      toast.success(t('discord_ui.tpl_saved_toast'))
      onSaved(res.data as DiscordTemplateItem)
      onClose()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('discord_ui.tpl_save_error'), t))
    } finally {
      setSaving(false)
    }
  }

  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm">
          <motion.form
            onSubmit={(e) => void handleSubmit(e)}
            initial={{ scale: 0.9, y: 20, opacity: 0 }}
            animate={{ scale: 1, y: 0, opacity: 1 }}
            exit={{ scale: 0.9, y: 20, opacity: 0 }}
            transition={{ type: 'spring', damping: 26, stiffness: 310 }}
            className="card-puffy w-full max-w-md space-y-4 p-6"
          >
            <div className="flex items-center justify-between">
              <h3 className="flex items-center gap-2 text-base font-black text-gray-800 dark:text-white">
                <Save size={16} className="text-pastel-blue dark:text-dream-neon-blue" />
                <span>{t('discord_ui.tpl_save_modal_title')}</span>
              </h3>
              <button
                type="button"
                disabled={saving}
                onClick={onClose}
                aria-label={t('common.close')}
                className="rounded-xl p-1.5 text-gray-400 hover:bg-pastel-blue/20 dark:hover:bg-dream-bg"
              >
                <X size={16} />
              </button>
            </div>

            <div className="space-y-3">
              <div>
                <label className="mb-1 block text-xs font-bold text-gray-600 dark:text-gray-300">
                  {t('discord_ui.tpl_name_label')} *
                </label>
                <input
                  required
                  maxLength={128}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder={t('discord_ui.tpl_name_ph')}
                  className={inputCls}
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-bold text-gray-600 dark:text-gray-300">
                  {t('discord_ui.tpl_category_label')}
                </label>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value as DiscordTemplateCategory)}
                  className={inputCls}
                >
                  {CATEGORIES.map((cat) => (
                    <option key={cat} value={cat}>
                      {t(`discord_ui.tpl_cat_${cat}`)}
                    </option>
                  ))}
                </select>
              </div>

              {serverId && canSaveGlobal && canSaveServer && (
                <div>
                  <span className="mb-1 block text-xs font-bold text-gray-600 dark:text-gray-300">
                    {t('discord_ui.tpl_scope_label')}
                  </span>
                  <div className="flex gap-3">
                    <label className="flex items-center gap-1.5 text-xs font-bold text-gray-700 dark:text-gray-200">
                      <input
                        type="radio"
                        checked={scope === 'server'}
                        onChange={() => setScope('server')}
                      />
                      {t('discord_ui.tpl_scope_server')}
                    </label>
                    <label className="flex items-center gap-1.5 text-xs font-bold text-gray-700 dark:text-gray-200">
                      <input
                        type="radio"
                        checked={scope === 'global'}
                        onChange={() => setScope('global')}
                      />
                      {t('discord_ui.tpl_scope_global')}
                    </label>
                  </div>
                </div>
              )}

              <div>
                <label className="mb-1 block text-xs font-bold text-gray-600 dark:text-gray-300">
                  {t('discord_ui.tpl_desc_label')}
                </label>
                <input
                  maxLength={256}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder={t('discord_ui.tpl_desc_ph')}
                  className={inputCls}
                />
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                disabled={saving}
                onClick={onClose}
                className="rounded-2xl border border-pastel-blue/40 px-4 py-2 text-xs font-bold text-gray-600 hover:bg-pastel-blue/15 disabled:opacity-50 dark:border-dream-border dark:text-gray-300"
              >
                {t('common.cancel')}
              </button>
              <button
                type="submit"
                disabled={saving || !name.trim()}
                className="btn-puffy-green inline-flex items-center gap-1.5 rounded-2xl px-4 py-2 text-xs font-black text-gray-800 disabled:opacity-50"
              >
                {saving && <LoadingSpinner size="sm" />}
                <span>{t('common.save')}</span>
              </button>
            </div>
          </motion.form>
        </div>
      )}
    </AnimatePresence>
  )
}
