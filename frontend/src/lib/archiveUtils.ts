/**
 * アーカイブ (zip / tar.gz / tgz / 7z / rar) 判定用ユーティリティ。
 * FileContextMenu / FileActionBar など、複数の UI コンポーネントから
 * 共通で使う「解凍可能か？」の判定ロジックをここに集約する。
 *
 * i18n 対応: このモジュールは表示文字列を含まない (純粋なロジック層)。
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
 * 与えられたパス配列 (フルパス) から、すべてが解凍可能アーカイブか判定する。
 * ・空配列は false (「対象なし」とみなす)
 * ・1件でも非アーカイブが混ざっていれば false
 * バッチ解凍ボタンの表示可否に用いる。
 */
export function areAllExtractable(paths: string[]): boolean {
  if (!paths || paths.length === 0) return false
  return paths.every(p => {
    const name = p.split('/').pop() || ''
    return isExtractableArchive(name)
  })
}
