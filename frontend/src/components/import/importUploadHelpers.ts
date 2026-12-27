// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shared upload import form state defaults and error parser helpers.
 * JA: アップロードインポートの既定フォーム状態およびエラー解析ヘルパー群。
 */

export interface UploadImportFormState {
  name: string
  display_name: string
  server_type: string
  mc_version: string
  java_version: string
  max_memory: string
  min_memory: string
  port: string
  port_secondary: string
}

export const DEFAULT_UPLOAD_FORM: UploadImportFormState = {
  name: '',
  display_name: '',
  server_type: 'vanilla',
  mc_version: '',
  java_version: '',
  max_memory: '2G',
  min_memory: '1G',
  port: '',
  port_secondary: '',
}

export function mergeUploadFormFromSessionData(
  prev: UploadImportFormState,
  data: any,
): UploadImportFormState {
  const newName = data.suggested_name || data.target_server_name
  const newPort = data.suggested_port ?? data.assigned_port
  return {
    ...prev,
    name: newName || prev.name,
    display_name: data.display_name || newName || prev.display_name,
    server_type: String(data.config?.server_type || prev.server_type || 'vanilla'),
    mc_version: String(data.config?.mc_version || ''),
    java_version: String(data.config?.java_version || ''),
    port: newPort != null ? String(newPort) : prev.port,
    port_secondary: data.port_secondary != null ? String(data.port_secondary) : prev.port_secondary,
  }
}
