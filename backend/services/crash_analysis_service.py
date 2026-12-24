# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Offline crash analysis service classifying crash evidence and ranking suspected mods or plugins.
JA: クラッシュの手がかりを分類し、関与が疑われる Mod / プラグインを順位付けするオフライン解析サービス。
"""

from __future__ import annotations

import os
import re
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional

from core.logging import get_logger

from services.mod_destination import get_artifact_search_dirs
from services.mod_parser import parse_mod_jar
from services.server_logs_service import (
    MEMORY_CONSOLE_LOG_ID,
    _read_bounded_bytes,
    _resolve_server_root,
    _verify_safe_file_within,
    decode_log_bytes,
    redact_log_ip_addresses,
)

logger = get_logger(__name__)

CATEGORY_JAVA_VERSION = "java_version"
CATEGORY_JVM_OPTION = "jvm_option"
CATEGORY_OUT_OF_MEMORY = "out_of_memory"
CATEGORY_MOD_DEPENDENCY = "mod_dependency"
CATEGORY_MOD_ERROR = "mod_error"
CATEGORY_PORT_IN_USE = "port_in_use"
CATEGORY_WORLD_LOCKED = "world_locked"
CATEGORY_WATCHDOG = "watchdog"
CATEGORY_JVM_FATAL = "jvm_fatal"
CATEGORY_KILLED = "killed"
CATEGORY_UNKNOWN = "unknown"

ALL_CATEGORIES: tuple[str, ...] = (
    CATEGORY_JAVA_VERSION,
    CATEGORY_JVM_OPTION,
    CATEGORY_OUT_OF_MEMORY,
    CATEGORY_MOD_DEPENDENCY,
    CATEGORY_MOD_ERROR,
    CATEGORY_PORT_IN_USE,
    CATEGORY_WORLD_LOCKED,
    CATEGORY_WATCHDOG,
    CATEGORY_JVM_FATAL,
    CATEGORY_KILLED,
    CATEGORY_UNKNOWN,
)

# EN: Causes that stay identical on every launch until a person changes the configuration or the installed files.
# JA: 設定や導入ファイルを人が変更しない限り、何度起動しても同じ結果になる原因。
RESTART_FUTILE_CATEGORIES: frozenset[str] = frozenset(
    {CATEGORY_JAVA_VERSION, CATEGORY_JVM_OPTION, CATEGORY_MOD_DEPENDENCY}
)

MAX_SUSPECTS = 3
MAX_EVIDENCE_LINES = 5
MAX_LINE_CHARS = 2_000
MAX_EVIDENCE_CHARS = 300
MAX_ARTIFACTS = 600
MAX_CONSOLE_LINES = 300
MAX_LOOKUP_CLASSES = 60

_CONFIDENCE_ORDER = {"high": 0, "medium": 1, "low": 2}

# EN: Java class file major version 45 corresponds to Java 1, so the offset is constant.
# JA: クラスファイルのメジャーバージョン 45 が Java 1 に対応するため、差は常に一定となる。
_CLASS_FILE_VERSION_OFFSET = 44

_RE_ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
_RE_LOG_HEADER = re.compile(r"^\s*(?:\d{2}:\d{2}:\d{2}(?:\.\d+)?\s+)?(?:\[[^\]]*\]\s*)+:?")
_RE_HEADER_LOW_LEVEL = re.compile(r"\b(?:INFO|DEBUG|TRACE)\b")
_RE_CHAT_BODY = re.compile(r"^\s*(?:\[Not Secure\]\s*)?<[^<>]{1,64}>\s")

_RE_CLASS_VERSION = re.compile(r"class file version (\d+)(?:\.\d+)?")
_RE_CLASS_VERSION_MAX = re.compile(r"up to (\d+)(?:\.\d+)?")
_RE_REQUIRES_JAVA = re.compile(r"requires running the server with Java (\d+)", re.IGNORECASE)

_RE_JVM_OPTION = re.compile(
    r"(?:Unrecognized VM option '([^']{1,120})'|Unrecognized option: (\S{1,120})|"
    r"(Invalid (?:maximum|initial) heap size[^\r\n]{0,80})|"
    r"(Initial heap size set to a larger value than the maximum heap size)|"
    r"(Conflicting collector combinations in option list)|"
    r"(Multiple garbage collectors selected))"
)

# EN: Ordered from the most specific memory pool to the generic message.
# JA: 特定のメモリ領域を示す文言から汎用的な文言の順に並べる。
_MEMORY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("metaspace", re.compile(r"OutOfMemoryError: (?:Metaspace|Compressed class space)")),
    ("threads", re.compile(r"OutOfMemoryError: unable to create (?:new )?native thread")),
    ("direct", re.compile(r"OutOfMemoryError: (?:Direct buffer memory|Cannot reserve \d+ bytes of direct buffer memory)")),
    ("heap", re.compile(r"OutOfMemoryError(?:: (?:Java heap space|GC overhead limit exceeded))?")),
    (
        "host",
        re.compile(
            r"(?:insufficient memory for the Java Runtime Environment|Could not reserve enough space for|"
            r"Native memory allocation \(\w+\) failed)"
        ),
    ),
)

_RE_DEPENDENCY = re.compile(
    r"(?:Incompatible mods? found|Mod resolution encountered an incompatible mod set|"
    r"Some of your mods are incompatible with the game|Missing or unsupported mandatory dependencies|"
    r"Missing mandatory dependencies)",
    re.IGNORECASE,
)
_RE_FABRIC_REQUIRES = re.compile(
    r"Mod '([^'\r\n]{1,120})' \(([a-z0-9_.-]{1,64})\) \S{1,64} (requires|is incompatible with|breaks) ([^\r\n]{1,300})"
)
_RE_FORGE_REQUIRES = re.compile(
    r"Mod ID: '([a-z0-9_.-]{1,64})',\s*Requested by: '([a-z0-9_.-]{1,64})'", re.IGNORECASE
)

_RE_PORT = re.compile(r"(?:FAILED TO BIND TO PORT|Failed to bind to port|Address already in use)", re.IGNORECASE)
_RE_WORLD_LOCK = re.compile(
    r"(?:DirectoryLock\$LockException|session\.lock[^\r\n]{0,80}(?:already locked|lock)|"
    r"already locked \(possibly by other Minecraft instance)"
)
_RE_WATCHDOG = re.compile(
    r"(?:A single server tick took|^Description: Watching Server|The server has stopped responding!|"
    r"Considering it to be crashed, server will forcibly shutdown)"
)
_RE_JVM_FATAL = re.compile(r"(?:A fatal error has been detected by the Java Runtime Environment|\bSegmentation fault\b)")

_RE_DESCRIPTION = re.compile(r"^Description: (.{1,200})")
_RE_EXCEPTION = re.compile(
    r"^\s*(?:Exception in thread \"[^\"]{1,80}\"\s+|Caused by:\s+|Reported exception thrown!\s*)?"
    r"((?:[A-Za-z_$][\w$]*\.)+[A-Za-z_$][\w$]*(?:Exception|Error|Throwable|Failure)\w*)(?::\s*(.{0,300}))?"
)

_RE_FRAME = re.compile(r"^\s*at\s+(?:(?P<origin>[^()]*)/)?(?P<symbol>[A-Za-z_$][\w$.<>-]*)\((?P<src>[^)]*)\)(?P<tail>.*)$")
# EN: Forge and NeoForge run mods in the transforming layer; the other layers only hold the loader itself.
# JA: Forge と NeoForge は Mod を変換レイヤーで実行する。他のレイヤーに含まれるのはローダー自身だけである。
_RE_ORIGIN_MOD = re.compile(r"^(?:TRANSFORMER|LAYER GAME)/([a-z][a-z0-9_.-]{1,63})@[^/]{1,80}$")
_RE_ORIGIN_JAR = re.compile(r"^([^/\\]{1,200}\.jar)/?$")
_RE_TAIL_JAR = re.compile(r"~?\[([^\[\]:%?]{1,200}\.jar)")
_RE_MIXIN_HANDLER = re.compile(r"(?:handler|redirect|modify|wrapOperation|wrapWithCondition|localvar)\$[a-z0-9]+\$([a-z0-9_-]{2,64})\$")

_RE_NAMED_ARTIFACT: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("id", re.compile(r"Mixin apply for mod ([a-z0-9_.-]{2,64}) failed")),
    ("id", re.compile(r"Could not execute entrypoint stage '[^']{1,40}' due to errors, provided by '([a-z0-9_.-]{2,64})'")),
    ("name_id", re.compile(r"^\s*(?:Failure message:\s*)?([^()\r\n]{1,100}) \(([a-z0-9_.-]{2,64})\) has failed to load correctly")),
    ("file", re.compile(r"^\s*Mod File:\s*(?:.*[/\\])?([^/\\<>\r\n]{1,200}\.jar)", re.IGNORECASE)),
    ("file", re.compile(r"Could not load (?:plugin )?'(?:.*[/\\])?([^/\\'\r\n]{1,200}\.jar)'")),
    ("name", re.compile(r"Error occurred while enabling ([^\r\n(]{1,80}?) v\S{1,64}(?: \(|$|\s)")),
)
_RE_SUSPECTED_HEADER = re.compile(r"^\s*Suspected Mods?(?:\(s\))?:\s*(.*)$", re.IGNORECASE)
_RE_NAME_AND_ID = re.compile(r"([^(),\r\n]{1,100}?)\s*\(([a-z0-9_.-]{2,64})\)")

_CRASH_REPORT_HEADER = "---- Minecraft Crash Report ----"
_CRASH_REPORT_DETAILS = "A detailed walkthrough of the error"
# EN: Everything below this heading lists the environment and every installed mod, so it must not produce suspects.
# JA: この見出しより下は実行環境と全 Mod の一覧であり、候補の抽出対象に含めてはならない。
_CRASH_REPORT_ENVIRONMENT = "-- System Details --"

_PLATFORM_IDS: frozenset[str] = frozenset(
    {
        "minecraft", "java", "forge", "neoforge", "fabricloader", "fabric-loader", "mixinextras", "modlauncher",
        "cpw.mods.modlauncher", "cpw.mods.bootstraplauncher", "cpw.mods.securejarhandler", "fml_loader", "fmlcore",
        "fmlloader", "javafmllanguage", "lowcodelanguage", "mclanguage", "mixin", "authlib", "datafixerupper",
    }
)
_PLATFORM_PACKAGES: tuple[str, ...] = (
    "java.", "javax.", "jdk.", "sun.", "com.sun.", "net.minecraft.", "com.mojang.", "net.minecraftforge.",
    "net.neoforged.", "net.fabricmc.loader.", "net.fabricmc.devlaunchinjector.", "cpw.mods.", "org.spongepowered.asm.",
    "org.bukkit.", "org.spigotmc.", "io.papermc.", "com.destroystokyo.paper.", "ca.spottedleaf.", "net.md_5.",
    "com.velocitypowered.proxy.", "io.netty.", "com.google.", "it.unimi.dsi.", "org.apache.logging.", "org.slf4j.",
    "joptsimple.", "oshi.", "org.objectweb.asm.",
)


@dataclass
class InstalledArtifact:
    """
    EN: Installed mod or plugin JAR reduced to the identifiers needed for crash attribution.
    JA: クラッシュの関連付けに必要な識別子だけに絞った、導入済み Mod / プラグイン JAR の情報。
    """

    file: str
    path: str = ""
    name: str = ""
    version: str = ""
    ids: tuple[str, ...] = ()


@dataclass
class CrashSuspect:
    """
    EN: Mod or plugin that may be involved in a crash, with the line that led to it.
    JA: クラッシュへの関与が疑われる Mod / プラグインと、その根拠となった行。
    """

    name: str
    confidence: str
    evidence: str
    id: str = ""
    version: str = ""
    file: str = ""


@dataclass
class CrashAnalysis:
    """
    EN: Classification result of one crash; every text field is already bounded and free of IP addresses.
    JA: 1 件のクラッシュの分類結果。文字列項目はすべて長さ制限と IP アドレスの除去を適用済み。
    """

    category: str = CATEGORY_UNKNOWN
    params: dict[str, Any] = field(default_factory=dict)
    suspects: list[CrashSuspect] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    source_log_id: str = ""

    @property
    def restart_futile(self) -> bool:
        return self.category in RESTART_FUTILE_CATEGORIES

    def to_dict(self) -> dict[str, Any]:
        return {
            "category": self.category,
            "params": dict(self.params),
            "suspects": [asdict(item) for item in self.suspects],
            "evidence": list(self.evidence),
            "source_log_id": self.source_log_id,
        }


def _clean_line(line: str) -> str:
    """
    EN: Strip ANSI sequences and cap the length so that no pattern runs on unbounded input.
    JA: ANSI シーケンスを除去し、正規表現へ渡す入力が際限なく長くならないよう切り詰める。
    """
    return _RE_ANSI.sub("", line[:MAX_LINE_CHARS]).rstrip()


def _display(text: Any, limit: int = MAX_EVIDENCE_CHARS) -> str:
    """
    EN: Convert untrusted log or JAR text into a bounded single line without control characters or IP addresses.
    JA: 信頼できないログや JAR 由来の文字列を、制御文字と IP アドレスを含まない長さ制限付きの 1 行へ変換する。
    """
    flat = "".join(ch if ch.isprintable() else " " for ch in str(text or ""))
    return redact_log_ip_addresses(" ".join(flat.split()))[:limit]


def is_server_diagnostic_line(line: str) -> bool:
    """
    EN: Return whether a console line can be a diagnostic from the server itself. Chat, commands and other
        player-controlled text are logged at INFO level, so accepting them would let players forge a crash.
    JA: コンソール行がサーバー自身の診断出力になり得るかを返す。チャットやコマンドなどプレイヤーが内容を
        決められる文字列は INFO で記録されるため、対象に含めるとクラッシュを偽装できてしまう。
    """
    text = _clean_line(line)
    header = _RE_LOG_HEADER.match(text)
    if header is None:
        return not _RE_CHAT_BODY.match(text)
    if _RE_HEADER_LOW_LEVEL.search(header.group(0)):
        return False
    return not _RE_CHAT_BODY.match(text[header.end() :])


def _body(line: str) -> str:
    """
    EN: Return the message part of a log line without its timestamp and level header.
    JA: ログ行から日時とレベルのヘッダーを除いた本文を返す。
    """
    header = _RE_LOG_HEADER.match(line)
    return line[header.end() :].strip() if header else line


def _is_platform_id(value: str) -> bool:
    return value.lower() in _PLATFORM_IDS or value.lower().startswith(("java.", "jdk."))


class _SuspectCollector:
    """
    EN: Deduplicate suspects by artifact while keeping the strongest confidence and the first evidence for it.
    JA: 候補を導入ファイル単位で重複排除し、最も高い確度とその根拠を保持する。
    """

    def __init__(self, installed: Iterable[InstalledArtifact]) -> None:
        self.by_file: dict[str, InstalledArtifact] = {}
        self.by_id: dict[str, InstalledArtifact] = {}
        self.by_name: dict[str, InstalledArtifact] = {}
        for item in installed:
            self.by_file.setdefault(item.file.lower(), item)
            for mod_id in item.ids:
                self.by_id.setdefault(mod_id.lower(), item)
            if item.name:
                self.by_name.setdefault(item.name.lower(), item)
        self._found: dict[str, CrashSuspect] = {}

    def add_artifact(self, item: InstalledArtifact, confidence: str, evidence: str) -> None:
        self._add(
            f"file:{item.file.lower()}",
            CrashSuspect(
                name=_display(item.name or item.file, 100),
                confidence=confidence,
                evidence=_display(evidence),
                id=_display(item.ids[0] if item.ids else "", 64),
                version=_display(item.version, 64),
                file=item.file,
            ),
        )

    def add_id(self, mod_id: str, confidence: str, evidence: str, *, name: str = "", known_only: bool = False) -> bool:
        if not mod_id or _is_platform_id(mod_id):
            return False
        item = self.by_id.get(mod_id.lower())
        if item is not None:
            self.add_artifact(item, confidence, evidence)
            return True
        if known_only:
            return False
        self._add(
            f"id:{mod_id.lower()}",
            CrashSuspect(name=_display(name or mod_id, 100), confidence=confidence, evidence=_display(evidence), id=mod_id),
        )
        return True

    def add_file(self, filename: str, confidence: str, evidence: str) -> bool:
        item = self.by_file.get(filename.lower())
        if item is None:
            return False
        self.add_artifact(item, confidence, evidence)
        return True

    def add_name(self, name: str, confidence: str, evidence: str) -> None:
        clean = name.strip()
        item = self.by_name.get(clean.lower())
        if item is not None:
            self.add_artifact(item, confidence, evidence)
        elif clean:
            self._add(
                f"name:{clean.lower()}",
                CrashSuspect(name=_display(clean, 100), confidence=confidence, evidence=_display(evidence)),
            )

    def _add(self, key: str, suspect: CrashSuspect) -> None:
        current = self._found.get(key)
        if current is None or _CONFIDENCE_ORDER[suspect.confidence] < _CONFIDENCE_ORDER[current.confidence]:
            self._found[key] = suspect

    def ranked(self) -> list[CrashSuspect]:
        # EN: sorted() is stable, so suspects of equal confidence stay in the order they appeared.
        # JA: sorted() は安定ソートのため、同じ確度の候補は出現順のまま並ぶ。
        return sorted(self._found.values(), key=lambda item: _CONFIDENCE_ORDER[item.confidence])[:MAX_SUSPECTS]


def _artifacts_containing(classes: list[str], installed: Iterable[InstalledArtifact]) -> dict[str, InstalledArtifact]:
    """
    EN: Map class names to the installed JAR that contains them by reading only each archive's file list.
    JA: 各アーカイブのファイル一覧だけを読み取り、クラス名とそれを含む導入済み JAR を対応付ける。
    """
    wanted = {name: name.split("$", 1)[0].replace(".", "/") + ".class" for name in classes[:MAX_LOOKUP_CLASSES]}
    found: dict[str, InstalledArtifact] = {}
    for item in installed:
        missing = {name: entry for name, entry in wanted.items() if name not in found}
        if not missing:
            break
        if not item.path:
            continue
        try:
            with zipfile.ZipFile(item.path) as archive:
                for name, entry in missing.items():
                    if entry in archive.NameToInfo:
                        found[name] = item
        except (OSError, zipfile.BadZipFile, ValueError):
            continue
    return found


def _collect_loader_verdict(lines: list[str], collector: _SuspectCollector) -> None:
    """
    EN: Add mods from the "Suspected Mods" section that some loaders append to a crash report.
    JA: 一部のローダーがクラッシュレポートへ追記する「Suspected Mods」欄の Mod を候補へ加える。
    """
    in_suspected = False
    for line in lines:
        body = _body(line)
        header = _RE_SUSPECTED_HEADER.match(body)
        if header:
            in_suspected = True
            body = header.group(1)
        elif in_suspected and not line.startswith(("\t", " ")):
            in_suspected = False
        if in_suspected:
            for match in _RE_NAME_AND_ID.finditer(body):
                collector.add_id(match.group(2), "high", line, name=match.group(1).strip(" ,"))


def _collect_named_suspects(lines: list[str], collector: _SuspectCollector) -> None:
    """
    EN: Add artifacts that the loader itself names in a failure message.
    JA: ローダー自身が失敗メッセージ内で名指しした導入ファイルを候補へ加える。
    """
    for line in lines:
        body = _body(line)
        for kind, pattern in _RE_NAMED_ARTIFACT:
            match = pattern.search(body)
            if match is None:
                continue
            if kind == "id":
                collector.add_id(match.group(1), "high", line)
            elif kind == "name_id":
                collector.add_id(match.group(2), "high", line, name=match.group(1).strip())
            elif kind == "file":
                collector.add_file(match.group(1), "high", line)
            else:
                collector.add_name(match.group(1), "high", line)


def _collect_frame_suspects(
    lines: list[str], collector: _SuspectCollector, installed: list[InstalledArtifact]
) -> None:
    """
    EN: Rank stack frames: the innermost cause is the strongest signal, outer frames and mixin hooks are weaker.
    JA: スタックフレームを評価する。最も内側の原因を最も強い手がかりとし、外側のフレームや Mixin の
        差し込み処理は弱い手がかりとして扱う。
    """
    segments: list[list[re.Match[str]]] = [[]]
    for line in lines:
        if line.lstrip().startswith("Caused by:"):
            segments.append([])
            continue
        frame = _RE_FRAME.match(line)
        if frame:
            segments[-1].append(frame)

    unresolved: list[tuple[str, bool, str]] = []
    for depth, segment in enumerate(segments):
        innermost = depth == len(segments) - 1
        first_foreign = True
        for frame in segment:
            text = frame.string
            origin = frame.group("origin") or ""
            symbol = frame.group("symbol")
            confidence = "medium"
            if innermost and first_foreign:
                confidence = "high"

            mixin = _RE_MIXIN_HANDLER.search(symbol)
            if mixin:
                collector.add_id(mixin.group(1), "low", text, known_only=True)
                continue

            origin_mod = _RE_ORIGIN_MOD.match(origin)
            if origin_mod:
                if collector.add_id(origin_mod.group(1), confidence, text):
                    first_foreign = False
                continue
            jar = _RE_ORIGIN_JAR.match(origin.rstrip("/")) or _RE_TAIL_JAR.search(frame.group("tail"))
            if jar and collector.add_file(jar.group(1), confidence, text):
                first_foreign = False
                continue
            if origin.rstrip("/") not in ("", "knot", "app"):
                continue
            class_name = symbol.rsplit(".", 1)[0]
            if "." in class_name and not class_name.startswith(_PLATFORM_PACKAGES):
                unresolved.append((class_name, innermost and first_foreign, text))
                first_foreign = False

    owners = _artifacts_containing(list(dict.fromkeys(item[0] for item in unresolved)), installed)
    for class_name, primary, text in unresolved:
        owner = owners.get(class_name)
        if owner is not None:
            collector.add_artifact(owner, "medium" if primary else "low", text)


def _is_crash_report(lines: list[str]) -> bool:
    return any(line.startswith(_CRASH_REPORT_HEADER) for line in lines[:5])


def _until(lines: list[str], heading: str) -> list[str]:
    return lines[: next((i for i, line in enumerate(lines) if line.startswith(heading)), len(lines))]


def _exception_block(lines: list[str]) -> list[str]:
    """
    EN: Return the part that describes this crash: the header of a crash report, or the last stack trace of a log.
    JA: 今回のクラッシュを説明する範囲を返す。クラッシュレポートでは冒頭部分、ログでは最後のスタックトレース。
    """
    if _is_crash_report(lines):
        return _until(lines, _CRASH_REPORT_DETAILS)

    end = next((i for i in range(len(lines) - 1, -1, -1) if _RE_FRAME.match(lines[i])), None)
    if end is None:
        return lines[-200:]
    start = end
    while start > 0:
        previous = lines[start - 1]
        if (
            _RE_FRAME.match(previous)
            or previous.lstrip().startswith(("Caused by:", "Suppressed:", "..."))
            or _RE_EXCEPTION.match(previous)
        ):
            start -= 1
            continue
        break
    # EN: The log line just above the exception often names the plugin that was being loaded.
    # JA: 例外の直前のログ行には、読み込み中だったプラグイン名が記録されることが多い。
    return lines[max(0, start - 1) : end + 1]


def _match_first(lines: list[str], pattern: re.Pattern[str]) -> Optional[tuple[re.Match[str], str]]:
    for line in lines:
        match = pattern.search(line)
        if match:
            return match, line
    return None


def _classify(lines: list[str], result: CrashAnalysis) -> None:
    """
    EN: Assign the first matching category, checking unambiguous failures before stack trace heuristics.
    JA: 判断が一意に決まる失敗をスタックトレースの推定より先に調べ、最初に一致した分類を設定する。
    """
    hit = _match_first(lines, re.compile(r"UnsupportedClassVersionError")) or _match_first(lines, _RE_REQUIRES_JAVA)
    if hit:
        _, line = hit
        required = _RE_CLASS_VERSION.search(line)
        current = _RE_CLASS_VERSION_MAX.search(line)
        direct = _RE_REQUIRES_JAVA.search(line)
        if direct:
            result.params["required_java"] = int(direct.group(1))
        elif required:
            result.params["required_java"] = int(required.group(1)) - _CLASS_FILE_VERSION_OFFSET
        if current:
            result.params["current_java"] = int(current.group(1)) - _CLASS_FILE_VERSION_OFFSET
        result.category = CATEGORY_JAVA_VERSION
        result.evidence.append(line)
        return

    for pool, pattern in _MEMORY_PATTERNS:
        memory = _match_first(lines, pattern)
        if memory:
            result.category = CATEGORY_OUT_OF_MEMORY
            result.params["pool"] = pool
            result.evidence.append(memory[1])
            return

    option = _match_first(lines, _RE_JVM_OPTION)
    if option:
        result.category = CATEGORY_JVM_OPTION
        result.params["option"] = _display(next(group for group in option[0].groups() if group), 120)
        result.evidence.append(option[1])
        return

    dependency = _match_first(lines, _RE_DEPENDENCY)
    if dependency:
        result.category = CATEGORY_MOD_DEPENDENCY
        result.evidence.append(dependency[1])
        for line in lines:
            if len(result.evidence) >= MAX_EVIDENCE_LINES:
                break
            if _RE_FABRIC_REQUIRES.search(line) or _RE_FORGE_REQUIRES.search(line):
                result.evidence.append(line)
        return

    for category, pattern in (
        (CATEGORY_WATCHDOG, _RE_WATCHDOG),
        (CATEGORY_WORLD_LOCKED, _RE_WORLD_LOCK),
        (CATEGORY_PORT_IN_USE, _RE_PORT),
        (CATEGORY_JVM_FATAL, _RE_JVM_FATAL),
    ):
        found = _match_first(lines, pattern)
        if found:
            result.category = category
            result.evidence.append(found[1])
            return


def analyze_lines(
    raw_lines: Iterable[str],
    installed: Optional[list[InstalledArtifact]] = None,
    *,
    source_log_id: str = "",
    trusted: bool = True,
) -> CrashAnalysis:
    """
    EN: Analyze one log source. Pass trusted=False for console output, which also contains player-controlled lines.
    JA: 1 つのログを解析する。プレイヤーが内容を決められる行を含むコンソール出力には trusted=False を指定する。
    """
    artifacts = installed or []
    lines = [_clean_line(line) for line in raw_lines if trusted or is_server_diagnostic_line(line)]
    result = CrashAnalysis(source_log_id=source_log_id)
    all_lines = lines
    if _is_crash_report(lines):
        lines = _until(lines, _CRASH_REPORT_ENVIRONMENT)
    block = _exception_block(lines)
    _classify(lines, result)

    collector = _SuspectCollector(artifacts)
    if result.category == CATEGORY_MOD_DEPENDENCY:
        for line in lines:
            fabric = _RE_FABRIC_REQUIRES.search(line)
            forge = _RE_FORGE_REQUIRES.search(line)
            if fabric:
                collector.add_id(fabric.group(2), "high", line, name=fabric.group(1))
            elif forge:
                collector.add_id(forge.group(2), "high", line)
    elif result.category not in (CATEGORY_JVM_OPTION, CATEGORY_PORT_IN_USE, CATEGORY_WORLD_LOCKED):
        _collect_loader_verdict(all_lines, collector)
        _collect_named_suspects(lines if _is_crash_report(lines) else block, collector)
        _collect_frame_suspects(block, collector, artifacts)
    # EN: Any code can hit the memory limit first, so stack traces of memory errors do not point to a culprit.
    # JA: メモリ不足はたまたま確保に失敗した処理で発生するため、スタックトレースは原因の特定に使えない。
    if result.category != CATEGORY_OUT_OF_MEMORY:
        result.suspects = collector.ranked()

    description = next((m.group(1) for m in map(_RE_DESCRIPTION.match, block) if m), "")
    if description:
        result.params["description"] = _display(description, 200)
    exceptions = [m for m in (_RE_EXCEPTION.match(_body(line)) for line in block) if m]
    if exceptions:
        innermost = exceptions[-1]
        result.params["exception"] = _display(innermost.group(1), 160)
        if innermost.group(0).strip() not in (line.strip() for line in result.evidence):
            result.evidence.append(innermost.group(0))
    if result.category == CATEGORY_UNKNOWN and any(item.confidence != "low" for item in result.suspects):
        result.category = CATEGORY_MOD_ERROR

    result.evidence = [text for text in dict.fromkeys(_display(item) for item in result.evidence) if text]
    del result.evidence[MAX_EVIDENCE_LINES:]
    return result


def collect_installed_artifacts(server: Any) -> list[InstalledArtifact]:
    """
    EN: List enabled mod and plugin JARs of a server with the identifiers declared in their metadata.
    JA: サーバーで有効な Mod / プラグイン JAR と、メタデータに宣言された識別子の一覧を返す。
    """
    items: list[InstalledArtifact] = []
    try:
        directories = get_artifact_search_dirs(server)
    except Exception as exc:  # noqa: BLE001
        logger.debug("Artifact directories could not be resolved: %s", str(exc))
        return items
    for directory in directories:
        try:
            entries = sorted(os.scandir(directory), key=lambda entry: entry.name)
        except OSError:
            continue
        for entry in entries:
            if len(items) >= MAX_ARTIFACTS:
                return items
            try:
                if not entry.name.lower().endswith(".jar") or not entry.is_file(follow_symlinks=False):
                    continue
            except OSError:
                continue
            meta = parse_mod_jar(entry.path)
            items.append(
                InstalledArtifact(
                    file=entry.name,
                    path=entry.path,
                    name=str(meta.get("name") or ""),
                    version=str(meta.get("version") or ""),
                    ids=tuple(str(value) for value in (meta.get("ids") or [])),
                )
            )
    return items


def _find_crash_files(base_dir: Path, since_timestamp: float) -> list[tuple[str, Path]]:
    """
    EN: Return the newest crash report and JVM error log written since the given time, in analysis order.
    JA: 指定時刻以降に作成された最新のクラッシュレポートと JVM エラーログを、解析する順に返す。
    """
    found: list[tuple[str, Path]] = []
    for prefix, directory, pattern in (
        ("crash-reports/", base_dir / "crash-reports", "crash-*.txt"),
        ("", base_dir, "hs_err_pid*.log"),
    ):
        newest: Optional[tuple[float, str, Path]] = None
        try:
            for child in directory.glob(pattern):
                safe = _verify_safe_file_within(base_dir, child)
                if safe is None:
                    continue
                modified = safe.stat().st_mtime
                if modified >= since_timestamp and (newest is None or modified > newest[0]):
                    newest = (modified, f"{prefix}{child.name}", safe)
        except OSError:
            continue
        if newest is not None:
            found.append((newest[1], newest[2]))
    return found


def _read_lines(path: Path, log_id: str) -> list[str]:
    raw, _ = _read_bounded_bytes(path, is_compressed=log_id.lower().endswith(".gz"))
    return decode_log_bytes(raw)[0].splitlines()


def analyze_server_crash(
    server: Any,
    *,
    console_lines: list[str],
    since_timestamp: float,
    exit_code: Optional[int] = None,
) -> CrashAnalysis:
    """
    EN: Analyze a crash of the current run from its report, JVM error log and console output, best source first.
    JA: 今回の稼働で発生したクラッシュを、クラッシュレポート、JVM エラーログ、コンソール出力の順に解析する。
    """
    installed = collect_installed_artifacts(server)
    base_dir = _resolve_server_root(server)
    results: list[CrashAnalysis] = []
    if base_dir is not None:
        for log_id, path in _find_crash_files(base_dir, since_timestamp):
            try:
                results.append(analyze_lines(_read_lines(path, log_id), installed, source_log_id=log_id))
            except Exception as exc:  # noqa: BLE001
                logger.warning("Crash report %s could not be analyzed: %s", log_id, str(exc))
    # EN: The console also holds unrelated errors from startup, so consult it only when no crash file was written.
    # JA: コンソールには起動時の無関係なエラーも残るため、クラッシュ用ファイルがない場合にだけ参照する。
    if not results and console_lines:
        results.append(
            analyze_lines(
                console_lines[-MAX_CONSOLE_LINES:], installed, source_log_id=MEMORY_CONSOLE_LOG_ID, trusted=False
            )
        )

    best = next((item for item in results if item.category != CATEGORY_UNKNOWN), results[0] if results else CrashAnalysis())
    if best.category == CATEGORY_UNKNOWN and exit_code in (-9, 137):
        # EN: SIGKILL without any other trace is typical of the kernel's out-of-memory killer, but not proof of it.
        # JA: 他に痕跡のない SIGKILL は、カーネルによるメモリ不足時の強制終了で多く見られるが、断定はできない。
        best.category = CATEGORY_KILLED
    return best


def analyze_log_file(server: Any, path: Path, log_id: str) -> CrashAnalysis:
    """
    EN: Analyze an already validated log file on demand for the log viewer.
    JA: 検証済みのログファイルを、ログ画面からの要求に応じて解析する。
    """
    return analyze_lines(
        _read_lines(path, log_id),
        collect_installed_artifacts(server),
        source_log_id=log_id,
        trusted=log_id.startswith("crash-reports/") or path.name.startswith("hs_err_pid"),
    )
