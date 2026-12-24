// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Index of the server settings, so a setting can be found without knowing which tab holds it.
 * JA: サーバー設定の索引。どのタブにあるかを知らなくても、名前から探せるようにする。
 */
import type { ServerSettingsTabId } from '@/lib/serverSettings'
import { isProxyServerType } from '@/lib/serverTypes'

type Edition = 'java' | 'bedrock' | 'proxy'

export interface SettingEntry {
  id: string
  tab: ServerSettingsTabId
  labelKey: string
  /** EN: Words people may type instead of the label, including the technical name. JA: 見出しのほかに入力されそうな言葉。技術的な名前も含む。 */
  words: string
  editions: Edition[]
}

const ALL: Edition[] = ['java', 'bedrock', 'proxy']
const GAME: Edition[] = ['java', 'bedrock']
const JVM: Edition[] = ['java', 'proxy']

export const PROPERTY_PREFIX = 'property:'

const property = (key: string, editions: Edition[], words = ''): SettingEntry => ({
  id: `${PROPERTY_PREFIX}${key}`,
  tab: 'properties',
  labelKey: `server_properties_fields.${key}.label`,
  words: `${key} ${words}`,
  editions,
})

export const SETTING_ENTRIES: readonly SettingEntry[] = [
  { id: 'display_name', tab: 'general', labelKey: 'server_settings.display_name', words: 'name 名前 サーバー名', editions: ALL },
  { id: 'motd', tab: 'general', labelKey: 'server_settings.motd', words: 'motd server-name 説明 紹介', editions: GAME },
  { id: 'port', tab: 'general', labelKey: 'server_settings.port', words: 'port server-port', editions: ALL },
  { id: 'port_secondary', tab: 'general', labelKey: 'server_settings.port_secondary', words: 'query ipv6 query.port server-portv6', editions: GAME },
  { id: 'icon', tab: 'general', labelKey: 'server_settings.icon_title', words: 'icon image 画像', editions: ALL },
  { id: 'tags', tab: 'general', labelKey: 'server_tags.title', words: 'tag label ラベル 分類', editions: ALL },
  { id: 'memory', tab: 'runtime', labelKey: 'server_settings.max_memory', words: 'memory ram xmx xms メモリ', editions: JVM },
  { id: 'java', tab: 'runtime', labelKey: 'server_settings.java_version', words: 'java jdk', editions: JVM },
  { id: 'auto_start', tab: 'runtime', labelKey: 'server_settings.auto_start_on_boot', words: 'boot autostart 自動起動', editions: ALL },
  { id: 'auto_restart', tab: 'runtime', labelKey: 'server_settings.auto_restart_on_crash', words: 'crash restart クラッシュ 再起動', editions: ALL },
  { id: 'gc', tab: 'runtime', labelKey: 'server_settings.gc_presets_label', words: 'gc aikar zgc g1gc', editions: JVM },
  { id: 'jvm_args', tab: 'runtime', labelKey: 'server_settings.jvm_args', words: 'jvm args flags 引数', editions: JVM },
  { id: 'launch_file', tab: 'runtime', labelKey: 'server_settings.launch_file', words: 'jar launch 起動ファイル', editions: ALL },
  { id: 'limits', tab: 'runtime', labelKey: 'resource_limits.title', words: 'cpu rss quota limit 上限', editions: ALL },
  property('gamemode', GAME, 'サバイバル クリエイティブ survival creative'),
  property('difficulty', GAME, 'ピースフル ノーマル ハード peaceful hard'),
  property('max-players', GAME, '人数 players'),
  property('pvp', ['java'], '対戦'),
  property('white-list', ['java'], 'ホワイトリスト whitelist'),
  property('allow-list', ['bedrock'], 'ホワイトリスト whitelist'),
  property('online-mode', GAME, '認証 authentication'),
  property('view-distance', GAME, '描画距離 render'),
  property('spawn-protection', ['java'], 'スポーン spawn'),
  property('allow-flight', ['java'], '飛行 fly'),
  property('allow-cheats', ['bedrock'], 'チート cheat'),
  property('hardcore', ['java']),
  property('enable-command-block', ['java'], 'command block'),
  property('force-gamemode', ['java']),
  property('level-name', GAME, 'world name'),
  property('level-seed', GAME, 'seed シード'),
  property('level-type', ['java'], 'flat スーパーフラット'),
  property('allow-nether', ['java'], 'nether ネザー'),
  property('generate-structures', ['java'], '村 village'),
  property('spawn-monsters', ['java'], 'mob モンスター'),
  property('spawn-animals', ['java'], '動物'),
  property('spawn-npcs', ['java'], '村人 villager'),
  property('simulation-distance', ['java']),
  property('tick-distance', ['bedrock']),
  property('enforce-whitelist', ['java'], 'whitelist'),
  property('player-idle-timeout', GAME, 'afk 放置'),
  { id: 'world', tab: 'world', labelKey: 'server_settings.search_world', words: 'world reset import export dimension ワールド リセット 取り込み 書き出し', editions: GAME },
  { id: 'map', tab: 'integrations', labelKey: 'server_settings.dynmap_title', words: 'dynmap bluemap map 地図', editions: ALL },
  { id: 'discord', tab: 'integrations', labelKey: 'server_settings.discord_title', words: 'discord webhook bot 通知', editions: ALL },
  { id: 'rcon', tab: 'integrations', labelKey: 'servers.settings.rcon_section', words: 'rcon', editions: ['java'] },
  { id: 'network', tab: 'integrations', labelKey: 'server_detail.network.title', words: 'upnp tunnel ポート開放 公開 トンネル', editions: ALL },
  { id: 'maintenance', tab: 'maintenance', labelKey: 'server_settings.maintenance_mode_title', words: 'maintenance', editions: ALL },
  { id: 'upgrade', tab: 'maintenance', labelKey: 'server_upgrade.title', words: 'version update アップデート バージョン', editions: ALL },
  { id: 'clone', tab: 'maintenance', labelKey: 'server_settings.clone_section_title', words: 'clone copy 複製 コピー', editions: ALL },
  { id: 'server_type', tab: 'maintenance', labelKey: 'server_settings.maintenance_config_title', words: 'paper fabric forge vanilla software 種類 種別', editions: ALL },
  { id: 'retention', tab: 'maintenance', labelKey: 'server_settings.metrics_retention_title', words: 'metrics 記録 保持 グラフ', editions: ALL },
  { id: 'delete', tab: 'maintenance', labelKey: 'server_settings.danger_title', words: 'delete remove 削除 消す', editions: ALL },
]

export function editionOf(serverType: string): Edition {
  if (serverType === 'bedrock') return 'bedrock'
  return isProxyServerType(serverType) ? 'proxy' : 'java'
}

const normalize = (text: string) => text.normalize('NFKC').toLowerCase()

export function searchSettings(query: string, serverType: string, t: (key: string) => string, limit = 8): SettingEntry[] {
  const terms = normalize(query).split(/\s+/).filter(Boolean)
  if (terms.length === 0) return []
  const edition = editionOf(serverType)
  const score = (entry: SettingEntry): number => {
    const label = normalize(t(entry.labelKey))
    const text = `${label} ${normalize(entry.words)}`
    if (!terms.every((term) => text.includes(term))) return 0
    return label.startsWith(terms[0]) ? 3 : label.includes(terms[0]) ? 2 : 1
  }
  return SETTING_ENTRIES
    .filter((entry) => entry.editions.includes(edition))
    .map((entry) => ({ entry, rank: score(entry) }))
    .filter(({ rank }) => rank > 0)
    .sort((a, b) => b.rank - a.rank)
    .slice(0, limit)
    .map(({ entry }) => entry)
}
