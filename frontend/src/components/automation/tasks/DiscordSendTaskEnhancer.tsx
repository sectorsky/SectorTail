'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Responsive workspace wrapper for automation discord_send tasks pairing template bar + fields with live preview and fullscreen modal.
 * JA: オートメーション discord_send タスク向けにテンプレートバー・入力欄・レスポンシブライブプレビュー・全画面モーダルを統合するラッパー。
 */

import { useMemo } from 'react'

import DiscordResponsiveWorkspace from '@/components/discord/DiscordResponsiveWorkspace'
import DiscordTemplateBar from '@/components/discord/DiscordTemplateBar'
import {
  extractTemplateFromAutomationParams,
  mergeTemplateIntoAutomationParams,
} from '@/lib/discordHelpers'
import type { AutomationTaskItem } from '@/lib/automation/taskTypes'

interface Props {
  task: AutomationTaskItem
  servers: any[]
  onReplaceParams: (nextParams: Record<string, any>) => void
  children: React.ReactNode
}

export default function DiscordSendTaskEnhancer({
  task,
  servers,
  onReplaceParams,
  children,
}: Props) {
  const currentTemplate = useMemo(
    () => extractTemplateFromAutomationParams(task.params),
    [task.params],
  )

  const selectedServer = useMemo(
    () => (task.server_id ? servers.find((s: any) => s.id === task.server_id) : null),
    [servers, task.server_id],
  )

  return (
    <DiscordResponsiveWorkspace
      enableFullscreenModal={true}
      editor={
        <div className="space-y-3">
          <DiscordTemplateBar
            category="automation"
            serverId={task.server_id || undefined}
            currentTemplate={currentTemplate}
            onApply={(tpl) => onReplaceParams(mergeTemplateIntoAutomationParams(task.params, tpl))}
          />
          {children}
        </div>
      }
      previewProps={{
        context: 'automation',
        template: currentTemplate,
        serverName: selectedServer?.display_name || selectedServer?.name,
        serverType: selectedServer?.server_type,
        mcVersion: selectedServer?.bedrock_version || selectedServer?.mc_version,
        serverPort: selectedServer?.port,
        serverIconUrl: selectedServer?.has_custom_icon
          ? `/api/servers/${selectedServer.id}/icon`
          : null,
      }}
    />
  )
}
