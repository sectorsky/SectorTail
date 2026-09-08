'use strict';

/**
 * generate-licenses.js
 *
 * SectorTail OSS ライセンス自動抽出・統合スクリプト。
 *
 * フロントエンド (Node.js) / バックエンド (Python、Termux 要件含む) の
 * 依存パッケージのライセンス情報を抽出し、言語中立のクリーンな JSON を
 * data/license/ 配下に出力する。
 *
 * 対応プラットフォーム: Windows / Ubuntu / Termux (Android)
 *  - パス結合はすべて path.join / path.resolve を使用
 *  - ファイル IO・子プロセス出力はすべて明示的に UTF-8
 *  - 子プロセスには PYTHONIOENCODING=utf-8 / PYTHONUTF8=1 を付与
 *  - execSync は maxBuffer: 64MB を明示し、ENOBUFS 時は一時ファイル経由にフォールバック
 *  - pip-licenses は venv 内 Python 解決 + `python -m piplicenses` 形式で起動
 *
 * 出力 JSON は後方互換（既存キー削除・リネームなし、新規キー追加のみ）。
 * ローカル絶対パス (path / licenseFile / LicenseFile / NoticeFile) は
 * 本文読み取り後に必ず削除する（既存セキュリティ要件の維持）。
 */

const { execSync } = require('child_process');
const crypto = require('crypto');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { createTranslator } = require('./license-i18n');

const t = createTranslator();

const FRONTEND_DIR = path.resolve(__dirname, '..');
const BACKEND_DIR = path.resolve(__dirname, '..', '..', 'backend');
const OUT_DIR = path.resolve(__dirname, '..', '..', 'data', 'license');

/** execSync の明示バッファ上限 (ENOBUFS 対策: 既定 1MB -> 64MB) */
const MAX_BUFFER = 64 * 1024 * 1024;

/** ライセンス系ファイル名の判定 (大文字小文字無視、.md/.txt 等の拡張子両対応) */
const LICENSE_FILE_RE = /^(licen[cs]e|copying|unlicense)([._-].*)?$/i;
const NOTICE_FILE_RE = /^notice([._-].*)?$/i;
const AUTHORS_FILE_RE = /^authors([._-].*)?$/i;
const THIRD_PARTY_FILE_RE = /^third[-_]party([._-].*)?$/i;

/** 内包ライブラリ探索対象のサブディレクトリ名 */
const VENDOR_DIR_NAMES = ['vendor', 'vendored', 'lib-vendor', 'third_party', '_vendor'];

/** dist-info 内の複数ライセンス同梱サブディレクトリ (PEP 639) */
const PEP639_LICENSES_DIR = 'licenses';

/**
 * LGPL/GPL 系ライセンスの判定 (大文字小文字無視)。
 * "LGPL-2.1" 以外にも "LGPLv2+" や "GPL-2.0-or-later" のような
 * バージョン直結表記を拾えるよう、後方の単語境界は要求しない。
 */
const GPL_FAMILY_RE = /\bL?GPL/i;

/**
 * execSync の共通ラッパー。
 * maxBuffer を明示指定し、ENOBUFS 発生時は os.tmpdir() 配下の一時ファイルに
 * シェルリダイレクトで出力してから読み取るフォールバックを行う。
 * 一時ファイル名は crypto.randomUUID() で衝突・パスインジェクションを防止し、
 * finally 句で確実に削除する。
 *
 * @param {string} command 実行コマンド文字列
 * @param {object} [options] execSync 追加オプション (cwd 等)
 * @returns {string} コマンドの標準出力 (UTF-8)
 */
function execWithFallback(command, options = {}) {
  const execOptions = {
    encoding: 'utf-8',
    maxBuffer: MAX_BUFFER,
    ...options,
    env: {
      ...process.env,
      PYTHONIOENCODING: 'utf-8',
      PYTHONUTF8: '1',
      ...(options.env || {}),
    },
  };
  try {
    return execSync(command, execOptions);
  } catch (err) {
    const isNoBuf =
      err && (err.code === 'ENOBUFS' || /ENOBUFS/.test(String(err.message || '')));
    if (!isNoBuf) throw err;

    const tmpFile = path.join(
      os.tmpdir(),
      `sectortail-licenses-${crypto.randomUUID()}.out`
    );
    try {
      // `>` リダイレクトは execSync の既定シェル経由で全 OS 動作する
      execSync(`${command} > "${tmpFile}"`, execOptions);
      return fs.readFileSync(tmpFile, 'utf-8');
    } finally {
      fs.rmSync(tmpFile, { force: true });
    }
  }
}

