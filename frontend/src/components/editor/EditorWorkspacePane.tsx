'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Monaco editor/diff workspace pane and empty-file fallback view for EditorContainer.
 * JA: EditorContainer 向けの Monaco エディタ・差分ビュー領域およびファイル未選択時の空状態ビュー。
 */

import ConfirmActionModal from '@/components/ConfirmActionModal'

import MonacoDiffWrapper from './MonacoDiffWrapper'
import MonacoEditorWrapper from './MonacoEditorWrapper'

interface EditorWorkspacePaneProps {
  path: string
  content: string
  originalContent: string
  isDark: boolean
  isWrap: boolean
  isReadOnly: boolean
  isDirty: boolean
  showDiff: boolean
  showMinimap: boolean
  showWhitespace: boolean
  diffLabel: string
  backLabel: string
  onChange: (val: string | undefined) => void
  onMount: (editor: any) => void
  onShowDiff: () => void
  onHideDiff: () => void
}

/**
 * EN: Render the active Monaco code/diff editor canvas with floating diff preview toggle controls.
 * JA: アクティブタブの Monaco エディタまたは差分ビュー、およびフローティング切り替えボタンを描画する。
 */
export function EditorWorkspacePane({
  path,
  content,
  originalContent,
  isDark,
  isWrap,
  isReadOnly,
  isDirty,
  showDiff,
  showMinimap,
  showWhitespace,
  diffLabel,
  backLabel,
  onChange,
  onMount,
  onShowDiff,
  onHideDiff,
}: EditorWorkspacePaneProps) {
  return (
    <div className="relative min-h-0 flex-1 p-2 sm:p-4">
      {showDiff ? (
        <MonacoDiffWrapper path={path} original={originalContent} modified={content} isDark={isDark} />
      ) : (
        <MonacoEditorWrapper
          path={path}
          content={content}
          isDark={isDark}
          isWrap={isWrap}
          isReadOnly={isReadOnly}
          showMinimap={showMinimap}
          showWhitespace={showWhitespace}
          onChange={onChange}
          onMount={onMount}
        />
      )}

      {isDirty && !showDiff && (
        <button
          type="button"
          onClick={onShowDiff}
          className={`absolute bottom-6 z-10 rounded-full bg-pastel-blue px-4 py-2 text-xs font-bold text-blue-800 shadow-puffy transition-transform hover:scale-105 dark:bg-dream-surface dark:text-blue-200 ${showMinimap ? 'right-28' : 'right-6'}`}
        >
          {diffLabel}
        </button>
      )}
      {showDiff && (
        <button
          type="button"
          onClick={onHideDiff}
          className="absolute bottom-6 right-8 z-10 rounded-full bg-gray-800 dark:bg-dream-surface px-4 py-2 text-xs font-bold text-white shadow-puffy transition-transform hover:scale-105"
        >
          {backLabel}
        </button>
      )}
    </div>
  )
}

interface EditorEmptyStateProps {
  logoAlt: string
  emptyMessage: string
  backLabel: string
  onBack: () => void
}

/**
 * EN: Render empty state when no open file tab is active in the editor container.
 * JA: エディタコンテナにアクティブなタブが存在しない場合の空状態案内を描画する。
 */
export function EditorEmptyState({ logoAlt, emptyMessage, backLabel, onBack }: EditorEmptyStateProps) {
  return (
    <div className="flex flex-1 flex-col items-center justify-center text-gray-400 dark:text-gray-500">
      <img src="/images/logo.svg" alt={logoAlt} className="mb-4 h-16 w-16 opacity-20" />
      <p className="font-bold">{emptyMessage}</p>
      <button
        type="button"
        onClick={onBack}
        className="mt-4 rounded-xl border-2 border-pastel-blue/30 dark:border-dream-border px-4 py-2 text-sm font-bold text-gray-600 dark:text-gray-300 transition-colors hover:bg-pastel-blue/10 dark:hover:bg-dream-surface"
      >
        {backLabel}
      </button>
    </div>
  )
}

interface EditorBulkCloseModalProps {
  open: boolean
  title: string
  description: string
  confirmLabel: string
  onCancel: () => void
  onConfirm: () => void
}

/**
 * EN: Render confirmation modal warning about unsaved dirty tabs prior to bulk tab closure.
 * JA: 一括タブ閉じ操作の前に未保存タブの変更破棄を確認するモーダルを描画する。
 */
export function EditorBulkCloseModal({
  open,
  title,
  description,
  confirmLabel,
  onCancel,
  onConfirm,
}: EditorBulkCloseModalProps) {
  return (
    <ConfirmActionModal
      open={open}
      tone="warning"
      title={title}
      description={description}
      confirmLabel={confirmLabel}
      onCancel={onCancel}
      onConfirm={onConfirm}
    />
  )
}
