'use client'
/**
 * 保存先種別ごとのフォームコンポーネント群。
 *
 * それぞれの保存先で要求される入力が大きく異なるため、
 * 1 つの巨大フォームに詰め込まず、保存先種別ごとに分割している。
 *
 * 外部公開コンポーネント:
 *   LocalForm, S3Form, GoogleDriveForm, OneDriveForm, DropboxForm,
 *   FtpForm, FtpsForm, SftpForm, SmbForm
 *
 * 全フォームは同じ Props を受け取る:
 *   credentials  : 現在の認証情報 (UI state)
 *   onCredentialsChange: パッチ適用コールバック
 *   remotePath   : 現在の保存先ルート (表示用途、書き換えはフォルダピッカー経由が基本)
 *   onRootBrowseRequest?: フォームからフォルダピッカーを開くためのフック
 */
import { Folder, KeyRound, Lock, Server, Shield } from 'lucide-react'

export const INPUT =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-bg dark:text-white'

export interface FormProps {
  credentials: Record<string, any>
  onCredentialsChange: (patch: Record<string, any>) => void
  remotePath: string
  onRemotePathChange?: (path: string) => void
  onRootBrowseRequest?: () => void
}

function Label({ children, hint }: { children: React.ReactNode; hint?: string }) {
  return (
    <div className="mb-1 flex items-center justify-between">
      <span className="text-xs font-bold text-gray-500">{children}</span>
      {hint ? <span className="text-[10px] text-gray-400">{hint}</span> : null}
    </div>
  )
}

function Field({
  label, hint, children,
}: {
  label: string
  hint?: string
  children: React.ReactNode
}) {
  return (
    <label className="block">
      <Label hint={hint}>{label}</Label>
      {children}
    </label>
  )
}

function RootPathField({ remotePath, onRemotePathChange, onRootBrowseRequest, placeholder }: FormProps & { placeholder?: string }) {
  return (
    <Field label="保存先ルート (フォルダパス / ID)" hint="フォルダ選択から指定するのを推奨">
      <div className="flex items-stretch gap-2">
        <input
          value={remotePath}
          onChange={(ev) => onRemotePathChange?.(ev.target.value)}
          className={`${INPUT} flex-1`}
          placeholder={placeholder || '/backups'}
        />
        <button
          type="button"
          onClick={onRootBrowseRequest}
          disabled={!onRootBrowseRequest}
          className="rounded-2xl border-2 border-pastel-blue/40 bg-pastel-blue/30 px-4 py-2.5 text-sm font-black text-gray-700 transition hover:bg-pastel-blue/50 disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-gray-100"
        >
          <Folder size={14} className="mr-1 inline" />
          フォルダ選択
        </button>
      </div>
    </Field>
  )
}

// ---------------------------------------------------------------------------
// Local Disk
// ---------------------------------------------------------------------------
export function LocalForm(props: FormProps) {
  const { credentials, onCredentialsChange, remotePath, onRemotePathChange } = props
  return (
    <div className="space-y-3">
      <Field label="保存先パス (絶対パス)" hint="例: /srv/backups/server1">
        <input
          value={remotePath}
          onChange={(ev) => onRemotePathChange?.(ev.target.value)}
          className={INPUT}
          placeholder="/srv/backups/server1"
        />
      </Field>
      <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300">
        <input
          type="checkbox"
          checked={credentials.auto_create !== false}
          onChange={(ev) => onCredentialsChange({ auto_create: ev.target.checked })}
          className="h-4 w-4 accent-pink-500"
        />
        存在しない場合は自動的にディレクトリを作成する
      </label>
      <p className="rounded-2xl bg-pastel-yellow/40 px-4 py-3 text-xs font-semibold text-gray-600 dark:bg-dream-bg dark:text-gray-300">
        <Shield size={12} className="mr-1 inline" />
        パスに「..」を含めることはできません (トラバーサル防止)。
      </p>
    </div>
  )
}

