'use strict';

/**
 * EN: License text completeness validation script for SectorTail OSS dependencies.
 *     Inspects data/license/node-licenses.json and python-licenses.json.
 * JA: SectorTail OSS 依存パッケージのライセンス本文完全性を検証するバリデーションスクリプト。
 *     data/license/node-licenses.json および python-licenses.json を検査する。
 *
 * Verification rules / 検査項目:
 *  - Text is null / empty / shorter than 50 chars          -> ERROR
 *  - UNLICENSED / UNKNOWN license designation             -> ERROR
 *  - Missing required characteristic clauses per SPDX ID   -> ERROR
 *  - Missing copyright notice in permissive licenses       -> WARN
 *  - Missing disclaimer keywords (WARRANTY / LIABILITY)    -> WARN
 *  - Suspected truncation at text boundary                 -> WARN
 *  - Unresolved copyright holder flag                      -> WARN
 *  - Multi-license (AND) insufficient text representation  -> WARN
 *
 * Design rationale / 設計意図:
 *  - Normalizes compound license expressions to prevent false flags on names with 'and' (e.g. HPND).
 *  - Verifies presence of SPDX standard clauses supplemented by generate-licenses.js.
 *  - Generates machine-readable validation-report.json and localized console summary.
 *  - Operates using Node.js standard runtime APIs without external CLI dependencies.
 */

const fs = require('fs');
const path = require('path');
const { createTranslator } = require('./license-i18n');

const t = createTranslator();

const LICENSE_DIR = path.resolve(__dirname, '..', '..', 'data', 'license');

/**
 * EN: Minimum acceptable character length for a valid license text block.
 * JA: 有効なライセンス本文として許容される最小文字数。
 */
const MIN_TEXT_LENGTH = 50;

/**
 * EN: Regular expression to identify licenses where copyright notice is strictly expected.
 * JA: 著作権表示（copyright）の記載が期待されるライセンス系統を識別する正規表現。
 */
const COPYRIGHT_EXPECTED_RE = /\b(MIT|BSD|Apache|ISC|Zlib|PSF|Python|MPL)\b/i;

/**
 * EN: Regular expression to identify licenses and keywords for warranty/liability disclaimers.
 * JA: 免責条項（WARRANTY / LIABILITY）の記載が期待されるライセンス系統と免責文言の正規表現。
 */
const DISCLAIMER_EXPECTED_RE = /\b(MIT|BSD|Apache|ISC|Zlib|MPL|Historical|HPND)\b/i;
const DISCLAIMER_RE = /WARRANT(?:Y|IES)|LIABILIT(?:Y|IES)|DISCLAIM(?:S|ER)|WITHOUT WARRANTY|AS IS|保証/i;

/**
 * EN: Share normalized expression parser and component markers with generate-licenses.js.
 * JA: generate-licenses.js と式正規化ロジックおよび成分マーカー定義を共有する。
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
 * EN: Determine whether license text appears abruptly truncated against known terminal patterns.
 * JA: 既知の条項終端パターンに照らし、本文が途中で切り詰められている疑いがあるかを判定する。
 *
 * @param {string} text Raw license text.
 * @param {string} licenseName SPDX or package license identifier.
 * @returns {boolean} True if the text appears incomplete or prematurely truncated.
 */
function isSuspectedTruncated(text, licenseName = '') {
  const s = String(text || '').trim();
  const name = String(licenseName || '').toLowerCase();
  if (!s) return false;
  const rules = [
    [/mit/, [/permission is hereby granted/i, /provided "as is"/i]],
    [/apache/, [/apache license/i, /limitations under the license/i]],
    [/bsd/, [/redistribution and use/i, /provided by the copyright holders|provided as is/i]],
    [/isc/, [/permission to use, copy, modify/i, /software is provided by the copyright holder/i]],
    [/lgpl|gpl/, [/gnu (lesser |library )?general public license/i, /without warranty/i]],
    [/mpl/, [/mozilla public license/i, /limitations under/i]],
    [/cc-by|creative commons/, [/creative commons/i, /attribution/i]],
  ];
  for (const [pattern, required] of rules) {
    if (pattern.test(name)) return !required.every((re) => re.test(s));
  }
  return false;
}

/**
 * EN: Check whether the entry source is trusted (package-bundled file or SPDX canonical supplement).
 * JA: エントリのライセンス本文が信頼できる収集元（同梱ファイルまたはSPDX正典追補）であるかを判定する。
 *
 * @param {object} entry Extracted package metadata entry.
 * @returns {boolean} True if the source guarantees full legal text integrity.
 */
