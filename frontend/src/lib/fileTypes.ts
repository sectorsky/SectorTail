// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: File name rules used by the file manager.
 * JA: ファイル管理で使う、ファイル名による判定。
 */
const EDITABLE_EXTENSIONS = new Set(['txt', 'json', 'yml', 'yaml', 'properties', 'cfg', 'conf', 'xml', 'toml', 'ini', 'md', 'sh', 'bat', 'log', 'py', 'js', 'ts'])

export function fileExtension(name: string): string {
  return name.split('.').pop()?.toLowerCase() || ''
}

/** EN: Whether the built-in editor can open the file. JA: 内蔵のエディターで開けるか。 */
export function isEditableFile(name: string): boolean {
  return EDITABLE_EXTENSIONS.has(fileExtension(name))
}
