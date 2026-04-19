'use client'
import { Cloud, Plus, Trash2 } from 'lucide-react'
import { v4 as uuidv4 } from 'uuid'

import { BackupStorageTarget, BackupStorageType } from '@/types'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  value: BackupStorageTarget[]
  onChange: (targets: BackupStorageTarget[]) => void
}

const STORAGE_TYPES: BackupStorageType[] = ['google_drive', 's3', 'onedrive', 'dropbox', 'ftp', 'ftps', 'sftp', 'smb', 'cifs']
const INPUT = 'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-bg dark:text-white'

export default function BackupStorageTargetsEditor({ value, onChange }: Props) {
  const { t } = useI18n()

  const update = (id: string, patch: Partial<BackupStorageTarget>) => {
    onChange(value.map((target) => (target.id === id ? { ...target, ...patch } : target)))
  }

  const add = () => {
    onChange([
      ...value,
      {
        id: uuidv4(),
        name: `target-${value.length + 1}`,
        storage_type: 's3',
        remote_path: '',
        priority: value.length + 1,
        is_enabled: true,
        credentials_json: '{\n  \n}',
      },
    ])
  }

  const remove = (id: string) => onChange(value.filter((target) => target.id !== id))

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between rounded-[28px] border border-pastel-blue/30 bg-white/60 px-4 py-3 dark:border-dream-border dark:bg-dream-surface/70">
        <div>
          <p className="text-sm font-black text-gray-700 dark:text-white">{t('backup.storage_targets')}</p>
          <p className="text-xs text-gray-400">{t('backup.storage_targets_hint')}</p>
        </div>
        <button type="button" onClick={add} className="btn-puffy px-4 py-2 text-sm font-bold text-gray-700">
          <Plus size={14} className="mr-1 inline" />
          {t('backup.add_storage_target')}
        </button>
      </div>
      {value.map((target) => (
        <div key={target.id} className="space-y-3 rounded-[28px] border border-pastel-pink/30 bg-gradient-to-br from-white to-pastel-pink/10 p-4 dark:border-dream-border dark:from-dream-surface dark:to-dream-bg">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-sm font-black text-gray-700 dark:text-white">
              <Cloud size={16} className="text-pink-400" />
              {target.name || t('backup.storage_target')}
            </div>
            <button type="button" onClick={() => remove(target.id)} className="rounded-2xl p-3 text-red-400 transition hover:bg-red-50 dark:hover:bg-red-500/10">
              <Trash2 size={16} />
            </button>
          </div>
          <div className="grid gap-3 md:grid-cols-2">
            <input value={target.name} onChange={(event) => update(target.id, { name: event.target.value })} className={INPUT} placeholder={t('backup.storage_name_placeholder')} />
            <select value={target.storage_type} onChange={(event) => update(target.id, { storage_type: event.target.value as BackupStorageType })} className={INPUT}>
              {STORAGE_TYPES.map((item) => <option key={item} value={item}>{item}</option>)}
            </select>
            <input value={target.remote_path} onChange={(event) => update(target.id, { remote_path: event.target.value })} className={INPUT} placeholder={t('backup.storage_remote_path')} />
            <input type="number" min="1" value={target.priority} onChange={(event) => update(target.id, { priority: Number(event.target.value) })} className={INPUT} placeholder={t('backup.storage_priority')} />
          </div>
          <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300">
            <input type="checkbox" checked={target.is_enabled} onChange={(event) => update(target.id, { is_enabled: event.target.checked })} className="h-4 w-4 accent-pink-500" />
            {t('backup.storage_enabled')}
          </label>
          <textarea value={target.credentials_json} onChange={(event) => update(target.id, { credentials_json: event.target.value })} className={`${INPUT} h-28 font-mono`} placeholder={t('backup.storage_credentials_placeholder')} />
        </div>
      ))}
      {value.length === 0 && <div className="rounded-[28px] border-2 border-dashed border-pastel-blue/30 px-4 py-10 text-center text-sm text-gray-400 dark:border-dream-border">{t('backup.storage_targets_empty')}</div>}
    </div>
  )
}
