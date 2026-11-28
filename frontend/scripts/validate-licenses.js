'use strict';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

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

const REPO_ROOT = path.resolve(__dirname, '..', '..');
const LICENSE_DIR = path.join(REPO_ROOT, 'data', 'license');

/**
 * EN: Canonical SPDX IDs and Python trove/classifier strings known to be compatible with GPL-3.0-or-later.
 * JA: GPL-3.0-or-later と互換性があることが確認済みの SPDX ID および Python ライセンス表記集合。
 */
const GPL3_COMPATIBLE_TOKENS = new Set([
  '0bsd',
  'agpl-3.0-only',
  'agpl-3.0-or-later',
  'apache license 2.0',
  'apache software license',
  'apache-2.0',
  'artistic-2.0',
  'blueoak-1.0.0',
  'bsd',
  'bsd license',
  'bsd-2-clause',
  'bsd-3-clause',
  'bsl-1.0',
  'cc-by-3.0',
  'cc-by-4.0',
  'cc0-1.0',
  'gnu lesser general public license v2 or later (lgplv2+)',
  'gnu lesser general public license v3 or later (lgplv3+)',
  'gpl-2.0-or-later',
  'gpl-3.0-only',
  'gpl-3.0-or-later',
  'historical permission notice and disclaimer (hpnd)',
  'hpnd',
  'isc',
  'isc license (iscl)',
  'lgpl-2.0-or-later',
  'lgpl-2.1-or-later',
  'lgpl-3.0-only',
  'lgpl-3.0-or-later',
  'mit',
  'mit license',
  'mit-0',
  'mit-cmu',
  'modified bsd license',
  'mozilla public license 2.0 (mpl 2.0)',
  'mpl-2.0',
  'ofl-1.1',
  'psf-2.0',
  'public domain',
  'python software foundation license',
  'python-2.0',
  'simplified bsd license',
  'unlicense',
  'wtfpl',
  'zlib',
]);

/**
 * EN: License identifiers known to be incompatible with GPL-3.0-or-later linking/redistribution.
 * JA: GPL-3.0-or-later との結合・再配布が非互換であるライセンス識別子集合。
 */
const GPL3_INCOMPATIBLE_TOKENS = new Set([
  'apache-1.0',
  'apache-1.1',
  'bsd-4-clause',
  'bsl-1.1',
  'cc-by-nc-3.0',
  'cc-by-nc-4.0',
  'cc-by-nd-3.0',
  'cc-by-nd-4.0',
  'cc-by-nc-nd-3.0',
  'cc-by-nc-nd-4.0',
  'cc-by-nc-sa-3.0',
  'cc-by-nc-sa-4.0',
  'cc-by-sa-3.0',
  'cddl-1.0',
  'cddl-1.1',
  'commercial',
  'commons-clause',
  'cpl-1.0',
  'cpol-1.02',
  'elastic-2.0',
  'epl-1.0',
  'epl-2.0',
  'eupl-1.1',
  'eupl-1.2',
  'gpl-2.0-only',
  'lgpl-2.0-only',
  'lgpl-2.1-only',
  'mpl-1.0',
  'mpl-1.1',
  'proprietary',
  'sspl-1.0',
]);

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

  // EN: Verify GPL-3.0-or-later distribution compatibility.
  // JA: GPL-3.0-or-later 配布要件とのライセンス互換性を検証する。
  const compat = evaluateGpl3Compatibility(nameLabel);
  if (compat.status === 'incompatible') {
    issues.push({
      severity: 'ERROR',
      code: 'GPL3_INCOMPATIBLE',
      detail: `license "${nameLabel}" is incompatible with GPL-3.0-or-later (${compat.reasons.join(', ')})`,
    });
  } else if (compat.status === 'unverified') {
    issues.push({
      severity: 'WARN',
      code: 'GPL3_COMPATIBILITY_UNVERIFIED',
      detail: `GPL-3.0-or-later compatibility could not be verified automatically (${compat.reasons.join(', ')})`,
    });
  }

  return issues;
}

/**
 * EN: Strip balanced outer parentheses from a license boolean expression string.
 * JA: ライセンス論理式の両端を囲む冗長な外側の括弧を除去する。
 *
 * @param {string} expr
 * @returns {string}
 */