function isTrustedTextSource(entry) {
  const src = String((entry && entry.licenseTextSource) || '');
  if (/spdx-standard/.test(src)) return true;
  return /^(package-license-files|python-dist-info-license-files|python-license-file|license-checker-license-file)$/.test(src);
}

/**
 * EN: Audit a single package dependency entry for legal text completeness.
 * JA: 1パッケージ分の依存エントリについて法的条項の完全性を監査する。
 *
 * @param {{ ecosystem: 'node'|'python', name: string, licenseName: string,
 *           licenseText: string|null, entry: object }} target
 * @returns {Array<{ severity: 'ERROR'|'WARN', code: string, detail: string }>} List of detected issues.
 */
function validateEntry(target) {
  const issues = [];
  const { licenseName, licenseText, entry } = target;
  const nameLabel = licenseName || '';

  // EN: Flag invalid or unresolved UNLICENSED / UNKNOWN licenses.
  // JA: 未解決または無許可の UNLICENSED / UNKNOWN ライセンスをエラー判定。
  if (/^(UNLICENSED|UNKNOWN)$/i.test(nameLabel.trim()) || nameLabel.trim() === '') {
    issues.push({
      severity: 'ERROR',
      code: 'LICENSE_UNKNOWN',
      detail: `license name is "${nameLabel || '(empty)'}"`,
    });
  }

  // EN: Flag completely missing or extremely short license text.
  // JA: 本文の完全欠落または極端に短いテキストをエラー判定。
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

    // EN: Verify that required clauses for each compound SPDX component exist in text or supplements.
    // JA: 複合ライセンスの各成分について必要な特徴的条項が本文または追補に含まれているかを検証する。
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
      // EN: When all canonical clauses are covered, skip heuristic warning checks.
      // JA: すべての正典条項の網羅が確認された場合は、経験則による警告チェックをスキップする。
    } else {
      // EN: Warn if copyright line is absent in permissive licenses.
      // JA: 寛容型ライセンスにおいて copyright 行が欠落している場合に警告。
      if (COPYRIGHT_EXPECTED_RE.test(nameLabel) && !/(copyright|©|\(c\))/i.test(text)) {
        issues.push({ severity: 'WARN', code: 'COPYRIGHT_NOT_FOUND', detail: 'no "copyright" line in license text' });
      }

      // EN: Warn if warranty/liability disclaimer is absent.
      // JA: 免責条項キーワードが含まれていない場合に警告。
      if (DISCLAIMER_EXPECTED_RE.test(nameLabel) && !DISCLAIMER_RE.test(text)) {
        issues.push({ severity: 'WARN', code: 'DISCLAIMER_NOT_FOUND', detail: 'no warranty/liability disclaimer found' });
      }

      // EN: Warn if text appears truncated (untrusted text sources only).
      // JA: 本文終端が切り詰められている疑いがある場合に警告 (信頼できる追補元は除外)。
      if (!isTrustedTextSource(entry) && isSuspectedTruncated(text, nameLabel)) {
        issues.push({ severity: 'WARN', code: 'TEXT_SUSPECTED_TRUNCATED', detail: 'license structure does not contain the expected required clauses' });
      }
    }

    // EN: Warn if multi-license (AND) indicates missing component coverage.
    // JA: 複数ライセンス (AND) 表記で成分条項が不足している場合に警告。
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

  // EN: Warn if copyright holder could not be programmatically resolved.
  // JA: 著作権者名が自動補完できなかったフラグが存在する場合に警告。
  if (entry.copyrightMissing === true) {
    issues.push({ severity: 'WARN', code: 'COPYRIGHT_HOLDER_MISSING', detail: 'copyright holder could not be resolved (copyrightMissing)' });
  }

  return issues;
}

/**
 * EN: Load extracted JSON file and normalize entries into target inspection structures.
 * JA: 抽出済みJSONファイルを読み込み、検査対象エントリの配列構造へ正規化する。
 *
 * @param {string} fileName
 * @param {'node'|'python'} ecosystem
 * @returns {{ error: object|null, targets: Array<object> }}
 */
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

// EN: Main inspection execution across Node.js and Python ecosystems.
// JA: Node.js および Python エコシステムにわたるメイン監査処理の実行。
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
