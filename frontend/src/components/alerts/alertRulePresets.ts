// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Beginner preset definitions for one-click alert rule configuration.
 * JA: ワンクリックで推奨アラート閾値を適用する初心者向けルールプリセット定義。
 */

import type { AlertRuleFormData } from './AlertRuleModal'

export interface AlertRulePreset {
  id: 'high_cpu' | 'high_memory' | 'low_tps' | 'low_disk' | 'high_mspt' | 'low_uptime' | 'player_spike'
  labelKey: string
  patch: Partial<AlertRuleFormData>
}

export const ALERT_RULE_PRESETS: AlertRulePreset[] = [
  {
    id: 'high_cpu',
    labelKey: 'alerts.preset_high_cpu',
    patch: {
      metric: 'cpu_percent',
      operator: 'ge',
      threshold: 85,
      unit: '%',
      duration_seconds: 180,
      severity: 'warning',
    },
  },
  {
    id: 'high_memory',
    labelKey: 'alerts.preset_high_memory',
    patch: {
      metric: 'memory_mb',
      operator: 'ge',
      threshold: 4096,
      unit: 'MB',
      duration_seconds: 180,
      severity: 'warning',
    },
  },
  {
    id: 'low_tps',
    labelKey: 'alerts.preset_low_tps',
    patch: {
      metric: 'tps',
      operator: 'lt',
      threshold: 16,
      unit: '',
      duration_seconds: 120,
      severity: 'critical',
    },
  },
  {
    id: 'low_disk',
    labelKey: 'alerts.preset_low_disk',
    patch: {
      metric: 'disk_free_mb',
      operator: 'le',
      threshold: 2048,
      unit: 'MB',
      duration_seconds: 300,
      severity: 'warning',
    },
  },
  {
    id: 'high_mspt',
    labelKey: 'alerts.preset_high_mspt',
    patch: {
      metric: 'mspt',
      operator: 'ge',
      threshold: 45,
      unit: 'ms',
      duration_seconds: 120,
      severity: 'warning',
    },
  },
  {
    id: 'low_uptime',
    labelKey: 'alerts.preset_low_uptime',
    patch: {
      metric: 'uptime_percent',
      operator: 'lt',
      threshold: 95,
      unit: '%',
      duration_seconds: 300,
      severity: 'critical',
    },
  },
  {
    id: 'player_spike',
    labelKey: 'alerts.preset_player_spike',
    patch: {
      metric: 'player_count',
      operator: 'anomaly_spike',
      threshold: 50,
      unit: '%',
      duration_seconds: 60,
      severity: 'info',
    },
  },
]