function stripOuterParens(expr) {
  let s = String(expr || '').trim();
  while (s.startsWith('(') && s.endsWith(')')) {
    let depth = 0;
    let wrapsEntire = true;
    for (let i = 0; i < s.length; i += 1) {
      if (s[i] === '(') depth += 1;
      else if (s[i] === ')') depth -= 1;
      if (depth === 0 && i < s.length - 1) {
        wrapsEntire = false;
        break;
      }
    }
    if (!wrapsEntire) break;
    s = s.slice(1, -1).trim();
  }
  return s;
}

/**
 * EN: Split a license expression on a top-level boolean operator (`OR`, `AND`, or `;`).
 * JA: 括弧の深さ 0 の位置でトップレベル演算子（OR / AND / ;）によりライセンス式を分割する。
 *
 * @param {string} expr
 * @param {'OR'|'AND'|';'} op
 * @returns {string[]|null}
 */
function splitTopLevelOperator(expr, op) {
  const parts = [];
  let depth = 0;
  let last = 0;
  for (let i = 0; i < expr.length; i += 1) {
    const ch = expr[i];
    if (ch === '(') {
      depth += 1;
      continue;
    }
    if (ch === ')') {
      depth = Math.max(0, depth - 1);
      continue;
    }
    if (depth !== 0) continue;
    if (op === ';') {
      if (ch === ';') {
        parts.push(expr.slice(last, i).trim());
        last = i + 1;
      }
    } else {
      const slice = expr.slice(i);
      const opMatch = slice.match(new RegExp(`^\\s+${op}\\s+`));
      if (opMatch && i > 0) {
        parts.push(expr.slice(last, i).trim());
        i += opMatch[0].length - 1;
        last = i + 1;
      }
    }
  }
  if (parts.length === 0) return null;
  parts.push(expr.slice(last).trim());
  return parts.filter(Boolean);
}

/**
 * EN: Classify a single normalized license token for GPL-3.0-or-later compatibility.
 * JA: 単一ライセンス識別子が GPL-3.0-or-later と互換・非互換・未検証のいずれかを判定する。
 *
 * @param {string} token
 * @returns {{ status: 'compatible'|'incompatible'|'unverified', reasons: string[] }}
 */
function classifySingleLicense(token) {
  const normalized = String(token || '').trim().replace(/\s+/g, ' ').toLowerCase();
  if (!normalized || /^(unlicensed|unknown)$/.test(normalized)) {
    return { status: 'incompatible', reasons: [token || '(empty)'] };
  }
  if (GPL3_COMPATIBLE_TOKENS.has(normalized)) {
    return { status: 'compatible', reasons: [] };
  }
  if (
    GPL3_INCOMPATIBLE_TOKENS.has(normalized) ||
    /^cc-by-n[cd]/.test(normalized) ||
    /^(gpl|lgpl)-?2(\.0)?-only/.test(normalized)
  ) {
    return { status: 'incompatible', reasons: [token] };
  }
  return { status: 'unverified', reasons: [token] };
}

/**
 * EN: Evaluate boolean SPDX or trove license expressions (`OR`, `AND`, `;`) against GPL-3.0-or-later rules.
 * JA: SPDX 複合論理式およびセミコロン区切り表現（OR / AND / ;）の GPL-3.0-or-later 互換性を再帰評価する。
 *
 * @param {string} licenseName
 * @returns {{ status: 'compatible'|'incompatible'|'unverified', reasons: string[] }}
 */
function evaluateGpl3Compatibility(licenseName) {
  const cleaned = stripOuterParens(String(licenseName || '').trim());
  const direct = classifySingleLicense(cleaned);
  if (direct.status !== 'unverified') {
    return direct;
  }

  const orParts = splitTopLevelOperator(cleaned, 'OR');
  if (orParts) {
    const subResults = orParts.map(evaluateGpl3Compatibility);
    if (subResults.some((r) => r.status === 'compatible')) {
      return { status: 'compatible', reasons: [] };
    }
    const reasons = subResults.flatMap((r) => r.reasons);
    if (subResults.some((r) => r.status === 'unverified')) {
      return { status: 'unverified', reasons };
    }
    return { status: 'incompatible', reasons };
  }

  const semiParts = splitTopLevelOperator(cleaned, ';');
  const andParts = semiParts || splitTopLevelOperator(cleaned, 'AND');
  if (andParts) {
    const subResults = andParts.map(evaluateGpl3Compatibility);
    const incompatible = subResults.filter((r) => r.status === 'incompatible');
    if (incompatible.length > 0) {
      return { status: 'incompatible', reasons: incompatible.flatMap((r) => r.reasons) };
    }
    const unverified = subResults.filter((r) => r.status === 'unverified');
    if (unverified.length > 0) {
      return { status: 'unverified', reasons: unverified.flatMap((r) => r.reasons) };
    }
    return { status: 'compatible', reasons: [] };
  }

  return direct;
}

