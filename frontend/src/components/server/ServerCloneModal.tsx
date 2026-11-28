'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal dialog for duplicating an existing Minecraft server instance with port and tag options.
 * JA: ポート割当方式およびタグ継承設定を指定して既存サーバーを複製するクローンモーダルダイアログ。
 */

import React, { useState } from 'react'
import { motion } from 'framer-motion'
import { Copy, X } from 'lucide-react'
import { useRouter } from 'next/navigation'
import toast from 'react-hot-toast'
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

  const inputCls =
    'w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white text-sm'

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm">
      <motion.div
        initial={{ scale: 0.9, y: 20, opacity: 0 }}
        animate={{ scale: 1, y: 0, opacity: 1 }}
        exit={{ scale: 0.9, y: 20, opacity: 0 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy w-full max-w-lg p-6 relative max-h-[90vh] overflow-y-auto"
      >
        <button
          type="button"
          onClick={onClose}
          disabled={isCloning}
          className="absolute top-5 right-5 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 transition disabled:opacity-50"
          aria-label={t('common.close')}
        >
          <X size={20} />
        </button>

        <div className="flex items-center gap-2 mb-4">
          <Copy size={22} className="text-pastel-blue" />
          <h2 className="text-xl font-black text-gray-800 dark:text-white">
            {t('server_settings.clone_modal_title')}
          </h2>
        </div>

        <p className="text-xs text-gray-500 dark:text-gray-400 mb-5">
          {t('server_settings.clone_modal_desc', {
            source: sourceServer.display_name || sourceServer.name,
          })}
        </p>

        <form onSubmit={handleClone} className="space-y-5">
          {/* EN: Target clone server name input. / JA: 複製先サーバー名入力欄。 */}
          <div>
            <label className="block text-xs font-bold text-gray-700 dark:text-gray-200 mb-1">
              {t('server_settings.clone_new_name_label')}
            </label>
            <input
              type="text"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              disabled={isCloning}
              className={inputCls}
              required
            />
          </div>

          {/* EN: Server port assignment mode selection. / JA: ポート番号の設定方式選択。 */}
          <div className="space-y-2">
            <label className="block text-xs font-bold text-gray-700 dark:text-gray-200">
              {t('server_settings.clone_port_mode_label')}
            </label>

            <div className="space-y-2">
              <label className="flex items-start gap-2.5 p-3 rounded-2xl border border-pastel-blue/30 dark:border-dream-border cursor-pointer hover:bg-pastel-blue/5 dark:hover:bg-dream-surface/40 transition">
                <input
                  type="radio"
                  name="port_mode"
                  value="auto"
                  checked={portMode === 'auto'}
                  onChange={() => setPortMode('auto')}
                  disabled={isCloning}
                  className="mt-0.5 accent-blue-500"
                />
                <div>
                  <span className="text-xs font-bold text-gray-800 dark:text-white block">
                    {t('server_settings.clone_port_mode_auto')}
                  </span>
                  <span className="text-[11px] text-gray-500 dark:text-gray-400">
                    {t('server_settings.clone_port_mode_auto_desc')}
                  </span>
                </div>
              </label>

              <label className="flex items-start gap-2.5 p-3 rounded-2xl border border-pastel-blue/30 dark:border-dream-border cursor-pointer hover:bg-pastel-blue/5 dark:hover:bg-dream-surface/40 transition">
                <input
                  type="radio"
                  name="port_mode"
                  value="inherit"
                  checked={portMode === 'inherit'}
                  onChange={() => setPortMode('inherit')}
                  disabled={isCloning}
                  className="mt-0.5 accent-blue-500"
                />
                <div>
                  <span className="text-xs font-bold text-gray-800 dark:text-white block">
                    {t('server_settings.clone_port_mode_inherit', { port: sourceServer.port })}
                  </span>
                  <span className="text-[11px] text-amber-600 dark:text-amber-400 font-semibold">
                    {t('server_settings.clone_port_mode_inherit_warn')}
                  </span>
                </div>
              </label>

              <label className="flex items-start gap-2.5 p-3 rounded-2xl border border-pastel-blue/30 dark:border-dream-border cursor-pointer hover:bg-pastel-blue/5 dark:hover:bg-dream-surface/40 transition">
                <input
                  type="radio"
                  name="port_mode"
                  value="manual"
                  checked={portMode === 'manual'}
                  onChange={() => setPortMode('manual')}
                  disabled={isCloning}
                  className="mt-0.5 accent-blue-500"
                />
                <div className="flex-1">
                  <span className="text-xs font-bold text-gray-800 dark:text-white block">
                    {t('server_settings.clone_port_mode_manual')}
                  </span>
                  <span className="text-[11px] text-gray-500 dark:text-gray-400">
                    {t('server_settings.clone_port_mode_manual_desc')}
                  </span>
                </div>
              </label>
            </div>

            {portMode === 'manual' && (
              <div className="pt-1 pl-6">
                <input
                  type="number"
                  min={1}
                  max={65535}
                  value={manualPort}
                  onChange={(e) => setManualPort(e.target.value)}
                  placeholder="25565"
                  disabled={isCloning}
                  className={inputCls}
                  required
                />
              </div>
            )}
          </div>

          {/* EN: Option to duplicate server tags. / JA: サーバータグ引き継ぎチェックボックス。 */}
          <div className="flex items-center gap-2.5 pt-1">
            <input
              type="checkbox"
              id="clone-copy-tags"
              checked={copyTags}
              onChange={(e) => setCopyTags(e.target.checked)}
              disabled={isCloning}
              className="w-4 h-4 accent-blue-500 rounded cursor-pointer"
            />
            <label
              htmlFor="clone-copy-tags"
              className="text-xs font-bold text-gray-700 dark:text-gray-200 cursor-pointer"
            >
              {t('server_settings.clone_copy_tags')}
            </label>
          </div>

          {/* EN: Action buttons for modal submission. / JA: モーダル送信およびキャンセルボタン。 */}
          <div className="flex items-center justify-end gap-3 pt-3">
            <button
              type="button"
              onClick={onClose}
              disabled={isCloning}
              className="px-4 py-2 text-xs font-bold rounded-2xl border border-gray-300 dark:border-dream-border text-gray-600 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-dream-surface disabled:opacity-50"
            >
              {t('common.cancel')}
            </button>
            <button
              type="submit"
              disabled={isCloning}
              className="btn-puffy px-5 py-2 text-xs font-bold text-gray-800 flex items-center gap-2 disabled:opacity-50"
            >
              <Copy size={14} />
              {isCloning
                ? t('server_settings.clone_executing')
                : t('server_settings.clone_execute_btn')}
            </button>
          </div>
        </form>
      </motion.div>
    </div>
  )
}
