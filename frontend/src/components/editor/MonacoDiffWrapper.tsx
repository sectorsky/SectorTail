'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Monaco side-by-side diff editor wrapper highlighting modifications against saved file content.
 * JA: 保存済みファイル内容との差分をハイライト表示する Monaco 差分エディタラッパーコンポーネント。
 */
import { DiffEditor } from '@monaco-editor/react'
import { useMonacoTheme, registerMonacoCustomThemes } from '@/hooks/useMonacoTheme'
import { getLanguageFromPath } from '@/lib/editorUtils'
import LoadingSpinner from '@/components/LoadingSpinner'

/**
 * EN: Props for MonacoDiffWrapper component.
 * JA: MonacoDiffWrapper コンポーネントのプロパティ定義。
 */
interface Props {
  path: string
  original: string
  modified: string
  isDark: boolean
}

export default function MonacoDiffWrapper({ path, original, modified, isDark }: Props) {
  useMonacoTheme(isDark)
  const language = getLanguageFromPath(path)

  const handleBeforeMount = (monacoInstance: any) => {
    registerMonacoCustomThemes(monacoInstance, isDark)
  }

  return (
    <div className="w-full h-full rounded-3xl overflow-hidden shadow-puffy border-2 border-pastel-blue/30 dark:border-dream-border bg-white dark:bg-dream-surface p-1 sm:p-2">
      <DiffEditor
        height="100%"
        language={language}
        original={original}
        modified={modified}
        theme={isDark ? 'yumekawa-dark' : 'yumekawa-light'}
        beforeMount={handleBeforeMount}
        options={{
          readOnly: true,
          renderSideBySide: true,
          minimap: { enabled: false },
          fontSize: 13,
          fontFamily: "'Fira Code', 'Consolas', monospace",
          lineHeight: 22,
          padding: { top: 16, bottom: 16 },
          scrollBeyondLastLine: false,
        }}
        loading={
          <div className="flex items-center justify-center h-full w-full bg-transparent">
            <LoadingSpinner hideText />
          </div>
        }
      />
    </div>
  )
}