/**
 * EN: Verify consistency between frontend/package-lock.json and data/license/node-licenses.json.
 * JA: frontend/package-lock.json と data/license/node-licenses.json の収録パッケージ整合性を検証する。
 *
 * @param {Record<string, object>} nodeRaw Parsed node-licenses.json object.
 * @param {string} [repoRoot=REPO_ROOT] Repository root directory.
 * @returns {Array<{ severity: 'ERROR'|'WARN', package: string, code: string, detail: string }>}
 */
function validateNodeLockfileSync(nodeRaw, repoRoot = REPO_ROOT) {
  const lockPath = path.join(repoRoot, 'frontend', 'package-lock.json');
  const issues = [];
  if (!fs.existsSync(lockPath)) {
    issues.push({
      severity: 'ERROR',
      package: 'package-lock.json',
      code: 'LOCKFILE_MISSING',
      detail: 'frontend/package-lock.json not found',
    });
    return issues;
  }

  const lock = JSON.parse(fs.readFileSync(lockPath, 'utf-8'));
  const allLockIds = new Set();
  const requiredLockIds = new Set();
  for (const [pkgPath, info] of Object.entries(lock.packages || {})) {
    if (!pkgPath || !info || info.link || info.extraneous) continue;
    const inferredName = info.name || pkgPath.split('node_modules/').pop();
    if (!inferredName || !info.version) continue;
    const pkgId = `${inferredName}@${info.version}`;
    allLockIds.add(pkgId);
    if (!info.optional) {
      requiredLockIds.add(pkgId);
    }
  }

  const nodeIds = new Set(Object.keys(nodeRaw || {}));
  for (const reqId of [...requiredLockIds].sort()) {
    if (!nodeIds.has(reqId)) {
      issues.push({
        severity: 'ERROR',
        package: reqId,
        code: 'LOCKFILE_PACKAGE_MISSING',
        detail: `${reqId} in frontend/package-lock.json is missing from node-licenses.json`,
      });
    }
  }
  for (const genId of [...nodeIds].sort()) {
    if (!allLockIds.has(genId)) {
      issues.push({
        severity: 'ERROR',
        package: genId,
        code: 'LOCKFILE_STALE_ENTRY',
        detail: `${genId} in node-licenses.json does not exist in frontend/package-lock.json`,
      });
    }
  }
  return issues;
}

/**
 * EN: Normalize Python distribution names according to PEP 503 for reliable comparison.
 * JA: PEP 503 規則に基づき Python パッケージ名を正規化する。
 *
 * @param {string} name
 * @returns {string}
 */
function normalizePep503Name(name) {
  return String(name || '').trim().toLowerCase().replace(/[-_.]+/g, '-');
}

/**
 * EN: Verify consistency between backend/requirements*.txt and data/license/python-licenses.json.
 * JA: backend/requirements*.txt の依存定義と data/license/python-licenses.json の鮮度・バージョン整合性を検証する。
 *
 * @param {Array<object>} pythonRaw Parsed python-licenses.json array.
 * @param {string} [repoRoot=REPO_ROOT] Repository root directory.
 * @returns {Array<{ severity: 'ERROR'|'WARN', package: string, code: string, detail: string }>}
 */
