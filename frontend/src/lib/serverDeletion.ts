// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Deletes a server and finds out what really happened when no usable answer came back.
 * JA: サーバーを削除する。はっきりした返事がなかった場合は、実際にどうなったかを確かめる。
 */
import { serverApi } from '@/lib/api'
import { isReauthCancelled } from '@/lib/reauth'

export type ServerDeletion = 'deleted' | 'removing' | 'unconfirmed'

/**
 * EN: Returns "removing" while the files are still being deleted in the background. Throws only when the server is known
 *     to be still there.
 * JA: ファイルを裏で削除している間は「removing」を返す。例外を送出するのは、サーバーが残っていると分かった場合だけ。
 */
export async function deleteServer(id: string, deleteFiles: boolean): Promise<ServerDeletion> {
  try {
    const { data } = await serverApi.delete(id, deleteFiles)
    return data?.removing_files ? 'removing' : 'deleted'
  } catch (error: any) {
    const status = error?.response?.status
    if (isReauthCancelled(error) || (status && status < 500)) throw error
    try {
      await serverApi.get(id)
    } catch (missing: any) {
      return missing?.response?.status === 404 ? 'deleted' : 'unconfirmed'
    }
    // EN: Without an answer the deletion may still be waiting for the server to stop.
    // JA: 返事がない場合は、サーバーの停止を待っていて、これから削除される可能性がある。
    if (!status) return 'unconfirmed'
    throw error
  }
}