/**
 * バックエンドの Python 実行ファイルを解決する。
 * Windows は .venv/Scripts/python.exe、それ以外 (Ubuntu/Termux) は
 * .venv/bin/python を参照し、未存在時はグローバルの python3 / python に
 * フォールバックする。
 *
 * @returns {string|null} Python 実行ファイルパスまたはコマンド名。未検出時は null
 */
function resolveBackendPython() {
  const venvPython =
    process.platform === 'win32'
      ? path.join(BACKEND_DIR, '.venv', 'Scripts', 'python.exe')
      : path.join(BACKEND_DIR, '.venv', 'bin', 'python');
  if (fs.existsSync(venvPython)) return venvPython;

  for (const candidate of ['python3', 'python']) {
    try {
      execSync(`"${candidate}" --version`, {
        encoding: 'utf-8',
        maxBuffer: MAX_BUFFER,
        stdio: ['ignore', 'pipe', 'ignore'],
      });
      return candidate;
    } catch {
      // 次の候補へ
    }
  }
  return null;
}

/** ディレクトリ直下のエントリ名一覧を安全に取得する */
function listDirEntries(dir) {
  try {
    return fs.readdirSync(dir, { withFileTypes: true });
  } catch {
    return [];
  }
}

/** シンボリックリンクかどうかを OS 非依存で判定する */
function isSymlink(p) {
  try {
    return fs.lstatSync(p).isSymbolicLink();
  } catch {
    return true; // 判定不能なものは辿らない
  }
}

/** ファイルを UTF-8 で読み取る。失敗時は null */
function readTextFile(p) {
  try {
    if (!fs.existsSync(p) || isSymlink(p)) return null;
    return fs.readFileSync(p, 'utf-8');
  } catch {
    return null;
  }
}


function isLikelyLicenseText(text, licenseName = '') {
  if (typeof text !== 'string' || text.trim().length < 50) return false;
  const s = text.trim(), name = String(licenseName || '').toLowerCase();
  if (/mit/.test(name)) return /permission is hereby granted|the mit license/i.test(s);
  if (/apache/.test(name)) return /apache license|terms and conditions for use/i.test(s);
  if (/bsd/.test(name)) return /redistribution and use|neither the name/i.test(s);
  if (/isc/.test(name)) return /permission to use, copy, modify, and\/or distribute/i.test(s);
  if (/lgpl|gpl/.test(name)) return /gnu (lesser |library )?general public license|end of terms and conditions/i.test(s);
  if (/mpl/.test(name)) return /mozilla public license/i.test(s);
  if (/psf|python/.test(name)) return /python software foundation|python license/i.test(s);
  if (/cc-by|creative commons/.test(name)) return /creative commons|attribution/i.test(s);
  return /license|copyright|permission is hereby granted|terms and conditions/i.test(s);
}

function getPackageJson(pkgDir) {
  try {
    const p = path.join(pkgDir, 'package.json');
    if (!pkgDir || !fs.existsSync(p) || isSymlink(p)) return null;
    return JSON.parse(fs.readFileSync(p, 'utf-8'));
  } catch { return null; }
}

function packageCopyrightHolder(pkgJson, info) {
  const values = [];
  const add = (v) => {
    if (!v) return;
    if (typeof v === 'string') values.push(v.trim());
    else if (typeof v === 'object' && v.name) values.push(String(v.name).trim());
  };
  add(pkgJson && pkgJson.author);
  for (const c of (pkgJson && Array.isArray(pkgJson.contributors) ? pkgJson.contributors : [])) add(c);
  add(info && info.publisher);
  return [...new Set(values.filter(Boolean))].join(', ') || null;
}

