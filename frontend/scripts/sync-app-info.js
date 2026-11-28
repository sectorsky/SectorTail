#!/usr/bin/env node
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Script to synchronize metadata from Single Source of Truth (data/app-info.json)
 *     to frontend generated module, package manifests, and pyproject.toml.
 * JA: Single Source of Truth (data/app-info.json) から
 *     フロントエンド用静的モジュール・パッケージマニフェスト・pyproject.toml を自動同期するスクリプト。
 */

'use strict'

const fs = require('fs')
const path = require('path')

// EN: Paths to the source SSOT file and dependent target files.
// JA: 正本となるSSOTファイルパスおよび同期先となるターゲットファイルパス群。
const ROOT_DIR = path.resolve(__dirname, '..', '..')
const SOURCE_PATH = path.resolve(ROOT_DIR, 'data', 'app-info.json')
const TARGET_PATH = path.resolve(__dirname, '..', 'src', 'lib', 'appInfo.generated.json')
const PACKAGE_JSON_PATH = path.resolve(__dirname, '..', 'package.json')
const PACKAGE_LOCK_PATH = path.resolve(__dirname, '..', 'package-lock.json')
const MANIFEST_JSON_PATH = path.resolve(__dirname, '..', 'public', 'manifest.json')
const PYPROJECT_PATH = path.resolve(ROOT_DIR, 'pyproject.toml')

/**
 * EN: Synchronize a JSON file on disk only when its serialized content changes.
 * JA: シリアライズ後の内容に変化がある場合のみディスク上のJSONファイルを更新する。
 *
 * @param {string} filePath Target file path.
 * @param {object} obj JSON object to serialize.
 */
function writeJsonIfChanged(filePath, obj) {
  const formatted = JSON.stringify(obj, null, 2) + '\n'
  if (fs.existsSync(filePath)) {
    const current = fs.readFileSync(filePath, 'utf-8')
    if (current === formatted) {
      return
    }
  }
  fs.writeFileSync(filePath, formatted, 'utf-8')
}

/**
 * EN: Read app-info.json, validate required fields, and synchronize all dependent files.
 * JA: app-info.json を読み込み、必須フィールドを検証した上で全依存ファイルへ同期する。
 *
 * @returns {object} Parsed app metadata object.
 */
function syncAppInfo() {
  if (!fs.existsSync(SOURCE_PATH)) {
    throw new Error(`[sync-app-info] Source app-info.json not found at ${SOURCE_PATH}`)
  }

  let raw
  try {
    raw = fs.readFileSync(SOURCE_PATH, 'utf-8')
    // EN: Strip UTF-8 BOM if present to ensure proper JSON parsing.
    // JA: 正常なJSON解析を保証するため、存在する場合はUTF-8のBOMを除去する。
    if (raw.charCodeAt(0) === 0xfeff) {
      raw = raw.slice(1)
    }
  } catch (err) {
    throw new Error(`[sync-app-info] Failed to read ${SOURCE_PATH}: ${err.message}`)
  }

  let data
  try {
    data = JSON.parse(raw)
  } catch (err) {
    throw new Error(`[sync-app-info] Failed to parse JSON from ${SOURCE_PATH}: ${err.message}`)
  }

  // EN: Validate that mandatory SSOT fields exist in app-info.json.
  // JA: app-info.json に必須のSSOTフィールドが存在することを検証する。
  const required = ['name', 'version', 'logo', 'copyright', 'license']
  for (const field of required) {
    if (!data[field]) {
      throw new Error(`[sync-app-info] Missing required field "${field}" in ${SOURCE_PATH}`)
    }
  }

  const targetDir = path.dirname(TARGET_PATH)
  if (!fs.existsSync(targetDir)) {
    fs.mkdirSync(targetDir, { recursive: true })
  }

  writeJsonIfChanged(TARGET_PATH, data)

  // EN: Synchronize version and SPDX license in frontend/package.json.
  // JA: frontend/package.json のバージョンとSPDXライセンス識別子を同期する。
  if (fs.existsSync(PACKAGE_JSON_PATH)) {
    const pkg = JSON.parse(fs.readFileSync(PACKAGE_JSON_PATH, 'utf-8'))
    pkg.version = data.version
    if (data.license && data.license.spdx) {
      pkg.license = data.license.spdx
    }
    writeJsonIfChanged(PACKAGE_JSON_PATH, pkg)
  }

  // EN: Synchronize root package version and license in frontend/package-lock.json.
  // JA: frontend/package-lock.json のルートパッケージバージョンとライセンスを同期する。
  if (fs.existsSync(PACKAGE_LOCK_PATH)) {
    const lock = JSON.parse(fs.readFileSync(PACKAGE_LOCK_PATH, 'utf-8'))
    lock.version = data.version
    if (lock.packages && lock.packages['']) {
      lock.packages[''].version = data.version
      if (data.license && data.license.spdx) {
        lock.packages[''].license = data.license.spdx
      }
    }
    writeJsonIfChanged(PACKAGE_LOCK_PATH, lock)
  }

  // EN: Synchronize PWA manifest name fields in frontend/public/manifest.json.
  // JA: frontend/public/manifest.json のPWAアプリケーション名称を同期する。
  if (fs.existsSync(MANIFEST_JSON_PATH)) {
    const manifest = JSON.parse(fs.readFileSync(MANIFEST_JSON_PATH, 'utf-8'))
    manifest.name = data.name
    manifest.short_name = data.name
    writeJsonIfChanged(MANIFEST_JSON_PATH, manifest)
  }

  // EN: Synchronize project.version in pyproject.toml.
  // JA: pyproject.toml の project.version を正本バージョンに同期する。
  if (fs.existsSync(PYPROJECT_PATH)) {
    const rawToml = fs.readFileSync(PYPROJECT_PATH, 'utf-8')
    const updatedToml = rawToml.replace(
      /^version\s*=\s*"[^"]*"/m,
      `version = "${data.version}"`
    )
    if (updatedToml !== rawToml) {
      fs.writeFileSync(PYPROJECT_PATH, updatedToml, 'utf-8')
    }
  }

  console.log(
    `[sync-app-info] Successfully synced app-info.json -> ${path.relative(process.cwd(), TARGET_PATH)} (version: ${data.version})`
  )
  return data
}

if (require.main === module) {
  try {
    syncAppInfo()
  } catch (err) {
    console.error(err.message)
    process.exit(1)
  }
}

module.exports = { syncAppInfo, SOURCE_PATH, TARGET_PATH }
