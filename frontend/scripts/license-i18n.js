'use strict';

/**
 * license-i18n.js
 *
 * OSS ライセンス抽出ツール群（generate-licenses.js / validate-licenses.js）専用の
 * 小規模 i18n 辞書ローダー。
 *
 * - data/lang/ja_JP.json / data/lang/en_US.json に定義された
 *   `license_tool.*` / `licenses.*` キー範囲のみを読み込む。
 *   既存の lang JSON スキーマには一切変更を加えない（読み取り専用）。
 * - 言語は `LICENSE_TOOL_LANG` 環境変数または `--lang <ja|en>` 引数で切り替える。
 *   既定は `en`。
 * - すべてのファイル IO は明示的に UTF-8 を指定する（Windows cp932 対策）。
 */

const fs = require('fs');
const path = require('path');

/** 言語コード -> lang ファイル名の対応表 */
const LANG_FILES = {
  ja: 'ja_JP.json',
  en: 'en_US.json',
};

/** このツール群が利用する名前空間（トップレベルキー） */
const NAMESPACES = ['license_tool', 'licenses'];

/**
 * 使用言語を決定する。
 * 優先順位: --lang 引数 > LICENSE_TOOL_LANG 環境変数 > 既定 (en)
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
 * 指定言語の辞書を読み込み、`license_tool.*` / `licenses.*` の
 * ドット記法フラットマップを返す。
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
 * 翻訳関数 t(key, vars?) を生成する。
 * vars は `{ count: 3 }` のようなプレースホルダー置換マップ。
 * 辞書値中の `{count}` が `3` に置換される。
 * @returns {(key: string, vars?: Record<string, string|number>) => string}
 */
function createTranslator() {
  const lang = detectLang();
  const dict = loadDict(lang);
  return function t(key, vars) {
    let text = dict[key];
    if (typeof text !== 'string') {
      // 辞書欠落時はキー名をそのまま返す（言語中立フォールバック）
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
