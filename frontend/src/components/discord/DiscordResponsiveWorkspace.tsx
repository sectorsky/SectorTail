'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Responsive editor/preview layout using 2-column sticky preview on desktop, Edit/Preview tabs on mobile, and optional fullscreen modal.
 * JA: PC では 2 カラム並列追従、スマホでは編集／プレビュータブ切替と任意の全画面モーダルを提供する共通レイアウト。
 */

import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { Eye, Maximize2, Pencil, X } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'

import DiscordMessagePreview from './DiscordMessagePreview'

interface DiscordResponsiveWorkspaceProps {
  editor: React.ReactNode
  previewProps: React.ComponentProps<typeof DiscordMessagePreview>
  enableFullscreenModal?: boolean
}

export default function DiscordResponsiveWorkspace({
  editor,
  previewProps,
  enableFullscreenModal = true,
}: DiscordResponsiveWorkspaceProps) {
  const { t } = useI18n()
  const [mobileTab, setMobileTab] = useState<'edit' | 'preview'>('edit')
  const [fullscreenOpen, setFullscreenOpen] = useState(false)
  const [mounted, setMounted] = useState(false)

  useEffect(() => {
    setMounted(true)
  }, [])

  useEffect(() => {
    if (!fullscreenOpen) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault()
        e.stopPropagation()
        setFullscreenOpen(false)
      }
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [fullscreenOpen])

  const openFullscreen = enableFullscreenModal ? () => setFullscreenOpen(true) : undefined

  return (
    <div className="min-w-0 space-y-3">
      {/* EN: Mobile/tablet segmented tab switcher keeping both panes mounted so input state and refs persist.
          JA: 入力状態と ref を維持するため両ペインをマウントしたまま狭幅時のみタブ表示を切り替える。 */}
      <div className="flex items-center gap-2 lg:hidden">
        <div className="flex flex-1 rounded-2xl border border-pastel-blue/35 bg-pastel-blue/10 p-1 dark:border-dream-border dark:bg-dream-bg">
          <button
            type="button"
            onClick={() => setMobileTab('edit')}
            className={`inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl min-h-9 px-3 py-1 text-sm font-bold transition ${
              mobileTab === 'edit'
                ? 'bg-white text-gray-800 shadow-sm dark:bg-dream-surface dark:text-white'
                : 'text-gray-500 hover:text-gray-700 dark:text-gray-400'
            }`}
          >
            <Pencil size={16} />
            <span>{t('discord_ui.tab_edit')}</span>
          </button>
          <button
            type="button"
            onClick={() => setMobileTab('preview')}
            className={`inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl min-h-9 px-3 py-1 text-sm font-bold transition ${
              mobileTab === 'preview'
                ? 'bg-white text-gray-800 shadow-sm dark:bg-dream-surface dark:text-white'
                : 'text-gray-500 hover:text-gray-700 dark:text-gray-400'
            }`}
          >
            <Eye size={16} />
            <span>{t('discord_ui.tab_preview')}</span>
          </button>
        </div>
        {enableFullscreenModal && (
          <button
            type="button"
            onClick={() => setFullscreenOpen(true)}
            aria-label={t('discord_ui.preview_fullscreen_btn')}
            title={t('discord_ui.preview_fullscreen_btn')}
            className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-2xl border border-pastel-blue/40 bg-white text-gray-600 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
          >
            <Maximize2 size={16} />
          </button>
        )}
      </div>

      <div className="min-w-0 lg:grid lg:grid-cols-[minmax(0,1.35fr)_minmax(280px,0.9fr)] lg:items-start lg:gap-4">
        <div className={`min-w-0 ${mobileTab === 'edit' ? 'block' : 'hidden lg:block'}`}>
          {editor}
        </div>
        <div className={`min-w-0 lg:sticky lg:top-4 ${mobileTab === 'preview' ? 'block' : 'hidden lg:block'}`}>
          <DiscordMessagePreview {...previewProps} onOpenFullscreen={openFullscreen} />
        </div>
      </div>

      {fullscreenOpen &&
        mounted &&
        createPortal(
          <div
            className="fixed inset-0 z-[75] flex items-center justify-center bg-black/50 p-3 backdrop-blur-sm sm:p-6"
            onClick={(e) => {
              if (e.target === e.currentTarget) setFullscreenOpen(false)
            }}
          >
            <div
              role="dialog"
              aria-modal="true"
              aria-label={t('discord_ui.preview_fullscreen_title')}
              className="card-puffy flex max-h-[90vh] w-full max-w-xl flex-col gap-3 p-4 sm:p-5"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 text-sm font-black text-gray-800 dark:text-white">
                  <Eye size={16} className="text-blue-600 dark:text-dream-neon-blue" />
                  <span>{t('discord_ui.preview_fullscreen_title')}</span>
                </span>
                <button
                  type="button"
                  onClick={() => setFullscreenOpen(false)}
                  aria-label={t('common.close')}
                  className="rounded-xl p-1.5 text-gray-500 hover:bg-pastel-blue/15 dark:text-gray-300"
                >
                  <X size={16} />
                </button>
              </div>
              <div className="min-h-0 flex-1 overflow-y-auto">
                <DiscordMessagePreview {...previewProps} />
              </div>
            </div>
          </div>,
          document.body,
        )}
    </div>
  )
}
