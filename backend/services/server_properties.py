# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: server.properties file parser, encoder, and database synchronization helper service.
JA: server.properties ファイルの解析、エンコード変換、および DB 同期を行うヘルパーサービス。
"""

from __future__ import annotations

import logging
import os
import secrets
from typing import Any, Dict, Optional, Tuple

from core.crypto import decrypt_str, encrypt_str

logger = logging.getLogger(__name__)


def _sanitize_prop_line(val: Any) -> str:
    """
    EN: Strip line breaks and null bytes from server.properties entries to prevent line injection.
    JA: server.properties への改行インジェクションを防止するため、値から改行文字と NULL 文字を除去する。
    """
    return str(val).replace("\r", " ").replace("\n", " ").replace("\x00", "")


# EN: Characters that end or alter a key when Java loads the file (separators and escapes).
# JA: Java がファイルを読み込む際にキーの終端や変形として解釈する文字 (区切り文字とエスケープ)。
_FORBIDDEN_KEY_CHARS: frozenset[str] = frozenset("=:\\")


def _normalize_property_key(raw_key: Any) -> str:
    """
    EN: Trim a property key and reject spellings that Java would resolve to a different key,
        because they would slip past the exact-match checks protecting managed keys.
    JA: プロパティキーの前後の空白を除去し、Java が別のキーとして解釈する表記を拒否する。
        保護対象キーの判定は完全一致のため、そのような表記を許すと判定をすり抜ける。
    """
    key = str(raw_key).strip()
    if (
        not key
        or key[0] in "#!"
        or any(ch in _FORBIDDEN_KEY_CHARS or ch.isspace() or not ch.isprintable() for ch in key)
    ):
        raise ValueError("i18n:api.servers.invalid_property_key")
    return key


def _format_prop_line(key: str, value: Any, *, is_bedrock: bool) -> str:
    """
    EN: Build one server.properties line. Java treats an unpaired trailing backslash as a line
        continuation, which would swallow the next setting, so it is escaped for Java editions.
    JA: server.properties の 1 行を組み立てる。Java は末尾の対になっていないバックスラッシュを
        行継続とみなし次の設定を取り込んでしまうため、Java 版ではエスケープする。
    """
    clean = _sanitize_prop_line(value)
    trailing = len(clean) - len(clean.rstrip("\\"))
    if not is_bedrock and trailing % 2:
        clean += "\\"
    return f"{_sanitize_prop_line(key)}={clean}\n"


# ──────────────────────────────────────────────
# 同期対象キー
# ──────────────────────────────────────────────
# Java 版: server-port / query.port を管理ポートに揃える。
# Bedrock 版: server-port (IPv4) / server-portv6 (IPv6) を管理ポートに揃える
#             (query.port は Bedrock では使われない)。
#
# 先頭キー (server-port) はメインポート (MinecraftServer.port)、
# 2番目キー (Bedrock=server-portv6 / Java=query.port) はサブポート
# (MinecraftServer.port_secondary) と対応付け、個別に編集できるようにする。
_PORT_KEYS_BY_TYPE: Dict[str, Tuple[str, ...]] = {
    "bedrock": ("server-port", "server-portv6"),
    "java": ("server-port", "query.port"),
}

# サブポートキー (server_type -> サブポートに対応するプロパティキー)
_SECONDARY_PORT_KEY_BY_TYPE: Dict[str, str] = {
    "bedrock": "server-portv6",
    "java": "query.port",
}

_BEDROCK_IPV6_OFFSET = 1  # Bedrock 既定: IPv4=19132 / IPv6=19133 (差分 +1)

# ──────────────────────────────────────────────
# MOTD 相当項目の保存先キー (サーバー種別で分岐)
# ──────────────────────────────────────────────
# Java 版  : ``motd``        (2行 / § 記法の色・装飾コード対応)
# Bedrock 版: ``server-name`` (単一行 / セミコロン禁止の任意文字列)
# Bedrock Dedicated Server では MOTD 相当の表示名として server-name が使われる
# ため、Bedrock では motd キーではなく server-name を読込・保存する。
_MOTD_KEY_BY_TYPE: Dict[str, str] = {
    "bedrock": "server-name",
    "java": "motd",
}

_MOTD_KEY = "motd"  # 後方互換の参照用 (Java の保存先キー)

# ──────────────────────────────────────────────
# RCON 連携設定キー (Java 版のみ。Bedrock は対象外)
# ──────────────────────────────────────────────
_RCON_ENABLE_KEY = "enable-rcon"
_RCON_PORT_KEY = "rcon.port"
_RCON_PASSWORD_KEY = "rcon.password"
_RCON_KEYS = (_RCON_ENABLE_KEY, _RCON_PORT_KEY, _RCON_PASSWORD_KEY)
_RCON_DEFAULT_PORT = 25575


# EN: Proxy and network auxiliary server editions that do not manage server.properties.
# JA: プロキシおよびネットワーク補助サーバー種別 (server.properties を使用しない)。
PROXY_OR_AUX_TYPES: Tuple[str, ...] = (
    "velocity",
    "bungeecord",
    "waterdogpe",
    "geyser_standalone",
    "bedrock_connect",
    "mc_xbox_broadcast",
    "viaproxy",
)
_PROXY_OR_AUX_TYPES = PROXY_OR_AUX_TYPES

# EN: Companion editions operating purely as outbound clients without binding a listening port.
# JA: 受信待受ポートをバインドせずアウトバウンドクライアントとして動作する補助エディション。
NON_LISTENING_TYPES: Tuple[str, ...] = ("mc_xbox_broadcast",)


def _read_rcon_password(server) -> str:
    """
    EN: Decrypt and return RCON password string, returning empty string on failure.
    JA: 暗号化された RCON パスワードを復号して取得し、失敗時は空文字を返す。
    """
    raw = getattr(server, "rcon_password", "") or ""
    if not raw:
        return ""
    try:
        return decrypt_str(raw)
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"Failed to decrypt RCON password: {exc}")
        return ""


def read_rcon_config_from_server(server) -> Optional[Tuple[str, int, str]]:
    """
    EN: Resolve RCON connection credentials (host, port, decrypted password) from MinecraftServer record.
    JA: MinecraftServer レコードから RCON 接続設定（host, port, 復号済み password）を解決する。
    """
    stype = getattr(server, "server_type", "").lower()
    if stype == "bedrock" or stype in _PROXY_OR_AUX_TYPES:
        return None
    if not getattr(server, "rcon_enabled", True):
        return None
    password = _read_rcon_password(server)
    if not password:
        return None
    port = getattr(server, "rcon_port", None) or _RCON_DEFAULT_PORT
    if not (1 <= int(port) <= 65535):
        return None
    return ("127.0.0.1", int(port), password)


def motd_property_key(server_type: str) -> str:
    """
    EN: Return MOTD property key corresponding to server platform type (e.g. motd vs server-name).
    JA: サーバープラットフォーム種別に対応する MOTD プロパティキーを返す。
    """
    return _MOTD_KEY_BY_TYPE.get((server_type or "").lower(), _MOTD_KEY_BY_TYPE["java"])


def secondary_port_key(server_type: str) -> str:
    """
    EN: Return secondary port property key corresponding to server platform type (e.g. query.port).
    JA: サーバー種別に対応するサブポートのプロパティキーを返す。
    """
    return _SECONDARY_PORT_KEY_BY_TYPE.get((server_type or "").lower(), _SECONDARY_PORT_KEY_BY_TYPE["java"])


def _props_path(server_dir: str) -> str:
    return os.path.join(server_dir, "server.properties")


# server.properties の「最大参加人数」キー (Java 版 / Bedrock 版共通)。
_MAX_PLAYERS_KEY = "max-players"


def read_server_properties_max_players(server_dir: str) -> Optional[int]:
    """
    EN: Read maximum permitted player count (max-players) from server.properties file.
    JA: server.properties ファイルから最大参加人数（max-players）を読み取る。
    """
    props_path = _props_path(server_dir)
    if not os.path.isfile(props_path):
        return None
    try:
        with open(props_path, "r", encoding="utf-8", errors="replace") as f:
            props = _parse_properties(f.readlines())
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"Failed to read max-players at {server_dir}: {exc}")
        return None
    raw = props.get(_MAX_PLAYERS_KEY)
    if raw is None:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def read_server_max_players_for_type(server_dir: str, server_type: str = "") -> Optional[int]:
    """
    EN: Read configured maximum player count from server.properties or proxy config files (TOML/YAML).
    JA: server.properties またはプロキシ設定ファイル（velocity.toml / config.yml）から最大参加人数を読み取る。
    """
    import re

    if not server_dir:
        return None
    prop_val = read_server_properties_max_players(server_dir)
    if prop_val is not None:
        return prop_val

    stype = (server_type or "").strip().lower()
    if stype == "velocity":
        toml_path = os.path.join(server_dir, "velocity.toml")
        if os.path.isfile(toml_path):
            try:
                with open(toml_path, "r", encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        stripped = line.strip()
                        if stripped.startswith("#"):
                            continue
                        m = re.match(r"^show-max-players\s*=\s*(-?\d+)", stripped)
                        if m:
                            return int(m.group(1))
            except (OSError, ValueError):
                return None
    if stype in ("bungeecord", "waterdogpe", "geyser_standalone", "bedrock_connect"):
        yml_path = os.path.join(server_dir, "config.yml")
        if os.path.isfile(yml_path):
            try:
                with open(yml_path, "r", encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        stripped = line.strip()
                        if stripped.startswith("#"):
                            continue
                        m = re.match(r"^(?:max_players|max-players)\s*:\s*(-?\d+)", stripped)
                        if m:
                            return int(m.group(1))
            except (OSError, ValueError):
                return None
    return None


def _port_keys(server_type: str) -> Tuple[str, ...]:
    """
    EN: Return tuple of recognized port property keys based on server platform type.
    JA: サーバー種別に応じた認識対象ポートキーのタプルを返す。
    """
    return _PORT_KEYS_BY_TYPE.get((server_type or "").lower(), _PORT_KEYS_BY_TYPE["java"])


# ──────────────────────────────────────────────
# Java 版 MOTD の保存形式エンコード
# ──────────────────────────────────────────────
# UI の内部表現 (§ 記法 + 実改行 + 非 ASCII はそのまま) を
# server.properties 保存形式へ変換する。
#   - § → \u00A7  (全バージョン共通。properties ファイルに § を直接書かない)
#   - 実改行 → \n (リテラル 2 文字。MOTD は 2 行まで)
#   - MC 1.19 and earlier: escape non-ASCII characters as \uXXXX because older Java editions read ISO-8859-1.
#   - MC 1.20 以降: UTF-8 のまま直接保存可能なのでエスケープしない
# いずれも純粋な文字列処理のみで、OS 依存の API・外部コマンドは使わない
# (Windows / Ubuntu / Termux で同一の挙動)。


def mc_version_requires_unicode_escape(mc_version: str) -> bool:
    """
    EN: Determine whether Minecraft version requires non-ASCII characters escaped as \\uXXXX sequences.
    JA: 非 ASCII 文字を \\uXXXX エスケープシーケンスとして保存すべきバージョンかを判定する。
    """
    parts = (mc_version or "").strip().split(".")
    try:
        major = int(parts[0])
        minor = int(parts[1]) if len(parts) > 1 else 0
    except (ValueError, IndexError):
        return True
    if major != 1:
        return major < 1
    return minor <= 19


def _escape_non_ascii(text: str) -> str:
    r"""
    EN: Convert non-ASCII unicode characters to \uXXXX escape sequences for older Minecraft server versions (< 1.20).
    JA: Minecraft 1.19 以前向けの properties ファイルで非 ASCII 文字を \uXXXX エスケープシーケンスへ変換する。
    """
    out: list[str] = []
    for ch in text:
        cp = ord(ch)
        if cp > 0x7F:
            if cp <= 0xFFFF:
                out.append(f"\\u{cp:04x}")
            else:
                # サロゲートペア (絵文字等の BMP 外文字)
                hi = 0xD800 + ((cp - 0x10000) >> 10)
                lo = 0xDC00 + ((cp - 0x10000) & 0x3FF)
                out.append(f"\\u{hi:04x}\\u{lo:04x}")
        else:
            out.append(ch)
    return "".join(out)


def encode_java_motd_for_properties(motd: str, mc_version: str) -> str:
    """
    EN: Encode internal Java edition MOTD string representation for server.properties persistence.
    JA: UI 内部表現の Java 版 MOTD を server.properties 保存形式へエンコード変換する。
    """
    out = (motd or "").replace("\r\n", "\n").replace("\r", "\n")
    out = out.replace("\u00a7", "\\u00A7")
    out = out.replace("\n", "\\n")
    if mc_version_requires_unicode_escape(mc_version):
        out = _escape_non_ascii(out)
    return out


def normalize_bedrock_server_name(name: str) -> str:
    """
    EN: Normalize Bedrock server name string into clean single-line representation.
    JA: Bedrock の server-name プロパティを改行のない単一行文字列へ正規化する。
    """
    import re

    return re.sub(r"\s*\r?\n\s*", " ", name or "").strip()


def _parse_properties(lines: list[str]) -> Dict[str, str]:
    """
    EN: Parse raw server.properties lines into key-value configuration dictionary.
    JA: server.properties の行リストを key=value の設定辞書へパース変換する。
    """
    props: Dict[str, str] = {}
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("!"):
            continue
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        props[key.strip()] = value.strip()
    return props


def read_raw_properties(server_dir: str) -> Dict[str, str]:
    """
    EN: Every key of server.properties as written, or an empty mapping when there is no readable file.
    JA: server.properties の全項目を記載どおりに返す。読めるファイルがない場合は空の辞書を返す。
    """
    try:
        with open(_props_path(server_dir), "r", encoding="utf-8", errors="replace") as f:
            return _parse_properties(f.read().splitlines())
    except OSError:
        return {}


def read_server_properties_port(server_dir: str, server_type: str) -> Optional[int]:
    """
    EN: Read primary server port from server.properties file, returning None if absent.
    JA: server.properties ファイルからプライマリポート番号を読み取り、未設定時は None を返す。
    """
    props_path = _props_path(server_dir)
    if not os.path.isfile(props_path):
        return None
    try:
        with open(props_path, "r", encoding="utf-8", errors="replace") as f:
            props = _parse_properties(f.readlines())
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"Failed to read server.properties at {server_dir}: {exc}")
        return None
    raw = props.get("server-port")
    if raw is None:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def sync_properties_to_db(server) -> Tuple[bool, bool]:
    """
    EN: Synchronize configuration values from server.properties file back into database model.
    JA: server.properties ファイルの設定値をデータベースレコード側へ反映同期する。
    """
    if not server.directory or not os.path.isdir(server.directory):
        return False, False

    props_path = _props_path(server.directory)
    if not os.path.isfile(props_path):
        return False, False

    try:
        with open(props_path, "r", encoding="utf-8", errors="replace") as f:
            props = _parse_properties(f.readlines())
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"Failed to parse server.properties for sync: {exc}")
        return False, False

    port_changed = False
    motd_changed = False

    # ── ポート: server-port を最優先で取り込む ──
    raw_port = props.get("server-port")
    if raw_port is not None:
        try:
            file_port = int(raw_port)
            if 1 <= file_port <= 65535 and server.port != file_port:
                logger.info(f"Port sync (properties -> db): {server.port} -> {file_port} (server={server.name})")
                server.port = file_port
                port_changed = True
        except (TypeError, ValueError):
            pass

    # ── サブポート: server-portv6 (Bedrock) / query.port (Java) を取り込む ──
    raw_secondary = props.get(secondary_port_key(getattr(server, "server_type", "")))
    if raw_secondary is not None:
        try:
            file_secondary = int(raw_secondary)
            if 1 <= file_secondary <= 65535 and getattr(server, "port_secondary", None) != file_secondary:
                logger.info(
                    f"Secondary port sync (properties -> db): "
                    f"{getattr(server, 'port_secondary', None)} -> {file_secondary} "
                    f"(server={server.name})"
                )
                server.port_secondary = file_secondary
                port_changed = True
        except (TypeError, ValueError):
            pass

    # ── MOTD / server-name: ファイル側が DB と異なれば取り込む ──
    # Java 版は motd キー、Bedrock 版は server-name キーを読む。
    file_motd = props.get(motd_property_key(getattr(server, "server_type", "")))
    if file_motd is not None and server.motd != file_motd:
        logger.info(f"MOTD sync (properties -> db): server={server.name}")
        server.motd = file_motd
        motd_changed = True

    # ── RCON 設定の逆方向取り込み (Java 版のみ) ──
    # ファイルエディタ等で enable-rcon / rcon.port / rcon.password が
    # 手動変更されていた場合に DB へ取り込み、双方向整合を保つ。
    if (getattr(server, "server_type", "") or "").lower() != "bedrock":
        rcon_changed = False
        raw_enable = props.get(_RCON_ENABLE_KEY)
        if raw_enable is not None:
            file_enabled = raw_enable.strip().lower() == "true"
            if getattr(server, "rcon_enabled", True) != file_enabled:
                logger.info(f"RCON enable sync (properties -> db): {file_enabled} (server={server.name})")
                server.rcon_enabled = file_enabled
                rcon_changed = True
        raw_rcon_port = props.get(_RCON_PORT_KEY)
        if raw_rcon_port is not None:
            try:
                file_rcon_port = int(raw_rcon_port)
                if 1 <= file_rcon_port <= 65535 and getattr(server, "rcon_port", None) != file_rcon_port:
                    logger.info(f"RCON port sync (properties -> db): {file_rcon_port} (server={server.name})")
                    server.rcon_port = file_rcon_port
                    rcon_changed = True
            except (TypeError, ValueError):
                pass
        raw_rcon_password = props.get(_RCON_PASSWORD_KEY)
        if raw_rcon_password is not None and raw_rcon_password != _read_rcon_password(server):
            logger.info(f"RCON password sync (properties -> db): server={server.name}")
            server.rcon_password = encrypt_str(raw_rcon_password)
            rcon_changed = True
        if rcon_changed:
            # 戻り値のタプル形状は維持しつつ、呼び出し側が commit するよう
            # RCON 変更は port_changed 側に乗せて「変更有り」を伝える。
            port_changed = True

    return port_changed, motd_changed


def sync_server_properties(server, *, create: bool = True) -> None:
    """DB → server.properties 方向の同期 (ポート + MOTD)。

    Parameters
    ----------
    server: MinecraftServer
        ポート / MOTD / server_type / directory を持つサーバーレコード。
    create: bool
        True の場合、server.properties が存在しなければ新規作成する
        (サーバー作成直後の「作成時点で反映」を担保するため)。
        既存ファイルがある場合はコメント・他設定行を保持したまま
        対象キーのみを書き換える。

    Notes
    -----
    - 書き換え対象:
        Java    : server-port / query.port / motd
        Bedrock : server-port / server-portv6 / server-name
    - 対象キーがファイル内に無ければ末尾に追記する。
    - I/O 失敗時は警告ログのみで例外は投げない
      (サーバー起動フローを阻害しないため)。
    """
    server_dir = server.directory
    if not server_dir:
        return

    port = int(server.port or 25565)
    server_type = (server.server_type or "").lower()
    is_bedrock = server_type == "bedrock"
    keys = _port_keys(server_type)

    # EN: Use explicit port_secondary when configured, otherwise align Bedrock to port+1 and Java to port.
    # JA: port_secondary が明示設定されている場合はその値を採用し、未設定時は Bedrock=port+1 / Java=port に揃える。
    secondary = getattr(server, "port_secondary", None)

    # キーごとの書き込み値を組み立てる
    port_values: Dict[str, str] = {}
    for key in keys:
        if key == secondary_port_key(server_type):
            if secondary is not None:
                port_values[key] = str(int(secondary))
            elif server_type == "bedrock":
                port_values[key] = str(port + _BEDROCK_IPV6_OFFSET)
            else:
                port_values[key] = str(port)
        else:
            port_values[key] = str(port)
    # MOTD 相当項目は呼び出し元が明示的に値を持っている場合のみ同期する。
    # (motd=None の軽量シム経由で既存行を空に上書きしないため)
    # 保存先キーは Java=motd / Bedrock=server-name。
    # Java 版は mc_version に応じて保存形式へエンコードする
    # (§→\u00A7, 改行→\n, 1.19 以下は非 ASCII を \uXXXX)。
    # Bedrock 版は単一行文字列へ正規化する。
    raw_motd = getattr(server, "motd", None)
    if raw_motd is not None:
        if server_type == "bedrock":
            port_values[motd_property_key(server_type)] = normalize_bedrock_server_name(str(raw_motd))
        else:
            port_values[motd_property_key(server_type)] = encode_java_motd_for_properties(
                str(raw_motd), getattr(server, "mc_version", "") or ""
            )

    # ── RCON 連携設定の順方向同期 (Java 版のみ) ──
    # enable-rcon / rcon.port / rcon.password を server.properties へ自動書き込みする。
    # rcon_enabled=True かつパスワード未設定の場合は secrets.token_urlsafe(24) で
    # 自動生成して DB へ保存する (呼び出し側で commit)。ゼロコンフィグ方針の中核。
    if server_type != "bedrock":
        rcon_enabled = getattr(server, "rcon_enabled", True)
        if rcon_enabled is not None:
            port_values[_RCON_ENABLE_KEY] = "true" if rcon_enabled else "false"
            if rcon_enabled:
                rcon_port = getattr(server, "rcon_port", None) or _RCON_DEFAULT_PORT
                port_values[_RCON_PORT_KEY] = str(int(rcon_port))
                rcon_password = _read_rcon_password(server)
                if not rcon_password:
                    # パスワード自動生成 (OS CSPRNG 経由の secrets を使用)。
                    # DB には暗号化して保存し、properties には Minecraft 本体仕様上
                    # やむを得ず平文で書き込む (設定画面にその旨の注意書きを表示)。
                    rcon_password = secrets.token_urlsafe(24)
                    try:
                        server.rcon_password = encrypt_str(rcon_password)
                        logger.info(f"RCON password auto-generated for server={getattr(server, 'name', '')}")
                    except Exception as exc:  # noqa: BLE001
                        logger.warning(f"Failed to encrypt auto-generated RCON password: {exc}")
                        rcon_password = ""
                if rcon_password:
                    port_values[_RCON_PASSWORD_KEY] = rcon_password

    props_path = _props_path(server_dir)

    # プロキシおよびネットワーク補助サーバーは server.properties を標準利用しないため
    # 既存ファイルが存在しない場合の新規作成はスキップする
    if server_type in _PROXY_OR_AUX_TYPES and not os.path.isfile(props_path):
        return

    if not os.path.isfile(props_path):
        if not create:
            return
        # ── 新規作成: ポートが作成時点から反映されるようにする ──
        try:
            os.makedirs(server_dir, exist_ok=True)
            with open(props_path, "w", encoding="utf-8") as f:
                f.write("#Minecraft server properties\n")
                f.write("#Generated by SectorTail (port sync)\n")
                for key in keys:
                    f.write(_format_prop_line(key, port_values[key], is_bedrock=is_bedrock))
                motd_key = motd_property_key(server_type)
                if motd_key in port_values:
                    f.write(_format_prop_line(motd_key, port_values[motd_key], is_bedrock=is_bedrock))
                for rcon_key in _RCON_KEYS:
                    if rcon_key in port_values:
                        f.write(_format_prop_line(rcon_key, port_values[rcon_key], is_bedrock=is_bedrock))
            logger.info(f"server.properties created with port={port} at {server_dir}")
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"Failed to create server.properties: {exc}")
        return

    try:
        with open(props_path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()

        written: Dict[str, bool] = {key: False for key in port_values}
        new_lines: list[str] = []
        for line in lines:
            stripped = line.lstrip()
            if stripped.startswith("#") or stripped.startswith("!"):
                new_lines.append(line)
                continue
            key, sep, _value = stripped.partition("=")
            key = key.strip()
            if sep and key in port_values:
                new_lines.append(_format_prop_line(key, port_values[key], is_bedrock=is_bedrock))
                written[key] = True
            else:
                new_lines.append(line)

        for key, value in port_values.items():
            if not written[key]:
                new_lines.append(_format_prop_line(key, value, is_bedrock=is_bedrock))

        with open(props_path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
        logger.info(f"server.properties synced port={port} type={server_type} at {server_dir}")
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"Failed to sync server.properties: {exc}")


# ──────────────────────────────────────────────
# EN: Update existing configuration keys during server import workflows.
# JA: サーバーインポート時における既存設定キーのみの更新処理。
# ──────────────────────────────────────────────


def apply_import_properties(
    directory: str,
    *,
    server_type: str,
    port: int,
    port_secondary: Optional[int],
) -> dict:
    """
    EN: Update existing configuration keys in server.properties during server import workflows.
    JA: サーバーインポート時、server.properties に存在する既存キーのみを安全に更新適用する。
    """
    props_path = _props_path(directory)
    if not os.path.isfile(props_path):
        logger.info(f"server.properties not found at {directory}; skip import sync (no create)")
        return {"updated": [], "created": False}

    stype = (server_type or "").lower()
    keys = _port_keys(stype)
    values: Dict[str, str] = {}
    for key in keys:
        if key == secondary_port_key(stype):
            if port_secondary is not None:
                values[key] = str(int(port_secondary))
        else:
            values[key] = str(int(port))

    try:
        with open(props_path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()

        updated: list[str] = []
        new_lines: list[str] = []
        for line in lines:
            stripped = line.lstrip()
            # コメント行はそのまま保持
            if stripped.startswith("#") or stripped.startswith("!"):
                new_lines.append(line)
                continue
            key, sep, _value = stripped.partition("=")
            key = key.strip()
            # 既存キーのみ更新 (ファイル内に無いキーは追記しない)
            if sep and key in values:
                new_lines.append(_format_prop_line(key, values[key], is_bedrock=stype == "bedrock"))
                if key not in updated:
                    updated.append(key)
            else:
                new_lines.append(line)

        with open(props_path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
        logger.info(f"server.properties import-synced port={port} type={stype} at {directory}")
        return {"updated": updated, "created": False}
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"Failed to apply import server.properties: {exc}")
        return {"updated": [], "created": False}


_RESERVED_MANAGED_KEYS: frozenset[str] = frozenset(
    {"rcon.password", "enable-rcon", "rcon.port", "motd", "server-name"}
)
_SENSITIVE_PROP_KEYS: frozenset[str] = frozenset({"rcon.password"})


def read_categorized_properties(server) -> dict:
    """
    EN: Return categorized server properties and metadata based on server platform edition.
    JA: サーバープラットフォーム種別に基づいて分類された設定項目とメタデータを返却する。
    """
    stype = (getattr(server, "server_type", "") or "").lower()
    from services.server_properties_specs import (
        BEDROCK_PROPERTIES_SPEC,
        JAVA_PROPERTIES_SPEC,
        PROXY_PRIMARY_CONFIG_FILES,
    )

    if stype in _PROXY_OR_AUX_TYPES:
        return {
            "edition": "proxy",
            "server_type": stype,
            "has_game_properties": False,
            "is_proxy": True,
            "config_file": PROXY_PRIMARY_CONFIG_FILES.get(stype, "config.yml"),
            "properties": {},
            "schema": [],
            "custom_properties": {},
        }

    props_path = _props_path(server.directory or "")
    raw_props: dict[str, str] = {}
    if os.path.isfile(props_path):
        try:
            with open(props_path, "r", encoding="utf-8", errors="replace") as f:
                raw_props = _parse_properties(f.readlines())
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"Failed to read properties at {server.directory}: {exc}")

    is_bedrock = stype == "bedrock"
    spec = BEDROCK_PROPERTIES_SPEC if is_bedrock else JAVA_PROPERTIES_SPEC
    edition = "bedrock" if is_bedrock else "java"

    properties: dict[str, str] = {}
    known_keys = {item["key"] for item in spec}
    custom_props: dict[str, str] = {}

    # EN: Exclude internal security secrets and dedicated-UI fields from custom_properties.
    # JA: 認証秘密情報および専用 UI 管理項目がカスタム項目へ露出しないよう除外する。
    for k, v in raw_props.items():
        if k in _SENSITIVE_PROP_KEYS:
            continue
        val = v
        if not is_bedrock and "\\u" in val:
            try:
                val = val.encode("raw_unicode_escape").decode("unicode_escape")
            except Exception:  # noqa: BLE001
                pass
        properties[k] = val
        if k not in known_keys and k not in _PORT_KEYS_BY_TYPE.get(edition, ()) and k not in _RESERVED_MANAGED_KEYS:
            custom_props[k] = val

    for item in spec:
        k = item["key"]
        if k not in properties:
            properties[k] = str(item["default"]).lower() if isinstance(item["default"], bool) else str(item["default"])

    return {
        "edition": edition,
        "server_type": stype,
        "has_game_properties": True,
        "is_proxy": False,
        "config_file": "server.properties",
        "properties": properties,
        "schema": spec,
        "custom_properties": custom_props,
    }


def save_categorized_properties(
    server,
    updates: dict[str, Any],
    deleted_keys: Optional[list[str]] = None,
) -> dict:
    """
    EN: Update server.properties preserving line order and comments, supporting custom key deletion and DB sync.
    JA: 既存コメントと行順を保持しながら server.properties を更新・不要カスタムキーを削除し、対応する DB 項目を同期する。
    """
    stype = (getattr(server, "server_type", "") or "").lower()
    if stype in _PROXY_OR_AUX_TYPES:
        raise ValueError(f"Server type {stype} does not use server.properties")

    updates = {_normalize_property_key(k): v for k, v in updates.items()}

    server_dir = getattr(server, "directory", "") or ""
    props_path = _props_path(server_dir)
    os.makedirs(server_dir, exist_ok=True)

    is_bedrock = stype == "bedrock"
    edition = "bedrock" if is_bedrock else "java"
    mc_ver = getattr(server, "mc_version", "") or ""
    needs_escape = not is_bedrock and mc_version_requires_unicode_escape(mc_ver)

    formatted_updates: dict[str, str] = {}
    for k, v in updates.items():
        if k in _SENSITIVE_PROP_KEYS:
            continue
        str_val = str(v).lower() if isinstance(v, bool) else str(v)
        if not is_bedrock and needs_escape and any(ord(c) > 127 for c in str_val):
            str_val = _escape_non_ascii(str_val)
        formatted_updates[k] = str_val

    protected_delete_keys = (
        _SENSITIVE_PROP_KEYS | _RESERVED_MANAGED_KEYS | set(_PORT_KEYS_BY_TYPE.get(edition, ()))
    )
    delete_set: set[str] = set()
    for raw_k in deleted_keys or ():
        key_name = str(raw_k or "").strip()
        if not key_name or key_name in protected_delete_keys or key_name in formatted_updates:
            continue
        delete_set.add(key_name)

    lines: list[str] = []
    if os.path.isfile(props_path):
        try:
            with open(props_path, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"Failed to read existing properties before save: {exc}")

    if not lines:
        lines = [
            "#Minecraft server properties\n",
            f"#Generated by SectorTail for {_sanitize_prop_line(getattr(server, 'name', ''))}\n",
        ]

    written: dict[str, bool] = {k: False for k in formatted_updates}
    new_lines: list[str] = []

    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith("#") or stripped.startswith("!"):
            new_lines.append(line)
            continue
        key, sep, _val = stripped.partition("=")
        key = key.strip()
        if sep and key in delete_set:
            continue
        if sep and key in formatted_updates:
            new_lines.append(_format_prop_line(key, formatted_updates[key], is_bedrock=is_bedrock))
            written[key] = True
        else:
            new_lines.append(line)

    for k, v in formatted_updates.items():
        if not written[k]:
            new_lines.append(_format_prop_line(k, v, is_bedrock=is_bedrock))

    with open(props_path, "w", encoding="utf-8") as f:
        f.writelines(new_lines)

    motd_key = motd_property_key(stype)
    if motd_key in updates:
        server.motd = str(updates[motd_key])
    if "server-port" in updates:
        try:
            server.port = int(updates["server-port"])
        except (ValueError, TypeError):
            pass

    return read_categorized_properties(server)
