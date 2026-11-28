// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Archive file format detection and batch extractability validation utilities.
 * JA: アーカイブファイル形式判定および一括解凍可否検証ユーティリティ。
 */

/**
 * ファイル名が「解凍可能なアーカイブ」拡張子を持つか判定する。
 * バックエンドの extract API が対応している拡張子と揃える。
 */
export function isExtractableArchive(name: string | undefined | null): boolean {
  if (!name) return false
  return /\.(zip|tar\.gz|tgz|7z|rar)$/i.test(name)
}

/**
 * EN: Verify whether all paths in given array are extractable archive formats.
 * JA: 指定されたパス配列のすべてのファイルが解凍可能なアーカイブ形式であるかを検証する。
 */
export function areAllExtractable(paths: string[]): boolean {
  if (!paths || paths.length === 0) return false
  return paths.every(p => {
    const name = p.split('/').pop() || ''
    return isExtractableArchive(name)
  })
}
