/**
 * EN: Minecraft server log line classifier identifying info, warning, error, and player join events.
 * JA: 情報、警告、エラー、およびプレイヤー参加等のMinecraftサーバーログ行分類モジュール。
 */

export interface ILogClassifier {
  getCategories(line: string): string[]
}

export class CommonLogClassifier implements ILogClassifier {
  getCategories(line: string): string[] {
    const cats: string[] = []
    if (/\bDEBUG\b/i.test(line)) cats.push('DEBUG')
    if (/\bINFO\b/i.test(line)) cats.push('INFO')
    if (/\bWARN\b/i.test(line) || /\bWARNING\b/i.test(line)) cats.push('WARN')
    if (/\bERROR\b/i.test(line)) cats.push('ERROR')
    if (/\bFATAL\b/i.test(line)) cats.push('FATAL')
    if (/Starting minecraft server version|Loading properties|Starting server/i.test(line)) cats.push('StartUp')
    if (/Stopping server|Saving chunks for level/i.test(line)) cats.push('Shutdown')
    if (/Preparing level|Preparing start region for dimension/i.test(line)) cats.push('WorldInit')
    if (/Saved the world|Saving chunks/i.test(line)) cats.push('WorldSave')
    if (/Network|Connection|Disconnect/i.test(line)) cats.push('Network')
    if (/Loading properties|Config/i.test(line)) cats.push('Config')
    if (/Java HotSpot|JVM|UnsupportedClassVersionError|Exception in thread/i.test(line)) cats.push('JavaJVMWarning')
    return cats
  }
}

export class BedrockLogClassifier extends CommonLogClassifier {
  getCategories(line: string): string[] {
    const cats = super.getCategories(line)
    if (/Level prepared|Loading level/i.test(line)) cats.push('LevelLoad')
    if (/IPv4 supported|IPv6 supported|Server started/i.test(line)) cats.push('Network')
    if (/Telemetry/i.test(line)) cats.push('Telemetry')
    if (/Log Level/i.test(line)) cats.push('LogSetting')
    return cats
  }
}

export class PaperLogClassifier extends CommonLogClassifier {
  getCategories(line: string): string[] {
    const cats = super.getCategories(line)
    if (/Paper version|This server is running Paper/i.test(line)) cats.push('PaperInfo')
    if (/You are running an outdated version|update available/i.test(line)) cats.push('UpdateWarning')
    if (/\[.*\] Loading|\[.*\] Enabling/i.test(line)) cats.push('PluginInit')
    if (/Timings|Profiler/i.test(line)) cats.push('Profiler')
    return cats
  }
}

export class FabricLogClassifier extends CommonLogClassifier {
  getCategories(line: string): string[] {
    const cats = super.getCategories(line)
    if (/Loading \d+ mods|Fabric Loader/i.test(line)) cats.push('FabricLoaderInit')
    if (/Downloading/i.test(line)) cats.push('FabricDependencyDownload')
    if (/\[FabricLoader\]/i.test(line)) cats.push('FabricModList')
    if (/\[.*\] Loading/i.test(line)) cats.push('FabricModLoad')
    if (/Failed to load mod|Could not find required mod/i.test(line)) cats.push('FabricModError')
    if (/Configuration error/i.test(line)) cats.push('FabricConfigError')
    if (/Initializing world/i.test(line)) cats.push('FabricWorldInit')
    return cats
  }
}

export class ForgeLogClassifier extends CommonLogClassifier {
  getCategories(line: string): string[] {
    const cats = super.getCategories(line)
    if (/Forge mod loading|MinecraftForge/i.test(line)) cats.push('ForgeInfo')
    if (/Loading tweak class|Calling tweak class/i.test(line)) cats.push('ForgeLoading')
    if (/ModList/i.test(line)) cats.push('ForgeModList')
    if (/FML|Mod loading/i.test(line)) cats.push('ForgeModLoad')
    if (/MissingModsException|Failed to load/i.test(line)) cats.push('ForgeModError')
    if (/Config error/i.test(line)) cats.push('ForgeConfigError')
    if (/Loading dimension/i.test(line)) cats.push('ForgeWorldInit')
    if (/Mixin/i.test(line)) cats.push('ForgeMixin')
    return cats
  }
}

export function getClassifier(serverType: string): ILogClassifier {
  switch (serverType) {
    case 'bedrock': return new BedrockLogClassifier()
    case 'paper': return new PaperLogClassifier()
    case 'fabric': return new FabricLogClassifier()
    case 'forge': return new ForgeLogClassifier()
    default: return new CommonLogClassifier()
  }
}
