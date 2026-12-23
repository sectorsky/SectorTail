// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Chart.js color palette definitions and alpha channel utilities conforming to design tokens.
 * JA: デザイントークンに準拠したChart.js向けカラーパレット定義およびアルファ値調整関数。
 */

export const EVENT_COLORS: Record<string, string> = {
  'server.start': '#4CAF7D',
  'server.stop': '#9E9E9E',
  'server.restart': '#5C7CFF',
  'server.crash': '#E5484D',
  'backup.start': '#85C1FF',
  'backup.success': '#63B995',
  'backup.failed': '#E5484D',
  'restore.start': '#C58FFF',
  'restore.success': '#C58FFF',
  'restore.failed': '#E5484D',
  'automation.execute': '#FFB020',
  audit: '#B0BEC5',
  anomaly_zscore: '#FF85A1',
  anomaly_spike: '#FFE085',
  anomaly_burst_missing: '#C085FF',
}

export const CHART_PALETTE = {
  cpu: { border: '#85c1ff', bg: 'rgba(133, 193, 255, 0.1)' },
  memory: { border: '#cdb4db', bg: 'rgba(205, 180, 219, 0.1)' },
  tps: { border: '#b9f0c0', bg: 'rgba(185, 240, 192, 0.1)' },
  players: { border: '#ffc8dd', bg: 'rgba(255, 200, 221, 0.1)' },
  mspt: { border: '#ff85a1', bg: 'rgba(255, 133, 161, 0.1)' },
}

export const CHART_GRID_COLOR = 'rgba(189, 224, 254, 0.1)'
export const CHART_TEXT_COLOR = '#B0BEC5'
