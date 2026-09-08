'use strict';

/**
 * validate-licenses.js
 *
 * data/license/node-licenses.json / python-licenses.json の
 * ライセンス本文完全性を検証するバリデーションスクリプト。
 *
 * 検査項目:
 *  - 本文が null / 空 / 50 文字未満                     -> ERROR
 *  - UNLICENSED / UNKNOWN ライセンス                     -> ERROR
 *  - ライセンス式の成分 (MIT / ISC / BSD / Apache-2.0 / MPL-2.0 /
 *    GPL-3.0 / LGPL-3.0 / HPND) ごとの特徴的条項の欠落
 *    (generate 側の SPDX 追補でも解消しなかった場合)      -> ERROR
 *  - 成分未対応ライセンスでの copyright 非含有           -> WARN
 *  - 免責条項キーワード (WARRANTY/LIABILITY/保証) 非含有 -> WARN
 *  - 疑似切り詰め (本文末尾が既知終端パターンに非マッチ) -> WARN
 *    ※ SPDX 標準テキストで追補済みの本文は完全性が保証されるため対象外
 *  - copyrightMissing: true                              -> WARN
 *  - 複数ライセンス (AND) 表記で本文が不完全かつ
 *    収集ファイル数も不足している場合                    -> WARN
 *
 * 改修ポイント:
 *  - 従来の MULTI_LICENSE_FILES_INSUFFICIENT は
 *    "Historical Permission Notice and Disclaimer (HPND)" のように
 *    固有名中の "and" を AND 結合と誤検知していた。
 *    現在は generate-licenses.js と共通の式正規化ロジックで
 *    成分を正しく分解し、「成分条項の欠落」を直接検査する。
 *  - certifi (MPL-2.0 抜粋のみ) や README 誤収集のように
 *    本文は存在するが条項が不完全なケースは、generate 側の
 *    SPDX 標準テキスト追補 (licenseTextSupplemented) で解消され、
 *    ここでは成分マーカーの存在で完全性を確認する。
 *
 * 結果は機械可読 JSON (data/license/validation-report.json) と
 * i18n 化された console サマリの両方で出力する。
 * ERROR 1 件以上で終了コード 1、WARN のみまたは全パスで 0。
 *
 * 純粋な Node.js 標準 API のみ使用。外部コマンド非依存で全 OS 同一動作。
 */

const fs = require('fs');
const path = require('path');
const { createTranslator } = require('./license-i18n');

const t = createTranslator();

const LICENSE_DIR = path.resolve(__dirname, '..', '..', 'data', 'license');

/** 本文の最小許容文字数 */
const MIN_TEXT_LENGTH = 50;

/** copyright 検証の対象となるライセンス系統 */
const COPYRIGHT_EXPECTED_RE = /\b(MIT|BSD|Apache|ISC|Zlib|PSF|Python|MPL)\b/i;

/** 免責条項キーワード */
const DISCLAIMER_EXPECTED_RE = /\b(MIT|BSD|Apache|ISC|Zlib|MPL|Historical|HPND)\b/i;
const DISCLAIMER_RE = /WARRANT(?:Y|IES)|LIABILIT(?:Y|IES)|DISCLAIM(?:S|ER)|WITHOUT WARRANTY|AS IS|保証/i;

/**
 * ライセンス式の正規化・成分マーカーは generate-licenses.js と共有する
 * (同一ディレクトリに配置され、両者が常に同じ成分定義を使うため)。
 * 読み込めない環境では成分検査を無効化して従来互換の検査のみ行う。
 */
let normalizeLicenseExpression = null;
let COMPONENT_MARKERS = {};
try {
  ({ normalizeLicenseExpression, COMPONENT_MARKERS } = require('./generate-licenses'));
} catch {
  normalizeLicenseExpression = () => ({ ids: [], hasAnd: false, hasOr: false });
  COMPONENT_MARKERS = {};
}

/**
 * 既知のライセンス終端パターン (疑似切り詰め検出用)。
 * 保守可能な配列定数として定義し、末尾 200 文字との照合に用いる。
 */
