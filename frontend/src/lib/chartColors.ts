// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Colors of the event markers on charts.
 * JA: グラフに重ねる出来事の印の色。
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

export const CHART_TEXT_COLOR = '#B0BEC5'
