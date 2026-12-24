'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Sends files to another server in three steps: where to, what to do about equal names, and a final check.
 * JA: 別のサーバーへファイルを送るダイアログ。送り先、同じ名前があるときの扱い、最後の確認の順に進む。
 */
import { useEffect, useState } from 'react'
import toast from 'react-hot-toast'
import FolderPicker from '@/components/files/transfer/FolderPicker'
import ChoiceCard from '@/components/ui/ChoiceCard'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SegmentedTabs from '@/components/ui/SegmentedTabs'
import { transferApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

type Operation = 'copy' | 'move'
type ConflictStrategy = 'overwrite' | 'skip' | 'overwrite_delete'
type Step = 'destination' | 'conflicts' | 'confirm'

interface EligibleServer {
  id: string
  name: string
  display_name: string
}

interface Props {
  sourceServerId: string
  sourceServerName: string
  paths: string[]
  onClose: () => void
  onStarted: () => void
  t: (key: string, params?: Record<string, string | number>) => string
}

const STRATEGIES: ConflictStrategy[] = ['overwrite', 'skip', 'overwrite_delete']

function PathList({ paths }: { paths: string[] }) {
  return (
    <ul className="custom-scrollbar max-h-32 space-y-1 overflow-y-auto rounded-2xl bg-pastel-blue/15 p-3 font-mono text-sm text-gray-700 dark:bg-dream-bg/60 dark:text-gray-200">
      {paths.map((path) => <li key={path} className="break-all">{path}</li>)}
    </ul>
  )
}

export default function TransferModal({ sourceServerId, sourceServerName, paths, onClose, onStarted, t }: Props) {
  const [step, setStep] = useState<Step>('destination')
  const [operation, setOperation] = useState<Operation>('copy')
  const [servers, setServers] = useState<EligibleServer[] | null>(null)
  const [serverId, setServerId] = useState('')
  const [folder, setFolder] = useState('')
  const [conflicts, setConflicts] = useState<string[]>([])
  const [strategy, setStrategy] = useState<ConflictStrategy>('overwrite')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    transferApi.eligibleServers()
      .then(({ data }) => {
        const list: EligibleServer[] = Array.isArray(data) ? data : data?.servers ?? []
        setServers(list.filter((server) => server.id !== sourceServerId))
      })
      .catch(() => {
        setServers([])
        toast.error(t('transfer.load_eligible_error'))
      })
  }, [sourceServerId, t])

  const target = servers?.find((server) => server.id === serverId)
  const targetName = target?.display_name || target?.name || ''

  const checkNames = async () => {
    setBusy(true)
    try {
      const { data } = await transferApi.checkConflicts({
        destination_server_id: serverId,
        destination_dir: folder,
        names: paths.map((path) => path.split('/').filter(Boolean).pop() || path),
        source_server_id: sourceServerId,
      })
      const found: string[] = data.conflicts ?? []
      setConflicts(found)
      setStep(found.length > 0 ? 'conflicts' : 'confirm')
    } catch (err) {
      toast.error(extractErrorMessage(err, t('transfer.start_error'), t))
    } finally {
      setBusy(false)
    }
  }

  const start = async () => {
    setBusy(true)
    try {
      await transferApi.transfer({
        source_server_id: sourceServerId,
        destination_server_id: serverId,
        paths,
        destination_dir: folder,
        operation,
        conflict_strategy: strategy,
      })
      toast.success(t('transfer.started_toast'))
      onStarted()
      onClose()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('transfer.start_error'), t))
    } finally {
      setBusy(false)
    }
  }

  const forward = {
    destination: { label: t('common.next'), run: checkNames, disabled: !target },
    conflicts: { label: t('common.next'), run: () => setStep('confirm'), disabled: false },
    confirm: { label: t(busy ? 'transfer.processing' : operation === 'copy' ? 'transfer.execute_copy' : 'transfer.execute_move'), run: start, disabled: false },
  }[step]
  const goBack = () => {
    if (step === 'destination') onClose()
    else setStep(step === 'confirm' && conflicts.length > 0 ? 'conflicts' : 'destination')
  }
  const title = { destination: 'transfer.modal_title', conflicts: 'transfer.conflict_title', confirm: 'transfer.confirm_title' }[step]

  return (
    <Dialog
      open
      onClose={() => { if (!busy) onClose() }}
      closeOnBackdrop={false}
      title={t(title)}
      footer={(
        <>
          <button type="button" onClick={goBack} disabled={busy} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t(step === 'destination' ? 'common.cancel' : 'common.back')}</button>
          <button type="button" onClick={() => void forward.run()} disabled={busy || forward.disabled} className="btn-puffy min-h-12 flex-1 px-5 text-base disabled:opacity-50">{forward.label}</button>
        </>
      )}
    >
      {step === 'destination' && (
        <div className="space-y-5">
          <section className="space-y-2">
            <h3 className="text-sm font-bold text-gray-700 dark:text-gray-100">{t('transfer.modal_targets', { count: paths.length })}</h3>
            <PathList paths={paths} />
          </section>
          {servers?.length === 0 ? (
            <p className="rounded-2xl bg-amber-50 px-4 py-3 text-sm font-semibold text-amber-800 dark:bg-amber-500/10 dark:text-amber-200">{t('transfer.no_eligible_servers')}</p>
          ) : (
            <Field label={t('transfer.dest_server_label')}>
              <select value={serverId} onChange={(event) => { setServerId(event.target.value); setFolder('') }} disabled={servers === null} className={INPUT_CLASS}>
                <option value="">{t(servers === null ? 'common.loading' : 'transfer.select_server')}</option>
                {servers?.map((server) => <option key={server.id} value={server.id}>{server.display_name || server.name}</option>)}
              </select>
            </Field>
          )}
          {target && (
            <section className="space-y-2">
              <h3 className="text-sm font-bold text-gray-700 dark:text-gray-100">{t('transfer.dest_dir_label')}</h3>
              <FolderPicker key={serverId} serverId={serverId} serverName={targetName} path={folder} onChange={setFolder} t={t} />
            </section>
          )}
          <section className="space-y-2">
            <h3 className="text-sm font-bold text-gray-700 dark:text-gray-100">{t('transfer.operation_label')}</h3>
            <SegmentedTabs label={t('transfer.operation_label')} value={operation} onChange={setOperation} options={[{ key: 'copy', label: t('transfer.copy_btn_label') }, { key: 'move', label: t('transfer.move_btn_label') }]} className="w-full" />
          </section>
        </div>
      )}
      {step === 'conflicts' && (
        <div className="space-y-4">
          <p className="text-sm text-gray-600 dark:text-gray-300">{t('transfer.conflict_body', { count: conflicts.length })}</p>
          <PathList paths={conflicts} />
          <div role="radiogroup" aria-label={t('transfer.confirm_conflict')} className="space-y-2.5">
            {STRATEGIES.map((key) => (
              <ChoiceCard key={key} selected={strategy === key} onSelect={() => setStrategy(key)} title={t(`transfer.conflict_strategy_${key}`)} description={t(`transfer.conflict_strategy_${key}_desc`)} />
            ))}
          </div>
        </div>
      )}
      {step === 'confirm' && (
        <div className="space-y-4">
          <dl className="space-y-2 text-sm">
            {[
              [t('transfer.confirm_source'), sourceServerName],
              [t('transfer.confirm_destination'), `${targetName} / ${folder}`],
              [t('transfer.confirm_operation'), t(operation === 'copy' ? 'transfer.copy_btn_label' : 'transfer.move_btn_label')],
              ...(conflicts.length > 0 ? [[t('transfer.confirm_conflict'), t(`transfer.conflict_strategy_${strategy}`)]] : []),
            ].map(([label, value]) => (
              <div key={label} className="flex gap-3">
                <dt className="w-28 shrink-0 font-bold text-gray-600 dark:text-gray-300">{label}</dt>
                <dd className="min-w-0 break-all font-semibold text-gray-800 dark:text-gray-100">{value}</dd>
              </div>
            ))}
          </dl>
          <PathList paths={paths} />
        </div>
      )}
    </Dialog>
  )
}