function buildStandardLicenseText(licenseName, pkgJson, info) {
  const holder = packageCopyrightHolder(pkgJson, info);
  if (!holder) return null;
  if (/^mit(?: license)?$/i.test(String(licenseName || '').trim())) {
    return `MIT License\n\nCopyright (c) ${holder}\n\nPermission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:\n\nThe above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.\n\nTHE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.\n`;
  }
  return null;
}


/**
 * 複数ファイルの本文を結合する。
 * 単一ファイル時は区切り行なし、複数時は先頭に `===== <ファイル名> =====` を付す。
 *
 * @param {Array<{ name: string, text: string }>} entries
 * @returns {string|null}
 */
function joinLicenseTexts(entries) {
  if (entries.length === 0) return null;
  if (entries.length === 1) return entries[0].text;
  return entries.map((e) => `===== ${e.name} =====\n${e.text}`).join('\n\n');
}

/**
 * パッケージディレクトリ直下のライセンス系ファイルを列挙する。
 * LICENSE* / LICENCE* / COPYING* / NOTICE* / UNLICENSE* (拡張子有無・大小文字不問)。
 *
 * @param {string} pkgDir パッケージディレクトリ
 * @returns {{ licenses: string[], notices: string[] }} ファイル名 (パスではない) の一覧
 */
function collectLicenseFiles(pkgDir) {
  const licenses = [];
  const notices = [];
  for (const entry of listDirEntries(pkgDir)) {
    if (!entry.isFile()) continue;
    const name = entry.name;
    if (isSymlink(path.join(pkgDir, name))) continue;
    if (NOTICE_FILE_RE.test(name)) notices.push(name);
    else if (LICENSE_FILE_RE.test(name)) licenses.push(name);
  }
  licenses.sort();
  notices.sort();
  return { licenses, notices };
}

/**
 * ファイル内ヘッダーから内包ライブラリ名の推定を試みる。
 * 先頭 5 行以内の "Copyright (c) ... by <name>" 等の表記は使わず、
 * 呼び出し側で渡すディレクトリ名を優先するため、ここでは
 * 明示的なパッケージ名パターンのみを拾う。
 *
 * @param {string} text ライセンス本文
 * @returns {string|null}
 */
