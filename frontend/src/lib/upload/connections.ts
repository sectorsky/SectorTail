// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shares a few connections among all uploads of this tab. Browsers open at most six per host over HTTP/1.1, and
 *     uploads that took them all would block every other request, which looks like a server that does not answer.
 * JA: このタブのすべてのアップロードで、少数の接続を分け合う。HTTP/1.1 のブラウザは 1 つの接続先に同時に 6 本までしか
 *     開かない。アップロードが使い切ると、ほかの通信がすべて止まり、サーバーが応答していないように見えてしまう。
 */

export const MAX_UPLOAD_CONNECTIONS = 4

let used = 0
const waiting: (() => void)[] = []

/** EN: Resolves with a function that gives the connection back. Uploads take turns. JA: 接続を返す関数とともに完了する。アップロードどうしは交代で使う。 */
export async function takeConnection(): Promise<() => void> {
  if (used >= MAX_UPLOAD_CONNECTIONS) await new Promise<void>((resolve) => waiting.push(resolve))
  else used += 1
  let returned = false
  return () => {
    if (returned) return
    returned = true
    const next = waiting.shift()
    if (next) next()
    else used -= 1
  }
}