// ---------------------------------------------------------------------------
// S3 (S3 compatible)
// ---------------------------------------------------------------------------
export function S3Form(props: FormProps) {
  const { credentials, onCredentialsChange } = props
  return (
    <div className="grid gap-3 md:grid-cols-2">
      <Field label="Access Key ID">
        <input
          value={credentials.access_key_id || ''}
          onChange={(ev) => onCredentialsChange({ access_key_id: ev.target.value })}
          className={INPUT}
          placeholder="AKIA..."
        />
      </Field>
      <Field label="Secret Access Key">
        <input
          type="password"
          value={credentials.secret_access_key || ''}
          onChange={(ev) => onCredentialsChange({ secret_access_key: ev.target.value })}
          className={INPUT}
          placeholder="••••••••"
        />
      </Field>
      <Field label="Region">
        <input
          value={credentials.region || ''}
          onChange={(ev) => onCredentialsChange({ region: ev.target.value })}
          className={INPUT}
          placeholder="ap-northeast-1"
        />
      </Field>
      <Field label="Endpoint (任意 / S3互換時)">
        <input
          value={credentials.endpoint_url || ''}
          onChange={(ev) => onCredentialsChange({ endpoint_url: ev.target.value })}
          className={INPUT}
          placeholder="https://s3.example.com"
        />
      </Field>
      <Field label="Bucket">
        <input
          value={credentials.bucket || ''}
          onChange={(ev) => onCredentialsChange({ bucket: ev.target.value })}
          className={INPUT}
          placeholder="my-backup-bucket"
        />
      </Field>
      <div className="md:col-span-2">
        <RootPathField {...props} placeholder="backups/prod/" />
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// OAuth 系共通: Client ID / Secret / Access Token / Refresh Token 入力
// ---------------------------------------------------------------------------
function OAuthCommonFields({ credentials, onCredentialsChange }: FormProps) {
  return (
    <div className="grid gap-3 md:grid-cols-2">
      <Field label="Client ID">
        <input
          value={credentials.client_id || ''}
          onChange={(ev) => onCredentialsChange({ client_id: ev.target.value })}
          className={INPUT}
          placeholder="OAuth Client ID"
        />
      </Field>
      <Field label="Client Secret">
        <input
          type="password"
          value={credentials.client_secret || ''}
          onChange={(ev) => onCredentialsChange({ client_secret: ev.target.value })}
          className={INPUT}
          placeholder="••••••••"
        />
      </Field>
      <Field label="Access Token">
        <input
          type="password"
          value={credentials.access_token || ''}
          onChange={(ev) => onCredentialsChange({ access_token: ev.target.value })}
          className={INPUT}
          placeholder="OAuth で自動取得"
        />
      </Field>
      <Field label="Refresh Token">
        <input
          type="password"
          value={credentials.refresh_token || ''}
          onChange={(ev) => onCredentialsChange({ refresh_token: ev.target.value })}
          className={INPUT}
          placeholder="OAuth で自動取得"
        />
      </Field>
    </div>
  )
}

export function GoogleDriveForm(props: FormProps) {
  return (
    <div className="space-y-3">
      <OAuthCommonFields {...props} />
      <Field label="Drive フォルダ ID (任意 / 手入力)">
        <input
          value={props.credentials.folder_id || ''}
          onChange={(ev) => props.onCredentialsChange({ folder_id: ev.target.value })}
          className={INPUT}
          placeholder="1AbCDefGhIjKlMnOp..."
        />
      </Field>
      <RootPathField {...props} placeholder="フォルダ選択ボタンから選んでください" />
    </div>
  )
}

export function OneDriveForm(props: FormProps) {
  return (
    <div className="space-y-3">
      <OAuthCommonFields {...props} />
      <Field label="Drive アイテム ID (任意 / 手入力)">
        <input
          value={props.credentials.folder_id || ''}
          onChange={(ev) => props.onCredentialsChange({ folder_id: ev.target.value })}
          className={INPUT}
          placeholder="01ABCDEFG..."
        />
      </Field>
      <RootPathField {...props} placeholder="フォルダ選択ボタンから選んでください" />
    </div>
  )
}

export function DropboxForm(props: FormProps) {
  return (
    <div className="space-y-3">
      <OAuthCommonFields {...props} />
      <RootPathField {...props} placeholder="/Backups/SectorTail" />
    </div>
  )
}

// ---------------------------------------------------------------------------
// FTP 系
// ---------------------------------------------------------------------------
function FtpCommonFields(props: FormProps & { tls?: boolean }) {
  const { credentials, onCredentialsChange, tls } = props
  return (
    <div className="grid gap-3 md:grid-cols-2">
      <Field label="ホスト">
        <input
          value={credentials.host || ''}
          onChange={(ev) => onCredentialsChange({ host: ev.target.value })}
          className={INPUT}
          placeholder="ftp.example.com"
        />
      </Field>
      <Field label="ポート" hint={tls ? 'Explicit 21 / Implicit 990' : '既定 21'}>
        <input
          type="number"
          value={credentials.port ?? (tls ? 21 : 21)}
          onChange={(ev) => onCredentialsChange({ port: Number(ev.target.value) })}
          className={INPUT}
        />
      </Field>
      <Field label="ユーザー名">
        <input
          value={credentials.username || ''}
          onChange={(ev) => onCredentialsChange({ username: ev.target.value })}
          className={INPUT}
          placeholder="user"
        />
      </Field>
      <Field label="パスワード">
        <input
          type="password"
          value={credentials.password || ''}
          onChange={(ev) => onCredentialsChange({ password: ev.target.value })}
          className={INPUT}
          placeholder="••••••••"
        />
      </Field>
      <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300 md:col-span-2">
        <input
          type="checkbox"
          checked={credentials.active_mode === true}
          onChange={(ev) => onCredentialsChange({ active_mode: ev.target.checked })}
          className="h-4 w-4 accent-pink-500"
        />
        アクティブモードで接続する (既定はパッシブ)
      </label>
    </div>
  )
}

export function FtpForm(props: FormProps) {
  return (
    <div className="space-y-3">
      <p className="rounded-2xl bg-amber-100 px-4 py-3 text-xs font-bold text-amber-700 dark:bg-amber-500/10 dark:text-amber-200">
        <Lock size={12} className="mr-1 inline" />
        FTP は通信が暗号化されません。FTPS / SFTP の利用を推奨します。
      </p>
      <FtpCommonFields {...props} />
      <RootPathField {...props} placeholder="/backups" />
    </div>
  )
}

export function FtpsForm(props: FormProps) {
  const { credentials, onCredentialsChange } = props
  return (
    <div className="space-y-3">
      <FtpCommonFields {...props} tls />
      <div className="grid gap-3 md:grid-cols-2">
        <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300">
          <input
            type="checkbox"
            checked={credentials.implicit_tls === true}
            onChange={(ev) => onCredentialsChange({ implicit_tls: ev.target.checked })}
            className="h-4 w-4 accent-pink-500"
          />
          Implicit FTPS を使う (既定: Explicit)
        </label>
        <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300">
          <input
            type="checkbox"
            checked={credentials.tls_verify !== false}
            onChange={(ev) => onCredentialsChange({ tls_verify: ev.target.checked })}
            className="h-4 w-4 accent-pink-500"
          />
          TLS 証明書を検証する
        </label>
      </div>
      <RootPathField {...props} placeholder="/backups" />
    </div>
  )
}

export function SftpForm(props: FormProps) {
  const { credentials, onCredentialsChange } = props
  const authMethod = credentials.auth_method || (credentials.private_key ? 'key' : 'password')
  return (
    <div className="space-y-3">
      <div className="grid gap-3 md:grid-cols-2">
        <Field label="ホスト">
          <input
            value={credentials.host || ''}
            onChange={(ev) => onCredentialsChange({ host: ev.target.value })}
            className={INPUT}
            placeholder="sftp.example.com"
          />
        </Field>
        <Field label="ポート" hint="既定 22">
          <input
            type="number"
            value={credentials.port ?? 22}
            onChange={(ev) => onCredentialsChange({ port: Number(ev.target.value) })}
            className={INPUT}
          />
        </Field>
        <Field label="ユーザー名">
          <input
            value={credentials.username || ''}
            onChange={(ev) => onCredentialsChange({ username: ev.target.value })}
            className={INPUT}
            placeholder="user"
          />
        </Field>
        <Field label="認証方式">
          <select
            value={authMethod}
            onChange={(ev) => onCredentialsChange({ auth_method: ev.target.value })}
            className={INPUT}
          >
            <option value="password">パスワード認証</option>
            <option value="key">秘密鍵認証</option>
          </select>
        </Field>
      </div>
      {authMethod === 'password' ? (
        <Field label="パスワード">
          <input
            type="password"
            value={credentials.password || ''}
            onChange={(ev) => onCredentialsChange({ password: ev.target.value })}
            className={INPUT}
            placeholder="••••••••"
          />
        </Field>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          <Field label="秘密鍵 (OpenSSH 形式)" hint="貼り付けまたはファイル選択">
            <textarea
              value={credentials.private_key || ''}
              onChange={(ev) => onCredentialsChange({ private_key: ev.target.value })}
              className={`${INPUT} h-28 font-mono`}
              placeholder={'-----BEGIN OPENSSH PRIVATE KEY-----\n...\n-----END OPENSSH PRIVATE KEY-----'}
            />
          </Field>
          <div className="space-y-3">
            <Field label="Passphrase (任意)">
              <input
                type="password"
                value={credentials.passphrase || ''}
                onChange={(ev) => onCredentialsChange({ passphrase: ev.target.value })}
                className={INPUT}
                placeholder="秘密鍵のパスフレーズ"
              />
            </Field>
            <input
              type="file"
              accept=".pem,.key,.ppk,.txt"
              onChange={(ev) => {
                const file = ev.target.files?.[0]
                if (!file) return
                file.text().then((txt) => onCredentialsChange({ private_key: txt }))
              }}
              className="text-xs"
            />
          </div>
        </div>
      )}
      <div className="grid gap-3 md:grid-cols-2">
        <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300">
          <input
            type="checkbox"
            checked={credentials.strict_host_key === true}
            onChange={(ev) => onCredentialsChange({ strict_host_key: ev.target.checked })}
            className="h-4 w-4 accent-pink-500"
          />
          known_hosts を厳格に検証する
        </label>
        <Field label="Host Key (任意)" hint="`ssh-keyscan` 出力など">
          <input
            value={credentials.host_key || ''}
            onChange={(ev) => onCredentialsChange({ host_key: ev.target.value })}
            className={INPUT}
            placeholder="sftp.example.com ssh-rsa AAAA..."
          />
        </Field>
      </div>
      <RootPathField {...props} placeholder="/home/user/backups" />
    </div>
  )
}

export function SmbForm(props: FormProps) {
  const { credentials, onCredentialsChange } = props
  return (
    <div className="space-y-3">
      <div className="grid gap-3 md:grid-cols-2">
        <Field label="サーバー (ホスト)">
          <input
            value={credentials.server || ''}
            onChange={(ev) => onCredentialsChange({ server: ev.target.value })}
            className={INPUT}
            placeholder="nas.example.local"
          />
        </Field>
        <Field label="共有名 (Share)">
          <input
            value={credentials.share || ''}
            onChange={(ev) => onCredentialsChange({ share: ev.target.value })}
            className={INPUT}
            placeholder="backup"
          />
        </Field>
        <Field label="ユーザー名">
          <input
            value={credentials.username || ''}
            onChange={(ev) => onCredentialsChange({ username: ev.target.value })}
            className={INPUT}
            placeholder="WORKGROUP\\user"
          />
        </Field>
        <Field label="パスワード">
          <input
            type="password"
            value={credentials.password || ''}
            onChange={(ev) => onCredentialsChange({ password: ev.target.value })}
            className={INPUT}
            placeholder="••••••••"
          />
        </Field>
        <Field label="ポート" hint="既定 445">
          <input
            type="number"
            value={credentials.port ?? 445}
            onChange={(ev) => onCredentialsChange({ port: Number(ev.target.value) })}
            className={INPUT}
          />
        </Field>
      </div>
      <RootPathField {...props} placeholder="subfolder/server1" />
    </div>
  )
}

// ---------------------------------------------------------------------------
// Dispatcher
// ---------------------------------------------------------------------------
import { BackupStorageType } from '@/types'

export function DestinationForm({
  type, ...rest
}: FormProps & { type: BackupStorageType }) {
  switch (type) {
    case 'local':        return <LocalForm {...rest} />
    case 's3':           return <S3Form {...rest} />
    case 'google_drive': return <GoogleDriveForm {...rest} />
    case 'onedrive':     return <OneDriveForm {...rest} />
    case 'dropbox':      return <DropboxForm {...rest} />
    case 'ftp':          return <FtpForm {...rest} />
    case 'ftps':         return <FtpsForm {...rest} />
    case 'sftp':         return <SftpForm {...rest} />
    case 'smb':
    case 'cifs':         return <SmbForm {...rest} />
    default:
      return (
        <div className="rounded-2xl bg-red-50 px-4 py-3 text-sm font-bold text-red-600 dark:bg-red-500/10">
          <Server size={14} className="mr-1 inline" />
          未知の保存先種別: {type}
        </div>
      )
  }
}

/** 保存先種別の表示ラベル */
export const STORAGE_TYPE_LABELS: Record<string, string> = {
  local: 'Local Disk',
  google_drive: 'Google Drive',
  s3: 'Amazon S3 / S3 互換',
  onedrive: 'OneDrive',
  dropbox: 'Dropbox',
  ftp: 'FTP',
  ftps: 'FTPS',
  sftp: 'SFTP',
  smb: 'SMB / CIFS',
  cifs: 'SMB / CIFS',
}

export const ALL_STORAGE_TYPES: BackupStorageType[] = [
  'local', 'google_drive', 's3', 'onedrive', 'dropbox', 'ftp', 'ftps', 'sftp', 'smb',
]