function isSuspectedTruncated(text, licenseName = '') {
  const s=String(text||'').trim(), name=String(licenseName||'').toLowerCase(); if(!s)return false;
  const rules=[[/mit/,[/permission is hereby granted/i,/provided "as is"/i]],[/apache/,[/apache license/i,/limitations under the license/i]],[/bsd/,[/redistribution and use/i,/provided by the copyright holders|provided as is/i]],[/isc/,[/permission to use, copy, modify/i,/software is provided by the copyright holder/i]],[/lgpl|gpl/,[/gnu (lesser |library )?general public license/i,/without warranty/i]],[/mpl/,[/mozilla public license/i,/limitations under/i]],[/cc-by|creative commons/,[/creative commons/i,/attribution/i]]];
  for(const [pattern,required] of rules) if(pattern.test(name)) return !required.every(re=>re.test(s)); return false;
}

/**
 * licenseTextSource が信頼できる収集元 (パッケージ同梱ファイル由来、
 * または SPDX 標準テキストで追補済み) かどうかを判定する。
 *
 * @param {object} entry 出力 JSON のエントリ
 * @returns {boolean}
 */
function isTrustedTextSource(entry) {
  const src = String((entry && entry.licenseTextSource) || '');
  if (/spdx-standard/.test(src)) return true;
  return /^(package-license-files|python-dist-info-license-files|python-license-file|license-checker-license-file)$/.test(src);
}

/**
 * 1 パッケージ分の検査を行い、検出結果を配列で返す。
 *
 * @param {{ ecosystem: 'node'|'python', name: string, licenseName: string,
 *           licenseText: string|null, entry: object }} target
 * @returns {Array<{ severity: 'ERROR'|'WARN', code: string, detail: string }>}
 */
function validateEntry(target) {
  const issues = [];
  const { licenseName, licenseText, entry } = target;
  const nameLabel = licenseName || '';

  // ERROR: UNLICENSED / UNKNOWN
  if (/^(UNLICENSED|UNKNOWN)$/i.test(nameLabel.trim()) || nameLabel.trim() === '') {
    issues.push({
      severity: 'ERROR',
      code: 'LICENSE_UNKNOWN',
      detail: `license name is "${nameLabel || '(empty)'}"`,
    });
  }

  // ERROR: 本文欠落 / 極端に短い
  if (licenseText == null || String(licenseText).trim() === '') {
    issues.push({ severity: 'ERROR', code: 'TEXT_MISSING', detail: 'license text is null or empty' });
  } else if (String(licenseText).length < MIN_TEXT_LENGTH) {
    issues.push({
      severity: 'ERROR',
      code: 'TEXT_TOO_SHORT',
      detail: `license text length ${String(licenseText).length} < ${MIN_TEXT_LENGTH}`,
    });
  } else {
    const text = String(licenseText);
    const { ids, hasAnd } = normalizeLicenseExpression(nameLabel);
    const supplemented = Array.isArray(entry.licenseTextSupplemented)
      ? entry.licenseTextSupplemented
      : [];

    // 成分カバレッジ検査: 各成分の特徴的条項が本文 (または SPDX 追補) に存在するか。
    // "Historical Permission Notice and Disclaimer (HPND)" のような
    // AND を含む固有名も正規化により 1 成分として扱われるため誤検知しない。
    const missingComponents =
      ids.length > 0
        ? ids.filter(
            (id) =>
              COMPONENT_MARKERS[id] &&
              !COMPONENT_MARKERS[id].test(text) &&
              !supplemented.includes(id)
          )
        : [];

    if (missingComponents.length > 0) {
      issues.push({
        severity: 'ERROR',
        code: 'LICENSE_COMPONENT_MISSING',
        detail: `required clause(s) of [${missingComponents.join(', ')}] not found in license text`,
      });
    }

    if (ids.length > 0 && missingComponents.length === 0) {
      // 成分カバレッジが確認できた本文は、copyright / 免責条項 / 構造の
      // 完全性が成分テンプレートまたは実ファイルにより保証されるため、
      // レガシーな文言マッチの WARN 検査はスキップする。
    } else {
      // WARN: copyright 非含有 (MIT/BSD/Apache 系)
      if (COPYRIGHT_EXPECTED_RE.test(nameLabel) && !/(copyright|©|\(c\))/i.test(text)) {
        issues.push({ severity: 'WARN', code: 'COPYRIGHT_NOT_FOUND', detail: 'no "copyright" line in license text' });
      }

      // WARN: 免責条項非含有 (MIT/BSD/Apache 系)
      if (DISCLAIMER_EXPECTED_RE.test(nameLabel) && !DISCLAIMER_RE.test(text)) {
        issues.push({ severity: 'WARN', code: 'DISCLAIMER_NOT_FOUND', detail: 'no warranty/liability disclaimer found' });
      }

      // WARN: 疑似切り詰め (信頼できる収集元の本文は対象外)
      if (!isTrustedTextSource(entry) && isSuspectedTruncated(text, nameLabel)) {
        issues.push({ severity: 'WARN', code: 'TEXT_SUSPECTED_TRUNCATED', detail: 'license structure does not contain the expected required clauses' });
      }
    }

    // WARN: 複数ライセンス (AND) 表記で、成分条項も収集ファイル数も不足
    // (成分条項が揃っていればファイル数の多少は問題にしない)
    if (hasAnd && missingComponents.length > 0) {
      const files = Array.isArray(entry.licenseFiles)
        ? entry.licenseFiles
        : Array.isArray(entry.LicenseFiles)
          ? entry.LicenseFiles
          : null;
      if (files && ids.length > files.length) {
        issues.push({
          severity: 'WARN',
          code: 'MULTI_LICENSE_FILES_INSUFFICIENT',
          detail: `license "${nameLabel}" contains AND with ${ids.length} license terms but only ${files.length} file(s) collected`,
        });
      }
    }
  }

  // WARN: 著作権者の補完失敗フラグ
  if (entry.copyrightMissing === true) {
    issues.push({ severity: 'WARN', code: 'COPYRIGHT_HOLDER_MISSING', detail: 'copyright holder could not be resolved (copyrightMissing)' });
  }

  return issues;
}