function guessBundledNameFromText(text) {
  const head = text.split('\n').slice(0, 5).join('\n');
  const m = head.match(/^#\s*([A-Za-z0-9][A-Za-z0-9_.\-/ ]{1,60})\s*$/m);
  return m ? m[1].trim() : null;
}

/**
 * 内包 (バンドル) ライブラリのライセンスを検出・読み取りする。
 *  - パッケージ直下の THIRD-PARTY* / THIRD_PARTY* / THIRD_PARTY_NOTICES*
 *  - vendor/ vendored/ third_party/ _vendor/ 各サブディレクトリ直下の LICENSE*
 * 走査深さは最大 2 階層、シンボリックリンクは辿らない (無限ループ防止)。
 *
 * @param {string} pkgDir パッケージディレクトリ
 * @returns {Array<{ name: string, licenseText: string }>}
 */
function collectBundledLicenses(pkgDir) {
  const results = [];
  if (!pkgDir || !fs.existsSync(pkgDir)) return results;

  // 1. パッケージ直下の THIRD-PARTY 系ファイル
  for (const entry of listDirEntries(pkgDir)) {
    if (!entry.isFile()) continue;
    if (!THIRD_PARTY_FILE_RE.test(entry.name)) continue;
    const fp = path.join(pkgDir, entry.name);
    const text = readTextFile(fp);
    if (text != null) results.push({ name: entry.name, licenseText: text });
  }

  // 2. vendor 系サブディレクトリ配下 (最大 2 階層)
  for (const dirName of VENDOR_DIR_NAMES) {
    const vendorDir = path.join(pkgDir, dirName);
    if (!fs.existsSync(vendorDir) || isSymlink(vendorDir)) continue;

    for (const sub of listDirEntries(vendorDir)) {
      const subPath = path.join(vendorDir, sub.name);
      if (isSymlink(subPath)) continue;

      if (sub.isFile()) {
        // vendor 直下の LICENSE ファイル
        if (LICENSE_FILE_RE.test(sub.name) || NOTICE_FILE_RE.test(sub.name)) {
          const text = readTextFile(subPath);
          if (text != null) {
            results.push({
              name: guessBundledNameFromText(text) || sub.name,
              licenseText: text,
            });
          }
        }
      } else if (sub.isDirectory()) {
        // vendor/<ライブラリ名>/ 直下の LICENSE ファイル
        for (const inner of listDirEntries(subPath)) {
          if (!inner.isFile()) continue;
          if (!LICENSE_FILE_RE.test(inner.name) && !NOTICE_FILE_RE.test(inner.name)) {
            continue;
          }
          const text = readTextFile(path.join(subPath, inner.name));
          if (text != null) results.push({ name: sub.name, licenseText: text });
        }
      }
    }
  }
  return results;
}

/**
 * LGPL/GPL 系パッケージの著作権表示を検証し、欠落時に補完する。
 * 戻り値は出力オブジェクトへマージする追加フィールド。
 *
 * @param {string} licenseName ライセンス名
 * @param {string|null} licenseText ライセンス本文
 * @param {() => string|null} resolveHolder 著作権者名を取得するコールバック
 * @returns {{ copyrightHolder?: string, copyrightMissing?: boolean }}
 */
function ensureCopyrightHolder(licenseName, licenseText, resolveHolder) {
  if (!GPL_FAMILY_RE.test(String(licenseName || ''))) return {};
  if (licenseText && /copyright/i.test(licenseText)) return {};

  const holder = resolveHolder();
  if (holder) return { copyrightHolder: holder };
  return { copyrightMissing: true };
}

/**
 * dist-info / egg-info ディレクトリから著作権者情報を読み取る。
 * METADATA (または PKG-INFO) の Author / Maintainer / Author-email を結合する。
 *
 * @param {string|null} distInfoDir
 * @returns {string|null}
 */
function readPythonCopyrightHolder(distInfoDir) {
  if (!distInfoDir) return null;
  for (const metaName of ['METADATA', 'PKG-INFO']) {
    const text = readTextFile(path.join(distInfoDir, metaName));
    if (text == null) continue;
    const parts = [];
    for (const line of text.split('\n')) {
      const m = line.match(/^(Author|Maintainer|Author-email|Maintainer-email):\s*(.+)$/);
      if (m && !parts.includes(m[2].trim())) parts.push(m[2].trim());
    }
    if (parts.length > 0) return parts.join(', ');
  }
  return null;
}

/** パス文字列が dist-info / egg-info ディレクトリかを判定する */
function isDistInfoDir(dir) {
  return /\.(dist-info|egg-info)$/i.test(path.basename(dir));
}

/**
 * Python パッケージの dist-info 内ライセンス系ファイルを網羅走査する。
 * 直下の LICENSE* / COPYING* / NOTICE* / AUTHORS* に加え、
 * PEP 639 形式の licenses/ サブディレクトリ配下 (1 階層) も対象とする。
 *
 * @param {string} distInfoDir
 * @returns {{ licenseEntries: Array<{name:string,text:string}>,
 *             noticeEntries: Array<{name:string,text:string}>,
 *             fileNames: string[] }}
 */
function scanDistInfoLicenses(distInfoDir) {
  const licenseEntries = [];
  const noticeEntries = [];
  const fileNames = [];
  const seen = new Set();

  const pushFile = (dir, name, isNotice) => {
    const fp = path.join(dir, name);
    if (seen.has(fp)) return;
    const text = readTextFile(fp);
    if (text == null) return;
    seen.add(fp);
    fileNames.push(name); // ファイル名のみ (絶対パスは残さない)
    (isNotice ? noticeEntries : licenseEntries).push({ name, text });
  };

  for (const entry of listDirEntries(distInfoDir)) {
    if (!entry.isFile()) continue;
    const name = entry.name;
    if (NOTICE_FILE_RE.test(name)) pushFile(distInfoDir, name, true);
    else if (LICENSE_FILE_RE.test(name) || AUTHORS_FILE_RE.test(name)) {
      pushFile(distInfoDir, name, false);
    }
  }

  // PEP 639: licenses/ サブディレクトリ (再帰なし 1 階層)
  const pep639Dir = path.join(distInfoDir, PEP639_LICENSES_DIR);
  if (fs.existsSync(pep639Dir) && !isSymlink(pep639Dir)) {
    for (const entry of listDirEntries(pep639Dir)) {
      if (!entry.isFile()) continue;
      const name = entry.name;
      if (NOTICE_FILE_RE.test(name)) pushFile(pep639Dir, name, true);
      else pushFile(pep639Dir, name, false);
    }
  }

  return { licenseEntries, noticeEntries, fileNames };
}

/**
 * Python パッケージの import トップレベルディレクトリ群を返す。
 * dist-info の top_level.txt を参照し、site-packages 直下の実体を解決する。
 *
 * @param {string} distInfoDir
 * @returns {string[]} パッケージディレクトリの絶対パス一覧
 */
function resolvePythonPackageDirs(distInfoDir) {
  const sitePackages = path.dirname(distInfoDir);
  const dirs = [];
  const topLevel = readTextFile(path.join(distInfoDir, 'top_level.txt'));
  const names = topLevel
    ? topLevel.split('\n').map((s) => s.trim()).filter(Boolean)
    : [];
  for (const name of names) {
    const candidate = path.join(sitePackages, name);
    try {
      if (fs.existsSync(candidate) && fs.statSync(candidate).isDirectory()) {
        dirs.push(candidate);
      }
    } catch {
      // 解決不能なエントリはスキップ
    }
  }
  return dirs;
}

// ====================================================================
// メイン処理
// ====================================================================

if (!fs.existsSync(OUT_DIR)) {
  fs.mkdirSync(OUT_DIR, { recursive: true });
}

let hasFatalError = false;

// --------------------------------------------------------------------
// 1. Node.js ライセンスの抽出とクリーンアップ
// --------------------------------------------------------------------
console.log(t('license_tool.extracting_node'));
try {
  // license-checker-rseidelsohn は devDependencies 固定版を使用。
  // --no-install により未インストール時はネットワーク取得せず明示エラーとする。
  const nodeOutput = execWithFallback(
    'npx --no-install license-checker-rseidelsohn --json --direct',
    { cwd: FRONTEND_DIR }
  );
  const nodeLicenses = JSON.parse(nodeOutput);

  // TSK-09: 自前プライベートパッケージ (ルート) の除外判定
  const rootPkg = JSON.parse(
    fs.readFileSync(path.join(FRONTEND_DIR, 'package.json'), 'utf-8')
  );
  const rootName = typeof rootPkg.name === 'string' ? rootPkg.name : null;
  const rootIsPrivate = rootPkg.private === true;

  const nodeResult = {};
  let excludedSelf = 0;

  for (const [pkgKey, info] of Object.entries(nodeLicenses)) {
    if (rootIsPrivate && rootName && pkgKey.startsWith(`${rootName}@`)) {
      excludedSelf += 1;
      continue;
    }

    const out = { ...info };
    const pkgDir = typeof info.path === 'string' ? info.path : null;
    const pkgJson = getPackageJson(pkgDir);

    let licenseText = null;
    let licenseTextSource = null;
    let licenseFiles = [];
    let noticeText = null;
    let bundledLicenses = [];

    // TSK-04: パッケージディレクトリを自前で走査し複数ライセンス本文を完全取得
    if (pkgDir && fs.existsSync(pkgDir)) {
      const { licenses, notices } = collectLicenseFiles(pkgDir);
      licenseFiles = licenses;

      const licenseEntries = [];
      for (const name of licenses) {
        const text = readTextFile(path.join(pkgDir, name));
        if (text != null) licenseEntries.push({ name, text });
      }
      licenseText = joinLicenseTexts(licenseEntries);
      if (licenseText != null) licenseTextSource = 'package-license-files';

      const noticeEntries = [];
      for (const name of notices) {
        const text = readTextFile(path.join(pkgDir, name));
        if (text != null) noticeEntries.push({ name, text });
      }
      noticeText = joinLicenseTexts(noticeEntries);

      // TSK-06: 内包ライブラリの検出
      bundledLicenses = collectBundledLicenses(pkgDir);
    }

    // 走査で取得できなかった場合のフォールバック (license-checker の licenseFile)
    if (licenseText == null && info.licenseFile && fs.existsSync(info.licenseFile)) {
      const text = readTextFile(info.licenseFile);
      if (isLikelyLicenseText(text, info.licenses)) { licenseText = text; licenseTextSource = 'license-checker-license-file'; }
    }
    if (licenseText == null && isLikelyLicenseText(info.licenseText, info.licenses)) { licenseText = info.licenseText; licenseTextSource = 'license-checker-text'; }
    if (licenseText == null) { const standard = buildStandardLicenseText(info.licenses, pkgJson, info); if (standard != null) { licenseText = standard; licenseTextSource = 'spdx-standard-fallback'; } }

    // セキュリティ要件: ローカル絶対パスは本文読み取り後に必ず削除
    delete out.path;
    delete out.licenseFile;

    // TSK-10: 本文欠落時は言語中立 (null + フラグ)。表示文言は i18n キー側で解決
    out.licenseText = licenseText;
    if (licenseTextSource) out.licenseTextSource = licenseTextSource;
    if (licenseText == null) out.licenseTextMissing = true;
    if (licenseFiles.length > 0) out.licenseFiles = licenseFiles;
    if (noticeText != null) out.noticeText = noticeText;
    if (bundledLicenses.length > 0) out.bundledLicenses = bundledLicenses;

    // TSK-07: LGPL/GPL 系の著作権表示の検証・補完
    Object.assign(
      out,
      ensureCopyrightHolder(out.licenses, licenseText, () => {
        const holder = [out.publisher, out.email].filter(Boolean).join(' ');
        return holder || null;
      })
    );

    nodeResult[pkgKey] = out;
  }

  const outPathNode = path.join(OUT_DIR, 'node-licenses.json');
  fs.writeFileSync(outPathNode, JSON.stringify(nodeResult, null, 2), 'utf-8');
  console.log(
    t('license_tool.output_count', {
      target: 'Node.js',
      count: Object.keys(nodeResult).length,
    })
  );
  if (excludedSelf > 0 && rootName) {
    console.log(t('license_tool.excluded_self', { name: rootName }));
  }
} catch (error) {
  const message = String((error && error.message) || error);
  console.error(t('license_tool.extract_error', { target: 'Node.js', message }));
  if (/license-checker-rseidelsohn|not found|ENOENT|no-install/i.test(message)) {
    console.error(t('license_tool.tool_missing', { command: 'npm ci' }));
  }
  hasFatalError = true;
}

// --------------------------------------------------------------------
// 2. Python ライセンスの抽出とクリーンアップ
// --------------------------------------------------------------------
console.log(t('license_tool.extracting_python'));

const pythonBin = resolveBackendPython();
if (!pythonBin) {
  console.error(t('license_tool.venv_missing'));
  process.exit(1);
}

try {
  // pip-licenses モジュールの存在確認 (venv 内 Python で直接実行)
  execWithFallback(`"${pythonBin}" -m piplicenses --version`, {
    cwd: BACKEND_DIR,
  });
} catch {
  console.error(
    t('license_tool.tool_missing', {
      command: 'pip install -r requirements-dev.txt',
    })
  );
  process.exit(1);
}

try {
  const pyOutput = execWithFallback(
    `"${pythonBin}" -m piplicenses --format=json --with-urls --with-license-file --with-notice-file`,
    { cwd: BACKEND_DIR }
  );
  const pyLicenses = JSON.parse(pyOutput);

  const pyResult = pyLicenses.map((pkg) => {
    const out = { ...pkg };
    const licenseFilePath = typeof pkg.LicenseFile === 'string' ? pkg.LicenseFile : null;
    const noticeFileRaw = typeof pkg.NoticeFile === 'string' ? pkg.NoticeFile : null;

    let licenseText =
      typeof pkg.LicenseText === 'string' && pkg.LicenseText !== 'UNKNOWN' && isLikelyLicenseText(pkg.LicenseText, pkg.License)
        ? pkg.LicenseText
        : null;
    let licenseTextSource = licenseText ? 'pip-licenses-text' : null;
    let licenseFiles = [];
    const noticeTexts = [];
    let distInfoDir = null;

    // TSK-05: LicenseFile の親が dist-info / egg-info なら網羅走査。
    // PEP 639 形式では licenses/ サブディレクトリ配下を指すため、
    // dist-info 名が出るまで親ディレクトリを遡って特定する。
    if (licenseFilePath && fs.existsSync(licenseFilePath)) {
      let cursor = path.dirname(licenseFilePath);
      for (let depth = 0; depth < 3 && !distInfoDir; depth += 1) {
        if (isDistInfoDir(cursor)) distInfoDir = cursor;
        else cursor = path.dirname(cursor);
      }
    }

    if (distInfoDir) {
      const scanned = scanDistInfoLicenses(distInfoDir);
      licenseFiles = scanned.fileNames;
      const merged = joinLicenseTexts(scanned.licenseEntries);
      if (merged != null) { licenseText = merged; licenseTextSource = 'python-dist-info-license-files'; }
      for (const e of scanned.noticeEntries) noticeTexts.push(e.text);
    } else if (licenseText == null && licenseFilePath) {
      // dist-info 外に配置される場合のフォールバック
      const text = readTextFile(licenseFilePath);
      if (isLikelyLicenseText(text, pkg.License)) { licenseText = text; licenseTextSource = 'python-license-file'; }
    }

    // TSK-03: NoticeFile の本文を削除前に読み取り保持 (複数パスは `;` 区切り)。
    // pip-licenses は NOTICE 非存在時に文字列 'UNKNOWN' を返すため除外する。
    if (noticeFileRaw && noticeFileRaw !== 'UNKNOWN') {
      for (const p of noticeFileRaw.split(/;\s*/)) {
        const trimmed = p.trim();
        if (!trimmed) continue;
        const text = readTextFile(trimmed);
        if (text != null && !noticeTexts.includes(text)) noticeTexts.push(text);
      }
    }

    // TSK-06: 内包ライブラリの検出 (top_level.txt から import ディレクトリを解決)
    let bundledLicenses = [];
    if (distInfoDir) {
      for (const pkgDir of resolvePythonPackageDirs(distInfoDir)) {
        bundledLicenses = bundledLicenses.concat(collectBundledLicenses(pkgDir));
      }
    }

    // セキュリティ要件: ローカル絶対パスは本文読み取り後に必ず削除
    delete out.LicenseFile;
    delete out.NoticeFile;

    // TSK-10: 本文欠落時は言語中立 (null + フラグ)
    out.LicenseText = licenseText;
    if (licenseTextSource) out.licenseTextSource = licenseTextSource;
    if (licenseText == null) out.licenseTextMissing = true;
    if (licenseFiles.length > 0) out.LicenseFiles = licenseFiles;
    if (noticeTexts.length > 0) out.NoticeText = noticeTexts.join('\n\n');
    else delete out.NoticeText; // NOTICE が無いパッケージではキー自体を出さない
    if (bundledLicenses.length > 0) out.bundledLicenses = bundledLicenses;

    // TSK-07: LGPL/GPL 系の著作権表示の検証・補完
    Object.assign(
      out,
      ensureCopyrightHolder(out.License, licenseText, () =>
        readPythonCopyrightHolder(distInfoDir)
      )
    );

    return out;
  });

  const outPathPy = path.join(OUT_DIR, 'python-licenses.json');
  fs.writeFileSync(outPathPy, JSON.stringify(pyResult, null, 2), 'utf-8');
  console.log(
    t('license_tool.output_count', { target: 'Python', count: pyResult.length })
  );
} catch (error) {
  const message = String((error && error.message) || error);
  console.error(t('license_tool.extract_error', { target: 'Python', message }));
  hasFatalError = true;
}

if (hasFatalError) {
  process.exit(1);
}
console.log(t('license_tool.completed'));
