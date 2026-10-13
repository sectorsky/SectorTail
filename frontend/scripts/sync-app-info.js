#!/usr/bin/env node
/**
 * sync-app-info.js
 * ---------------------------------------------------------------
 * Single Source of Truth (data/app-info.json) から
 * フロントエンド用静的モジュール (frontend/src/lib/appInfo.generated.json)
 * を自動生成・同期するスクリプト。
 * ---------------------------------------------------------------
 */

'use strict'

const fs = require('fs')
const path = require('path')

const SOURCE_PATH = path.resolve(__dirname, '..', '..', 'data', 'app-info.json')
const TARGET_PATH = path.resolve(__dirname, '..', 'src', 'lib', 'appInfo.generated.json')

function syncAppInfo() {
  if (!fs.existsSync(SOURCE_PATH)) {
    throw new Error(`[sync-app-info] Source app-info.json not found at ${SOURCE_PATH}`)
  }

  let raw
  try {
    raw = fs.readFileSync(SOURCE_PATH, 'utf-8')
    // Remove UTF-8 BOM if present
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

  // Basic validation of required SSOT fields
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