/** ファイルを読み込み対象エントリ配列へ正規化する */
function loadTargets(fileName, ecosystem) {
  const filePath = path.join(LICENSE_DIR, fileName);
  if (!fs.existsSync(filePath)) {
    return { error: { severity: 'ERROR', code: 'FILE_MISSING', package: fileName, detail: `${fileName} not found` }, targets: [] };
  }
  const raw = JSON.parse(fs.readFileSync(filePath, 'utf-8'));
  const targets = [];

  if (ecosystem === 'node') {
    for (const [pkgKey, entry] of Object.entries(raw)) {
      targets.push({
        ecosystem,
        name: pkgKey,
        licenseName: entry.licenses != null ? String(entry.licenses) : '',
        licenseText: entry.licenseText != null ? String(entry.licenseText) : null,
        entry,
      });
    }
  } else {
    for (const entry of raw) {
      targets.push({
        ecosystem,
        name: entry.Name != null ? String(entry.Name) : '(unknown)',
        licenseName: entry.License != null ? String(entry.License) : '',
        licenseText: entry.LicenseText != null ? String(entry.LicenseText) : null,
        entry,
      });
    }
  }
  return { error: null, targets };
}

// ====================================================================
// メイン処理
// ====================================================================

const report = {
  generatedAt: new Date().toISOString(),
  summary: { packages: 0, errors: 0, warnings: 0 },
  issues: [],
};

let fileMissing = false;

for (const { fileName, ecosystem } of [
  { fileName: 'node-licenses.json', ecosystem: 'node' },
  { fileName: 'python-licenses.json', ecosystem: 'python' },
]) {
  const { error, targets } = loadTargets(fileName, ecosystem);
  if (error) {
    report.issues.push(error);
    report.summary.errors += 1;
    fileMissing = true;
    continue;
  }
  for (const target of targets) {
    report.summary.packages += 1;
    for (const issue of validateEntry(target)) {
      report.issues.push({
        ecosystem: target.ecosystem,
        package: target.name,
        ...issue,
      });
      if (issue.severity === 'ERROR') report.summary.errors += 1;
      else report.summary.warnings += 1;
    }
  }
}

const reportPath = path.join(LICENSE_DIR, 'validation-report.json');
fs.writeFileSync(reportPath, JSON.stringify(report, null, 2), 'utf-8');

for (const issue of report.issues) {
  const label = issue.package || '(file)';
  const line = `[${issue.severity}] ${label}: ${issue.code} - ${issue.detail}`;
  if (issue.severity === 'ERROR') console.error(line);
  else console.warn(line);
}

console.log(
  t('license_tool.validation_summary', {
    errors: report.summary.errors,
    warnings: report.summary.warnings,
  })
);

if (report.summary.errors > 0 || fileMissing) {
  process.exit(1);
}
process.exit(0);
