'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Java runtime manager page providing runtime installation, compatibility lookup with 1-click install, and removal.
 * JA: Java ランタイム管理ページ（導入済み一覧、サーバー種別対応の互換チェックとワンクリック導入、安全削除）。
 */

import { Download, Info, RefreshCw, Search, X } from 'lucide-react'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import JavaInstalledTable from '@/components/admin/JavaInstalledTable'
import JavaVersionQuickRefCard from '@/components/admin/JavaVersionQuickRefCard'
import AppLayout from '@/components/layout/AppLayout'
import { useI18n } from '@/contexts/I18nContext'
import { useJavaManager } from '@/hooks/useJavaManager'
import { ALL_SERVER_TYPES, SUPPORTED_JAVA_LTS_VERSIONS } from '@/lib/serverTypes'
import { translateI18nText } from '@/lib/utils'

const INPUT_CLASS =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm font-semibold focus:border-pastel-blue focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white'

export default function JavaManagementPage() {
  const { t } = useI18n()
  const {
    javas,
    loading,
    systemInfo,
    mcVersion,
    setMcVersion,
    serverType,
    setServerType,
    isCustomMcVersion,
    setIsCustomMcVersion,
    requiredMajor,
    isRequiredInstalled,
    requiredLoading,
    downloadVersion,
    setDownloadVersion,
    isCustomDownloadVersion,
    setIsCustomDownloadVersion,
    downloading,
    activeTask,
    deleteTarget,
    setDeleteTarget,
    deletingVersion,
    isTermux,
    loadInstalled,
    requestDelete,
    confirmDelete,
    checkRequiredJava,
    downloadMajor,
    download,
  } = useJavaManager(t)

  return (
    <AppLayout requiredPermission="menu.settings.read" title={t('java.page_title')} maxWidth="standard">
      <div className="mx-auto w-full max-w-6xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-gray-500 dark:text-gray-400">{t('java.description')}</p>
          <button
            type="button"
            onClick={() => void loadInstalled()}
            disabled={loading}
            className="btn-puffy inline-flex items-center gap-2 px-3 py-2 text-sm font-bold text-gray-800 disabled:opacity-50"
          >
            <RefreshCw size={15} className={loading ? 'animate-spin' : ''} /> {t('common.refresh')}
          </button>
        </div>

        <JavaInstalledTable
          javas={javas} loading={loading} isTermux={isTermux} systemInfo={systemInfo}
          deletingVersion={deletingVersion} onRequestDelete={requestDelete}
        />

        <JavaVersionQuickRefCard onSelectMajor={(v) => { setIsCustomDownloadVersion(false); setDownloadVersion(String(v)) }} />

        <div className="grid items-stretch gap-6 md:grid-cols-2">
          <section className="card-puffy flex flex-col p-6">
            <div className="flex-1 space-y-3">
              <div className="flex items-center gap-2">
                <Search size={21} className="text-pastel-pink" />
                <h2 className="text-xl font-black text-gray-800 dark:text-white">{t('java.required.title')}</h2>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-bold text-gray-600 dark:text-gray-300">
                  {t('java.required.server_type_label')}
                </label>
                <select
                  value={serverType}
                  onChange={(e) => setServerType(e.target.value)}
                  className={INPUT_CLASS}
                >
                  <option value="">{t('java.required.server_type_any')}</option>
                  {ALL_SERVER_TYPES.filter((st) => st !== 'bedrock').map((st) => (
                    <option key={st} value={st}>
                      {t(`server.type.${st}`) || st}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-bold text-gray-600 dark:text-gray-300">
                  {t('java.required.input_label')}
                </label>
                <div className="flex gap-2">
                  {isCustomMcVersion ? (
                    <div className="relative flex-1">
                      <input
                        autoFocus
                        value={mcVersion}
                        onChange={(event) => setMcVersion(event.target.value)}
                        onKeyDown={(event) => {
                          if (event.key === 'Enter') void checkRequiredJava()
                        }}
                        className={INPUT_CLASS}
                        placeholder="1.21.4"
                      />
                      <button
                        type="button"
                        onClick={() => { setIsCustomMcVersion(false); setMcVersion('1.21.4') }}
                        className="absolute right-3 top-1/2 -translate-y-1/2 p-1 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200"
                        title={t('common.cancel')}
                      >
                        <X size={16} />
                      </button>
                    </div>
                  ) : (
                    <select
                      value={mcVersion}
                      onChange={(event) => {
                        if (event.target.value === 'custom') {
                          setIsCustomMcVersion(true)
                          setMcVersion('')
                        } else {
                          setMcVersion(event.target.value)
                        }
                      }}
                      className={INPUT_CLASS}
                    >
                      <option value="26.1">26.1</option>
                      <option value="1.21.4">1.21.4</option>
                      <option value="1.21.1">1.21.1</option>
                      <option value="1.20.6">1.20.6</option>
                      <option value="1.20.4">1.20.4</option>
                      <option value="1.20.1">1.20.1</option>
                      <option value="1.19.4">1.19.4</option>
                      <option value="1.18.2">1.18.2</option>
                      <option value="1.17.1">1.17.1</option>
                      <option value="1.16.5">1.16.5</option>
                      <option value="1.12.2">1.12.2</option>
                      <option value="1.8.8">1.8.8</option>
                      <option value="1.7.10">1.7.10</option>
                      <option value="custom">{t('java.custom_input')}</option>
                    </select>
                  )}
                  <button
                    type="button"
                    onClick={() => void checkRequiredJava()}
                    disabled={requiredLoading}
                    className="btn-puffy shrink-0 px-4 py-2.5 text-sm font-bold text-gray-800 disabled:opacity-50"
                  >
                    {requiredLoading ? <RefreshCw size={15} className="animate-spin" /> : t('java.required.check_button')}
                  </button>
                </div>
              </div>

              {requiredMajor !== null && (
                <div className="space-y-2 rounded-2xl bg-pastel-blue/10 px-4 py-3 text-sm font-bold text-gray-700 dark:text-gray-200">
                  <p>{t('java.required.result', { major: requiredMajor })}</p>
                  {isRequiredInstalled ? (
                    <p className="text-xs text-emerald-600 dark:text-emerald-300">
                      {t('java.required.already_installed', { major: requiredMajor })}
                    </p>
                  ) : !isTermux ? (
                    <button
                      type="button"
                      disabled={downloading}
                      onClick={() => void downloadMajor(requiredMajor)}
                      className="btn-puffy btn-puffy-green inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-black text-gray-800 disabled:opacity-50"
                    >
                      <Download size={13} />
                      <span>{t('java.required.install_cta', { major: requiredMajor })}</span>
                    </button>
                  ) : null}
                </div>
              )}
            </div>
          </section>

          <section className="card-puffy flex flex-col p-6">
            <div className="flex-1 space-y-3">
              <div className="flex items-center gap-2">
                <Download size={21} className="text-pastel-blue" />
                <h2 className="text-xl font-black text-gray-800 dark:text-white">{t('java.download.title')}</h2>
              </div>
              <div>
                <label className="mb-1.5 block text-sm font-bold text-gray-700 dark:text-white">
                  {t('java.download.major_label')}
                </label>
                {isCustomDownloadVersion ? (
                  <div className="relative">
                    <input
                      autoFocus
                      inputMode="numeric"
                      value={downloadVersion}
                      onChange={(event) => setDownloadVersion(event.target.value)}
                      className={INPUT_CLASS}
                      placeholder="25"
                    />
                    <button
                      type="button"
                      onClick={() => { setIsCustomDownloadVersion(false); setDownloadVersion('25') }}
                      className="absolute right-3 top-1/2 -translate-y-1/2 p-1 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200"
                      title={t('common.cancel')}
                    >
                      <X size={16} />
                    </button>
                  </div>
                ) : (
                  <select
                    value={downloadVersion}
                    onChange={(event) => {
                      if (event.target.value === 'custom') {
                        setIsCustomDownloadVersion(true)
                        setDownloadVersion('')
                      } else {
                        setDownloadVersion(event.target.value)
                      }
                    }}
                    className={INPUT_CLASS}
                  >
                    {SUPPORTED_JAVA_LTS_VERSIONS.map((ver) => (
                      <option key={ver} value={String(ver)}>
                        {ver === 25 ? t('java.option_lts_latest', { version: ver }) : t('java.option_lts', { version: ver })}
                      </option>
                    ))}
                    <option value="custom">{t('java.custom_input')}</option>
                  </select>
                )}
              </div>
              {isTermux && (
                <div className="flex items-start gap-2 rounded-2xl border border-amber-300/60 bg-amber-50 px-3 py-3 text-xs text-amber-700 dark:border-amber-700/40 dark:bg-amber-900/20 dark:text-amber-300">
                  <Info size={16} className="mt-0.5 shrink-0" /> <span>{t('java.termux_hint')}</span>
                </div>
              )}
              {activeTask && activeTask.status === 'running' && (
                <div className="space-y-1.5 rounded-2xl bg-pastel-blue/10 p-3 dark:bg-dream-bg">
                  <div className="flex items-center justify-between text-xs font-bold text-gray-600 dark:text-gray-300">
                    <span>{activeTask.detail ? translateI18nText(activeTask.detail, t) : t('tasks.phase_downloading')}</span>
                    <span>{activeTask.progress}%</span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-gray-100 dark:bg-dream-surface">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-pastel-blue to-pastel-pink transition-all duration-300"
                      style={{ width: `${activeTask.progress}%` }}
                    />
                  </div>
                </div>
              )}
            </div>
            <div className="mt-auto pt-4">
              <button
                type="button"
                onClick={() => void download()}
                disabled={downloading || isTermux}
                title={isTermux ? t('java.termux_hint') : undefined}
                className="btn-puffy flex w-full items-center justify-center gap-2 px-4 py-2.5 text-sm font-black text-gray-800 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {downloading ? <RefreshCw size={15} className="animate-spin" /> : <Download size={15} />}{' '}
                {t('java.download.button')}
              </button>
            </div>
          </section>
        </div>
      </div>

      <ConfirmActionModal
        open={Boolean(deleteTarget)}
        tone="danger"
        title={t('java.action.delete')}
        description={deleteTarget?.version ? t('java.delete.confirm', { version: deleteTarget.version }) : ''}
        confirmLabel={t('java.action.delete')}
        loading={Boolean(deleteTarget && deletingVersion === deleteTarget.version)}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => void confirmDelete()}
      />
    </AppLayout>
  )
}
