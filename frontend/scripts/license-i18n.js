'use strict';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Minimal i18n dictionary loader for OSS license tools (generate-licenses.js / validate-licenses.js).
 * JA: OSS ライセンス抽出ツール群（generate-licenses.js / validate-licenses.js）専用の小規模 i18n 辞書ローダー。
 *
 * EN:
 *  - Loads exclusively from `license_tool.*` and `licenses.*` sections in data/lang/ja_JP.json and en_US.json.
 *  - Preserves existing lang JSON schemas without mutation (read-only access).
 *  - Language can be switched via `LICENSE_TOOL_LANG` environment variable or `--lang <ja|en>` CLI argument (default: `en`).
 *  - All file IO explicitly specifies UTF-8 encoding across Windows, POSIX, and Android Termux.
 * JA:
 *  - data/lang/ja_JP.json / data/lang/en_US.json に定義された `license_tool.*` / `licenses.*` キー範囲のみを読み込む。
 *  - 既存の lang JSON スキーマには一切変更を加えない（読み取り専用）。
 *  - 言語は `LICENSE_TOOL_LANG` 環境変数または `--lang <ja|en>` 引数で切り替える（既定: `en`）。
 *  - すべてのファイル IO は明示的に UTF-8 を指定する（Windows cp932 対策）。
 */

const fs = require('fs');
const path = require('path');

/**
 * EN: Mapping of language code to translation dictionary filename.
 * JA: 言語コードから翻訳辞書ファイル名への対応表。
 */
const LANG_FILES = {
  ja: 'ja_JP.json',
  en: 'en_US.json',
};

/**
 * EN: Top-level namespaces consumed by the license tools.
 * JA: このツール群が利用する名前空間（トップレベルキー）。
 */
const NAMESPACES = ['license_tool', 'licenses'];

/**
 * EN: Determine active language based on CLI arguments, environment variable, or default fallback.
 * JA: CLI引数、環境変数、またはデフォルト値に基づきアクティブな言語を決定する。
 *
 * @returns {'ja'|'en'}
 */
function detectLang() {
  let lang = process.env.LICENSE_TOOL_LANG || '';
  const argIdx = process.argv.findIndex((a) => a === '--lang');
  if (argIdx !== -1 && process.argv[argIdx + 1]) {
    lang = process.argv[argIdx + 1];
  }
  lang = String(lang).trim().toLowerCase();
  if (lang.startsWith('ja')) return 'ja';
  return 'en';
}

/**
 * EN: Read dictionary file for specified language and build flat key-value map.
 * JA: 指定言語の辞書ファイルを読み込み、ドット記法のフラットマップを構築する。
 *
 * @param {'ja'|'en'} lang
 * @returns {Record<string, string>}
 */
function loadDict(lang) {
  const file = path.resolve(__dirname, '..', '..', 'data', 'lang', LANG_FILES[lang]);
  const raw = JSON.parse(fs.readFileSync(file, 'utf-8'));
  const flat = {};
  for (const ns of NAMESPACES) {
    const section = raw[ns];
    if (section && typeof section === 'object') {
      for (const [key, value] of Object.entries(section)) {
        if (typeof value === 'string') {
          flat[`${ns}.${key}`] = value;
        }
      }
    }
  }
  return flat;
}

/**
 * EN: Create a translation helper function `t(key, vars?)` with variable interpolation.
 * JA: 変数置換に対応した翻訳関数 `t(key, vars?)` を生成する。
 *
 * @returns {(key: string, vars?: Record<string, string|number>) => string}
 */
function createTranslator() {
  const lang = detectLang();
  const dict = loadDict(lang);
  return function t(key, vars) {
    let text = dict[key];
    if (typeof text !== 'string') {
      // EN: Fallback to the raw key string if translation key is missing.
      // JA: 辞書にキーが存在しない場合はキー名をそのまま返す。
      return key;
    }
    if (vars) {
      for (const [name, value] of Object.entries(vars)) {
        text = text.split(`{${name}}`).join(String(value));
      }
    }
    return text;
  };
}

module.exports = { createTranslator };
