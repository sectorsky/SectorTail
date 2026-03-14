'use client'
import AppLayout from '@/components/layout/AppLayout'

export default function AdminSettingsPage() {
  return (
    <AppLayout title="全体設定">
      <div className="max-w-2xl space-y-6">
        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4">⚙️ アプリケーション設定</h2>
          <p className="text-gray-500 text-sm">設定は <code className="bg-gray-100 dark:bg-dream-surface px-2 py-0.5 rounded">.env</code> ファイルで管理されます。</p>
          <div className="mt-4 space-y-3">
            {[
              { key: 'APP_PORT', label: 'アプリケーションポート', value: '11443' },
              { key: 'SFTP_PORT', label: 'SFTPポート', value: '2222' },
              { key: 'BACKUP_MAX_COUNT', label: '最大バックアップ保持数', value: '10' },
              { key: 'METRICS_INTERVAL_SECONDS', label: 'メトリクス収集間隔(秒)', value: '10' },
            ].map(({ key, label, value }) => (
              <div key={key} className="flex items-center justify-between p-3 bg-pastel-blue/10 dark:bg-dream-surface rounded-xl">
                <div>
                  <p className="font-bold text-gray-700 dark:text-white text-sm">{label}</p>
                  <p className="text-xs text-gray-400 font-mono">{key}</p>
                </div>
                <span className="font-mono text-sm font-bold text-gray-500 dark:text-gray-400">{value}</span>
              </div>
            ))}
          </div>
          <p className="text-xs text-gray-400 mt-4">
            ※ 設定を変更するには <code>.env</code> ファイルを編集してバックエンドを再起動してください。
          </p>
        </div>

        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4">🔗 外部連携</h2>
          <div className="space-y-3">
            <div className="p-3 bg-pastel-blue/10 dark:bg-dream-surface rounded-xl">
              <p className="font-bold text-gray-700 dark:text-white text-sm">CurseForge API</p>
              <p className="text-xs text-gray-400 mt-1">プラグイン・MOD自動導入に使用します。<code>.env</code> の <code>CURSEFORGE_API_KEY</code> に設定してください。</p>
            </div>
            <div className="p-3 bg-pastel-blue/10 dark:bg-dream-surface rounded-xl">
              <p className="font-bold text-gray-700 dark:text-white text-sm">Discord Bot</p>
              <p className="text-xs text-gray-400 mt-1">各サーバーの設定ページからBot Tokenとチャンネルを設定してください。</p>
            </div>
          </div>
        </div>

        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white text-xl mb-2">📡 SFTP情報</h2>
          <p className="text-sm text-gray-500 mb-3">FileZilla等のSFTPクライアントで接続できます</p>
          <div className="bg-gray-950 text-green-400 font-mono text-sm p-4 rounded-2xl space-y-1">
            <p>Host: your-server-ip</p>
            <p>Port: 2222</p>
            <p>Protocol: SFTP</p>
            <p>Auth: Same as Sector-Tail login</p>
          </div>
        </div>
      </div>
    </AppLayout>
  )
}