function validatePythonRequirementsSync(pythonRaw, repoRoot = REPO_ROOT) {
  const issues = [];
  const installedByNormName = new Map();
  for (const entry of pythonRaw || []) {
    const norm = normalizePep503Name(entry && entry.Name);
    if (norm) installedByNormName.set(norm, entry);
  }

  const reqFiles = [
    path.join(repoRoot, 'backend', 'requirements.txt'),
    path.join(repoRoot, 'backend', 'requirements-termux.txt'),
  ];
  for (const reqPath of reqFiles) {
    if (!fs.existsSync(reqPath)) {
      issues.push({
        severity: 'ERROR',
        package: path.basename(reqPath),
        code: 'REQUIREMENTS_FILE_MISSING',
        detail: `${path.relative(repoRoot, reqPath)} not found`,
      });
      continue;
    }
    const relReq = path.relative(repoRoot, reqPath).replace(/\\/g, '/');
    const lines = fs.readFileSync(reqPath, 'utf-8').split(/\r?\n/);
    for (const rawLine of lines) {
      const stripped = rawLine.split('#', 1)[0].trim();
      if (!stripped || stripped.startsWith('-')) continue;
      const specOnly = stripped.split(';', 1)[0].trim();
      const m = specOnly.match(/^([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?(.*)$/);
      if (!m) continue;
      const pkgName = m[1];
      const normName = normalizePep503Name(pkgName);
      const tail = (m[2] || '').trim();
      const rec = installedByNormName.get(normName);
      if (!rec) {
        issues.push({
          severity: 'ERROR',
          package: pkgName,
          code: 'REQUIREMENTS_PACKAGE_MISSING',
          detail: `${pkgName} declared in ${relReq} is missing from python-licenses.json`,
        });
        continue;
      }
      const eqMatch = tail.match(/^==\s*([^\s,;]+)$/);
      if (eqMatch && String(rec.Version || '').trim() !== eqMatch[1].trim()) {
        issues.push({
          severity: 'ERROR',
          package: pkgName,
          code: 'REQUIREMENTS_VERSION_MISMATCH',
          detail: `${pkgName} pinned as ==${eqMatch[1]} in ${relReq}, but python-licenses.json has ${rec.Version}`,
        });
      }
    }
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
function loadTargets(fileName, ecosystem, licenseDir = LICENSE_DIR) {
  const filePath = path.join(licenseDir, fileName);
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

/**
 * EN: Execute complete license, GPLv3 compatibility, and lockfile synchronization validation.
 * JA: ライセンス本文完全性、GPLv3 互換性、およびロックファイル同期の統合監査を実行する。
 *
 * @param {{ licenseDir?: string, repoRoot?: string }} [options]
 * @returns {object} Validation summary report.
 */
function runValidation(options = {}) {
  const activeLicenseDir = options.licenseDir || LICENSE_DIR;
  const activeRepoRoot = options.repoRoot || REPO_ROOT;

  const report = {
    generatedAt: new Date().toISOString(),
    summary: { packages: 0, errors: 0, warnings: 0 },
    issues: [],
  };

  let fileMissing = false;
  let nodeRaw = null;
  let pythonRaw = null;

  for (const { fileName, ecosystem } of [
    { fileName: 'node-licenses.json', ecosystem: 'node' },
    { fileName: 'python-licenses.json', ecosystem: 'python' },
  ]) {
    const filePath = path.join(activeLicenseDir, fileName);
    if (!fs.existsSync(filePath)) {
      report.issues.push({ severity: 'ERROR', code: 'FILE_MISSING', package: fileName, detail: `${fileName} not found` });
      report.summary.errors += 1;
      fileMissing = true;
      continue;
    }
    const parsed = JSON.parse(fs.readFileSync(filePath, 'utf-8'));
    if (ecosystem === 'node') nodeRaw = parsed;
    else pythonRaw = parsed;

    const { error, targets } = loadTargets(fileName, ecosystem, activeLicenseDir);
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

  if (nodeRaw) {
    for (const issue of validateNodeLockfileSync(nodeRaw, activeRepoRoot)) {
      report.issues.push({ ecosystem: 'node', ...issue });
      if (issue.severity === 'ERROR') report.summary.errors += 1;
      else report.summary.warnings += 1;
    }
  }

  if (pythonRaw) {
    for (const issue of validatePythonRequirementsSync(pythonRaw, activeRepoRoot)) {
      report.issues.push({ ecosystem: 'python', ...issue });
      if (issue.severity === 'ERROR') report.summary.errors += 1;
      else report.summary.warnings += 1;
    }
  }

  report.fileMissing = fileMissing;
  return report;
}

if (require.main === module) {
  const report = runValidation();
  const reportPath = path.join(LICENSE_DIR, 'validation-report.json');
  const fileMissing = Boolean(report.fileMissing);
  delete report.fileMissing;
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
}

module.exports = {
  validateEntry,
  evaluateGpl3Compatibility,
  validateNodeLockfileSync,
  validatePythonRequirementsSync,
  runValidation,
};
