'use client';

/**
 * EN: Java runtime manager page providing runtime installation, version scanning, and removal.
 * JA: ランタイムのインストール、バージョン走査、および削除を提供するJava管理ページ。
 */

import { useEffect, useState } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import { javaApi, serverApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { SUPPORTED_JAVA_LTS_VERSIONS } from '@/lib/serverTypes'
import { extractErrorMessage } from '@/lib/utils'
import { Download, Info, RefreshCw, Search, Terminal, Trash2, X } from 'lucide-react'
import toast from 'react-hot-toast'

type JavaRuntime = {
  version?: string
  major?: number
  path?: string
  vendor?: string
  arch?: string
  installed?: boolean
  server_count?: number
}

type SystemInfo = {
  os?: string
  is_termux?: boolean
}

const INPUT_CLASS =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm font-semibold focus:border-pastel-blue focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white'

export default function JavaManagementPage() {
  const { t } = useI18n()
  const [javas, setJavas] = useState<JavaRuntime[]>([])
  const [loading, setLoading] = useState(true)
  const [systemInfo, setSystemInfo] = useState<SystemInfo | null>(null)
  const [mcVersion, setMcVersion] = useState('1.21.4')
  const [isCustomMcVersion, setIsCustomMcVersion] = useState(false)
  const [requiredMajor, setRequiredMajor] = useState<number | null>(null)
  const [requiredLoading, setRequiredLoading] = useState(false)
  const [downloadVersion, setDownloadVersion] = useState('25')
  const [isCustomDownloadVersion, setIsCustomDownloadVersion] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [deletingVersion, setDeletingVersion] = useState<string | null>(null)
  const isTermux = systemInfo?.is_termux === true || systemInfo?.os === 'termux'

  const loadInstalled = async () => {
    setLoading(true)
    try {
      const response = await javaApi.installed()
      setJavas(response.data.javas ?? [])
    } catch (error) {
      toast.error(extractErrorMessage(error, t('java.error.load_failed'), t))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadInstalled()
    // EN: Fetch host system info on a best-effort basis to detect Termux environments.
    // JA: Termux 環境判定のため、ベストエフォートでホストシステム情報を取得する。
    serverApi
      .systemInfo()
      .then((response) => setSystemInfo(response.data))
      .catch(() => setSystemInfo(null))
  }, [])

  const handleDelete = async (item: JavaRuntime) => {
    const version = item.version
    if (!version) return
    if (item.server_count && item.server_count > 0) {
      toast.error(t('java.delete.in_use', { count: item.server_count }))
      return
    }
    if (!window.confirm(t('java.delete.confirm', { version }))) {
      return
    }
    setDeletingVersion(version)
    try {
      await javaApi.delete(version)
      toast.success(t('java.delete.success', { version }))
      await loadInstalled()
    } catch (error) {
      toast.error(extractErrorMessage(error, t('server_settings.save_error'), t))
    } finally {
      setDeletingVersion(null)
    }
  }

  const checkRequiredJava = async () => {
    if (!mcVersion.trim()) return
    setRequiredLoading(true)
    try {
      const response = await javaApi.required(mcVersion.trim())
      setRequiredMajor(response.data.required_major ?? response.data.java_version ?? null)
    } catch (error) {
      toast.error(extractErrorMessage(error, t('java.error.required_failed'), t))
      setRequiredMajor(null)
    } finally {
      setRequiredLoading(false)
    }
  }

  const download = async () => {
    const major = Number(downloadVersion)
    if (!Number.isInteger(major) || major < 8 || major > 99) {
      toast.error(t('java.error.invalid_version'))
      return
    }
    setDownloading(true)
    try {
      const response = await javaApi.download(major)
      if (!response.data.success) {
        throw new Error(t('java.error.download_failed'))
      }
      toast.success(t('java.download.started', { version: major }))
      window.dispatchEvent(new CustomEvent('task-started'))
      await loadInstalled()
    } catch (error) {
      toast.error(extractErrorMessage(error, t('java.error.download_failed'), t))
    } finally {
      setDownloading(false)
    }
  }

  return (
    <AppLayout requiredPermission="menu.settings.read" title={t('java.page_title')}>
      <div className="max-w-4xl space-y-6">
        <div className="flex items-center justify-between gap-3">
          <p className="text-sm text-gray-500 dark:text-gray-400">{t('java.description')}</p>
          <button
            type="button"
            onClick={() => void loadInstalled()}
            disabled={loading}
            className="btn-puffy inline-flex items-center gap-2 px-3 py-2 text-sm font-bold text-gray-700 disabled:opacity-50"
          >
            <RefreshCw size={15} className={loading ? 'animate-spin' : ''} /> {t('common.refresh')}
          </button>
        </div>

        <section className="card-puffy p-6">
          <div className="mb-4 flex items-center gap-2">
            <Terminal size={21} className="text-pastel-blue" />
            <h2 className="text-xl font-black text-gray-800 dark:text-white">{t('java.installed.title')}</h2>
          </div>
          {loading ? (
            <div className="py-8 text-center text-sm text-gray-400">{t('common.loading')}</div>
          ) : javas.length === 0 ? (
            <div className="rounded-2xl bg-pastel-blue/10 px-4 py-5 text-center text-sm text-gray-500">
              {t('java.installed.empty')}
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[680px] text-sm">
                <thead>
                  <tr className="border-b-2 border-pastel-blue/20 text-left text-xs font-black text-gray-500 dark:text-gray-300">
                    <th className="px-3 py-2 whitespace-nowrap">{t('java.column.major')}</th>
                    <th className="px-3 py-2 whitespace-nowrap w-1/2">{t('java.column.path')}</th>
                    <th className="px-3 py-2 whitespace-nowrap">{t('java.column.vendor')}</th>
                    <th className="px-3 py-2 whitespace-nowrap">{t('java.column.arch')}</th>
                    <th className="px-3 py-2 whitespace-nowrap">{t('java.column.platform')}</th>
                    <th className="px-3 py-2 whitespace-nowrap text-center">{t('java.column.servers')}</th>
                    <th className="px-3 py-2 whitespace-nowrap text-right">{t('java.column.actions')}</th>
                  </tr>
                </thead>
                <tbody>
                  {javas.map((item, index) => (
                    <tr key={`${item.version ?? 'java'}-${index}`} className="border-b border-pastel-blue/10">
                      <td className="px-3 py-3 font-bold text-gray-700 dark:text-white">
                        {item.version ?? t('common.unknown')}
                      </td>
                      <td className="px-3 font-mono text-xs text-gray-500 max-w-[340px]">
                        <div className="overflow-x-auto whitespace-nowrap py-3 custom-scrollbar">
                          {item.path ?? t('common.unknown')}
                        </div>
                      </td>
                      <td className="px-3 py-3 text-gray-500">{item.vendor ?? t('common.unknown')}</td>
                      <td className="px-3 py-3 text-gray-500">{item.arch ?? t('common.unknown')}</td>
                      <td className="px-3 py-3 text-gray-500">
                        {isTermux ? t('java.platform.termux') : (systemInfo?.os ?? t('common.unknown'))}
                      </td>
                      <td className="px-3 py-3 text-center">
                        <span
                          className={`inline-flex items-center justify-center px-2 py-0.5 rounded-full text-xs font-bold ${
                            (item.server_count ?? 0) > 0
                              ? 'bg-pastel-blue/20 text-pastel-blue dark:bg-pastel-blue/30 dark:text-blue-300'
                              : 'bg-gray-100 text-gray-400 dark:bg-dream-border dark:text-gray-400'
                          }`}
                        >
                          {item.server_count ?? 0}
                        </span>
                      </td>
                      <td className="px-3 py-3 text-right">
                        <button
                          type="button"
                          onClick={() => void handleDelete(item)}
                          disabled={deletingVersion === item.version || (item.server_count ?? 0) > 0}
                          title={
                            (item.server_count ?? 0) > 0
                              ? t('java.delete.in_use', { count: item.server_count ?? 0 })
                              : t('java.action.delete')
                          }
                          className="btn-puffy px-2.5 py-1 text-xs font-bold text-red-500 hover:text-red-600 dark:text-red-400 disabled:opacity-40 inline-flex items-center gap-1"
                        >
                          {deletingVersion === item.version ? (
                            <RefreshCw size={12} className="animate-spin" />
                          ) : (
                            <Trash2 size={12} />
                          )}
                          <span>{t('java.action.delete')}</span>
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <div className="grid gap-6 md:grid-cols-2">
          <section className="card-puffy p-6">
            <div className="mb-4 flex items-center gap-2">
              <Search size={21} className="text-pastel-pink" />
              <h2 className="text-xl font-black text-gray-800 dark:text-white">{t('java.required.title')}</h2>
            </div>
            <label className="mb-2 block text-sm font-bold text-gray-700 dark:text-white">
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
                    onClick={() => {
                      setIsCustomMcVersion(false)
                      setMcVersion('1.21.4')
                    }}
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
                className="btn-puffy shrink-0 px-4 text-sm font-bold text-gray-700 disabled:opacity-50"
              >
                {requiredLoading ? <RefreshCw size={15} className="animate-spin" /> : t('java.required.check_button')}
              </button>
            </div>
            {requiredMajor !== null && (
              <p className="mt-4 rounded-2xl bg-pastel-blue/10 px-4 py-3 text-sm font-bold text-gray-700 dark:text-gray-200">
                {t('java.required.result', { major: requiredMajor })}
              </p>
            )}
          </section>

          <section className="card-puffy p-6">
            <div className="mb-4 flex items-center gap-2">
              <Download size={21} className="text-pastel-blue" />
              <h2 className="text-xl font-black text-gray-800 dark:text-white">{t('java.download.title')}</h2>
            </div>
            <label className="mb-2 block text-sm font-bold text-gray-700 dark:text-white">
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
                  onClick={() => {
                    setIsCustomDownloadVersion(false)
                    setDownloadVersion('25')
                  }}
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
                    {ver === 25
                      ? t('java.option_lts_latest', { version: ver })
                      : t('java.option_lts', { version: ver })}
                  </option>
                ))}
                <option value="custom">{t('java.custom_input')}</option>
              </select>
            )}
            {isTermux && (
              <div className="mt-4 flex items-start gap-2 rounded-2xl border border-amber-300/60 bg-amber-50 px-3 py-3 text-xs text-amber-700 dark:border-amber-700/40 dark:bg-amber-900/20 dark:text-amber-300">
                <Info size={16} className="mt-0.5 shrink-0" /> <span>{t('java.termux_hint')}</span>
              </div>
            )}
            <button
              type="button"
              onClick={() => void download()}
              disabled={downloading || isTermux}
              title={isTermux ? t('java.termux_hint') : undefined}
              className="btn-puffy mt-4 flex w-full items-center justify-center gap-2 px-4 py-2.5 text-sm font-black text-gray-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {downloading ? <RefreshCw size={15} className="animate-spin" /> : <Download size={15} />}{' '}
              {t('java.download.button')}
            </button>
          </section>
        </div>
      </div>
    </AppLayout>
  )
}
