#!/usr/bin/env node
/**
 * EN: Script to synchronize metadata from Single Source of Truth (data/app-info.json)
 *     to frontend generated module (frontend/src/lib/appInfo.generated.json).
 * JA: Single Source of Truth (data/app-info.json) から
 *     フロントエンド用静的モジュール (frontend/src/lib/appInfo.generated.json)
 *     を自動生成・同期するスクリプト。
 */

'use strict'

const fs = require('fs')
const path = require('path')

// EN: Paths to the source SSOT file and the target generated JSON file.
// JA: 正本となるSSOTファイルパスおよび生成先となるターゲットJSONパス。
const SOURCE_PATH = path.resolve(__dirname, '..', '..', 'data', 'app-info.json')
const TARGET_PATH = path.resolve(__dirname, '..', 'src', 'lib', 'appInfo.generated.json')

/**
 * EN: Read app-info.json, validate required fields, and write to generated module.
 * JA: app-info.json を読み込み、必須フィールドを検証した上で生成先モジュールへ書き出す。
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

  const formatted = JSON.stringify(data, null, 2) + '\n'
  fs.writeFileSync(TARGET_PATH, formatted, 'utf-8')
  console.log(`[sync-app-info] Successfully synced app-info.json -> ${path.relative(process.cwd(), TARGET_PATH)} (version: ${data.version})`)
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
