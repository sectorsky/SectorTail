'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server icon management card providing 64x64 canvas center-crop resizing, upload, and deletion.
 * JA: 64x64 Canvas 中央クロップ自動リサイズ、アップロード、および削除を提供するサーバーアイコン管理カード。
 */

import React, { useRef, useState, useEffect } from 'react'
import { Image as ImageIcon, Upload, Trash2, CheckCircle2 } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { uploadServerIcon, deleteServerIcon } from '@/lib/api'
import { resizeImageToPngBlob } from '@/lib/imageResizer'
import ServerIcon from '@/components/server/ServerIcon'

interface Props {
  serverId: string
  serverType: string
  hasCustomIcon: boolean
  canWriteSettings: boolean
  onIconChanged: (hasCustom: boolean) => void
}

export default function ServerIconUploaderCard({
  serverId,
  serverType,
  hasCustomIcon,
  canWriteSettings,
  onIconChanged,
}: Props) {
  const { t } = useI18n()
  const fileInputRef = useRef<HTMLInputElement>(null)

  const [refreshKey, setRefreshKey] = useState(0)
  const [selectedBlob, setSelectedBlob] = useState<Blob | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [isProcessing, setIsProcessing] = useState(false)
  const [isUploading, setIsUploading] = useState(false)
  const [isDeleting, setIsDeleting] = useState(false)
  const [isDragging, setIsDragging] = useState(false)

  // EN: Clean up preview object URL on unmount or when selected blob changes.
  // JA: コンポーネントアンマウント時および選択画像変更時にプレビュー用 Object URL を解放。
  useEffect(() => {
    return () => {
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl)
      }
    }
  }, [previewUrl])

  // EN: Process an arbitrary user-selected image file into a 64x64 PNG Blob with center cropping.
  // JA: ユーザーが選択した任意の画像ファイルを中央クロップによる 64x64 PNG Blob へ変換。
  const processImageFile = async (file: File) => {
    if (!file || !file.type.startsWith('image/')) {
      toast.error(t('server_settings.icon_invalid'))
      return
    }

    setIsProcessing(true)
    try {
      const blob = await resizeImageToPngBlob(file, { size: 64 })
      if (previewUrl) URL.revokeObjectURL(previewUrl)
      const url = URL.createObjectURL(blob)
      setSelectedBlob(blob)
      setPreviewUrl(url)
    } catch {
      toast.error(t('server_settings.icon_invalid'))
    } finally {
      setIsProcessing(false)
    }
  }

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (file) void processImageFile(file)
  }

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault()
    e.stopPropagation()
    if (!canWriteSettings) return
    setIsDragging(true)
  }

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(false)
  }

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(false)
    if (!canWriteSettings) return
    const file = e.dataTransfer.files?.[0]
    if (file) void processImageFile(file)
  }

  // EN: Upload resized 64x64 PNG to server directory and refresh preview key.
  // JA: リサイズ済み 64x64 PNG をサーバーディレクトリへアップロードしプレビューを更新。
  const handleUpload = async () => {
    if (!selectedBlob || !canWriteSettings || isUploading) return
    setIsUploading(true)
    try {
      await uploadServerIcon(serverId, selectedBlob)
      toast.success(t('server_settings.icon_uploaded'))
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl)
        setPreviewUrl(null)
      }
      setSelectedBlob(null)
      setRefreshKey((k) => k + 1)
      onIconChanged(true)
    } catch {
      toast.error(t('server_settings.icon_failed'))
    } finally {
      setIsUploading(false)
    }
  }

  // EN: Delete custom server-icon.png file restoring the edition default SVG icon.
  // JA: カスタム server-icon.png を削除し、エディション規定の SVG アイコンへ復元。
  const handleDelete = async () => {
    if (!hasCustomIcon || !canWriteSettings || isDeleting) return
    setIsDeleting(true)
    try {
      await deleteServerIcon(serverId)
      toast.success(t('server_settings.icon_deleted'))
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl)
        setPreviewUrl(null)
      }
      setSelectedBlob(null)
      setRefreshKey((k) => k + 1)
      onIconChanged(false)
    } catch {
      toast.error(t('server_settings.icon_failed'))
    } finally {
      setIsDeleting(false)
    }
  }

  const isBusy = isProcessing || isUploading || isDeleting

  return (
    <div className="card-puffy p-6 space-y-4">
      <h2 className="font-black text-gray-800 dark:text-white text-xl flex items-center gap-2">
        <ImageIcon size={20} className="text-pastel-blue" />
        {t('server_settings.icon_title')}
      </h2>
      <p className="text-xs text-gray-500 dark:text-gray-400">
        {t('server_settings.icon_desc')}
      </p>

      {/* EN: Current icon and new crop preview layout. / JA: 現在のアイコンと新規クロッププレビューの並列表示。 */}
      <div className="flex flex-wrap items-center gap-6 p-4 rounded-2xl bg-pastel-blue/10 dark:bg-dream-surface/60 border border-pastel-blue/20 dark:border-dream-border">
        <div className="flex items-center gap-3">
          <ServerIcon
            server={{ id: serverId, server_type: serverType as any, has_custom_icon: hasCustomIcon }}
            refreshKey={refreshKey}
            size={64}
            className="rounded-2xl shadow-sm"
          />
          <div>
            <span className="text-xs font-bold text-gray-700 dark:text-gray-200 block">
              {t('server_settings.icon_current_label')}
            </span>
            <span className="text-[11px] text-gray-500 dark:text-gray-400">
              {hasCustomIcon
                ? t('server_settings.icon_status_custom')
                : t('server_settings.icon_status_default')}
            </span>
          </div>
        </div>

        {previewUrl && (
          <div className="flex items-center gap-3 border-l-2 border-pastel-blue/30 dark:border-dream-border pl-6">
            <div className="w-16 h-16 rounded-2xl overflow-hidden border-2 border-emerald-400 bg-black/10 flex-shrink-0 flex items-center justify-center">
              <img
                src={previewUrl}
                alt="64x64 Preview"
                width={64}
                height={64}
                className="w-full h-full object-cover"
              />
            </div>
            <div>
              <span className="text-xs font-bold text-emerald-600 dark:text-emerald-400 flex items-center gap-1">
                <CheckCircle2 size={13} />
                {t('server_settings.icon_preview_ready')}
              </span>
              <span className="text-[11px] text-gray-500 dark:text-gray-400 block">
                64 × 64 PNG (Auto-crop)
              </span>
            </div>
          </div>
        )}
      </div>

      {/* EN: Drag and drop file select dropzone. / JA: ドラッグ＆ドロップ対応ファイル選択ゾーン。 */}
      {canWriteSettings && (
        <div
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current?.click()}
          className={`border-2 border-dashed rounded-2xl p-5 text-center cursor-pointer transition ${
            isDragging
              ? 'border-pastel-blue bg-pastel-blue/10 dark:bg-dream-surface'
              : 'border-pastel-blue/40 dark:border-dream-border hover:border-pastel-blue bg-white/50 dark:bg-dream-surface/40'
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            onChange={handleFileChange}
            className="hidden"
          />
          <Upload size={24} className="mx-auto text-pastel-blue mb-1" />
          <p className="text-xs font-bold text-gray-700 dark:text-gray-200">
            {t('server_settings.icon_drop_hint')}
          </p>
          <p className="text-[11px] text-gray-400 dark:text-gray-500 mt-0.5">
            {t('server_settings.icon_format_note')}
          </p>
        </div>
      )}

      {/* EN: Action button bar for uploading and deleting icons. / JA: アイコンのアップロード・削除ボタン列。 */}
      {canWriteSettings && (
        <div className="flex flex-wrap items-center gap-3 pt-1">
          {selectedBlob && (
            <button
              type="button"
              onClick={handleUpload}
              disabled={isBusy}
              className="btn-puffy px-5 py-2 text-sm font-bold text-gray-800 flex items-center gap-2 disabled:opacity-50"
            >
              <Upload size={15} />
              {isUploading
                ? t('server_settings.icon_uploading')
                : t('server_settings.icon_upload_btn')}
            </button>
          )}

          {selectedBlob && (
            <button
              type="button"
              onClick={() => {
                if (previewUrl) URL.revokeObjectURL(previewUrl)
                setPreviewUrl(null)
                setSelectedBlob(null)
              }}
              disabled={isBusy}
              className="px-4 py-2 text-xs font-bold rounded-2xl border border-gray-300 dark:border-dream-border text-gray-600 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-dream-surface disabled:opacity-50"
            >
              {t('common.cancel')}
            </button>
          )}

          {hasCustomIcon && !selectedBlob && (
            <button
              type="button"
              onClick={handleDelete}
              disabled={isBusy}
              className="btn-puffy btn-puffy-danger px-4 py-2 text-xs font-bold text-white flex items-center gap-1.5 disabled:opacity-50"
            >
              <Trash2 size={14} />
              {isDeleting
                ? t('server_settings.icon_deleting')
                : t('server_settings.icon_delete_btn')}
            </button>
          )}
        </div>
      )}
    </div>
  )
}
