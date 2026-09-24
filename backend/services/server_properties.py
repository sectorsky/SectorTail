"""
server.properties 同期ヘルパー
===============================

[今回追加] (改修①: ポート番号の server.properties 反映 / 同期)

Sector-Tail の管理画面上で設定・表示される ``MinecraftServer.port`` と、
実際のサーバーディレクトリ内の ``server.properties`` (Java 版) /
``server.properties`` の ``server-port`` 系キー (Bedrock 版) を
常に一致させるための共通モジュール。

設計意図
--------
- 旧実装では ``routers/servers.py`` と ``services/minecraft_control.py`` に
  ``_sync_server_properties`` が *重複実装* されており、
  (a) Java 版 (server-port / query.port) しか書き換えず
      Bedrock 版 (server-portv6 等) は未対応だった、
  (b) サーバー作成直後は server.properties が存在しないため
      「作成時に設定したポート」がどこにも永続化されず、
      起動時に Minecraft がデフォルト 25565 で生成する
      ——という 2 つの不整合があった。
- 本モジュールでは 1 箇所に同期ロジックを集約し、
  「server.properties が無ければ *作成する*」ことで
  サーバー作成直後から管理画面のポート番号と実ファイルを一致させる。
- また、管理画面から server.properties を手動編集された場合でも
  逆方向 (properties → DB) の同期でポート値を取り込めるようにする。

公開関数
--------
- ``sync_properties_to_db(server)``:
      server.properties → DB (逆方向同期)。
      ポート / MOTD がファイル側で変更されていれば server レコードを更新する。
      呼び出し側は必要に応じて ``db.commit()`` すること。
      戻り値は ``(changed_port, changed_motd)``。

- ``sync_server_properties(server, *, create=True)``:
      DB → server.properties (順方向同期)。
      ``server.port`` / ``server.motd`` をファイルへ書き込む。
      既存のコメント行・その他の設定行は一切破壊しない。
      Bedrock の場合は IPv4 / IPv6 双方のポートキーを同期する。

いずれも OS 依存の API は使わない (open/os.path のみ) ので、
Windows / Ubuntu / Termux の全環境で同一の挙動となる。
"""
from __future__ import annotations

import logging
import os
import secrets
from typing import Dict, Optional, Tuple

from core.crypto import encrypt_str, decrypt_str

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# 同期対象キー
# ──────────────────────────────────────────────
# Java 版: server-port / query.port を管理ポートに揃える。
# Bedrock 版: server-port (IPv4) / server-portv6 (IPv6) を管理ポートに揃える
#             (query.port は Bedrock では使われない)。
#
# [改修④] 先頭キー (server-port) はメインポート (MinecraftServer.port)、
# 2番目キー (Bedrock=server-portv6 / Java=query.port) はサブポート
# (MinecraftServer.port_secondary) と対応付け、個別に編集できるようにする。
_PORT_KEYS_BY_TYPE: Dict[str, Tuple[str, ...]] = {
    "bedrock": ("server-port", "server-portv6"),
    "java":    ("server-port", "query.port"),
}

# [改修④] サブポートキー (server_type -> サブポートに対応するプロパティキー)
_SECONDARY_PORT_KEY_BY_TYPE: Dict[str, str] = {
    "bedrock": "server-portv6",
    "java":    "query.port",
}

_BEDROCK_IPV6_OFFSET = 1  # Bedrock 既定: IPv4=19132 / IPv6=19133 (差分 +1)

# ──────────────────────────────────────────────
# [今回改修] MOTD 相当項目の保存先キー (サーバー種別で分岐)
# ──────────────────────────────────────────────
# Java 版  : ``motd``        (2行 / § 記法の色・装飾コード対応)
# Bedrock 版: ``server-name`` (単一行 / セミコロン禁止の任意文字列)
# Bedrock Dedicated Server では MOTD 相当の表示名として server-name が使われる
# ため、Bedrock では motd キーではなく server-name を読込・保存する。
_MOTD_KEY_BY_TYPE: Dict[str, str] = {
    "bedrock": "server-name",
    "java":    "motd",
}

_MOTD_KEY = "motd"  # 後方互換の参照用 (Java の保存先キー)

# ──────────────────────────────────────────────
# [TSK-06] RCON 連携設定キー (Java 版のみ。Bedrock は対象外)
# ──────────────────────────────────────────────
_RCON_ENABLE_KEY = "enable-rcon"
_RCON_PORT_KEY = "rcon.port"
_RCON_PASSWORD_KEY = "rcon.password"
_RCON_KEYS = (_RCON_ENABLE_KEY, _RCON_PORT_KEY, _RCON_PASSWORD_KEY)
_RCON_DEFAULT_PORT = 25575


def _read_rcon_password(server) -> str:
    """server.rcon_password (暗号化済み) を復号して返す。失敗時は空文字。"""
    raw = getattr(server, "rcon_password", "") or ""
    if not raw:
        return ""
    try:
        return decrypt_str(raw)
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"Failed to decrypt RCON password: {exc}")
        return ""


def read_rcon_config_from_server(server) -> Optional[Tuple[str, int, str]]:
    """[TSK-06] MinecraftServer レコードから RCON 接続設定 (host, port, password) を解決する。

    - Java 版以外 / rcon_enabled=False / パスワード未設定の場合は None。
    - ポート未設定 (None) は既定 25575。
    - 接続先は同一ホストの管理下プロセス前提のため 127.0.0.1 固定。
    """
    if getattr(server, "server_type", "").lower() == "bedrock":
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
    """サーバー種別に対応する MOTD 相当項目のプロパティキーを返す
    (不明な種別は Java 扱い = ``motd``)。"""
    return _MOTD_KEY_BY_TYPE.get((server_type or "").lower(), _MOTD_KEY_BY_TYPE["java"])


def secondary_port_key(server_type: str) -> str:
    """サーバー種別に対応するサブポートのプロパティキーを返す (不明な種別は Java 扱い)。"""
    return _SECONDARY_PORT_KEY_BY_TYPE.get(
        (server_type or "").lower(), _SECONDARY_PORT_KEY_BY_TYPE["java"]
    )


def _props_path(server_dir: str) -> str:
    return os.path.join(server_dir, "server.properties")


# [改修⑥] server.properties の「最大参加人数」キー (Java 版 / Bedrock 版共通)。
_MAX_PLAYERS_KEY = "max-players"


def read_server_properties_max_players(server_dir: str) -> Optional[int]:
    """[改修⑥] server.properties から最大参加人数 (max-players) を読み取る。

    サーバー詳細画面上部の「プレイヤー数 (現在の参加人数 / 最大人数)」表示で
    分母となる値。Java 版・Bedrock 版ともに ``max-players`` キーを持つため
    サーバー種別を問わず共通で利用できる。
    ファイル欠落・キー未設定・数値として解釈できない場合は None を返す
    (呼び出し側は「取得不可」として表示をフォールバックする)。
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


def _port_keys(server_type: str) -> Tuple[str, ...]:
    """サーバー種別に応じたポートキー一覧を返す (不明な種別は Java 扱い)。"""
    return _PORT_KEYS_BY_TYPE.get(
        (server_type or "").lower(), _PORT_KEYS_BY_TYPE["java"]
    )


# ──────────────────────────────────────────────
# [今回改修] Java 版 MOTD の保存形式エンコード
# ──────────────────────────────────────────────
# UI の内部表現 (§ 記法 + 実改行 + 非 ASCII はそのまま) を
# server.properties 保存形式へ変換する。
#   - § → \u00A7  (全バージョン共通。properties ファイルに § を直接書かない)
#   - 実改行 → \n (リテラル 2 文字。MOTD は 2 行まで)
#   - MC 1.19 以下: 非 ASCII 文字 (日本語等) を \uXXXX エスケープ
#     (旧来の Java は server.properties を ISO-8859-1 として読むため)
#   - MC 1.20 以降: UTF-8 のまま直接保存可能なのでエスケープしない
# いずれも純粋な文字列処理のみで、OS 依存の API・外部コマンドは使わない
# (Windows / Ubuntu / Termux で同一の挙動)。

def mc_version_requires_unicode_escape(mc_version: str) -> bool:
    r"""非 ASCII 文字を \uXXXX エスケープして保存すべきバージョンかを判定する。

    1.19 以下 → True / 1.20 以降 → False。
    "1.19.4" のようなリリース表記以外 (snapshot 等) は安全側で True。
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
    r"""非 ASCII 文字を \uXXXX エスケープシーケンスへ変換する (1.19 以下向け)。"""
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
    """UI 内部表現の Java 版 MOTD を server.properties 保存形式へ変換する。"""
    out = (motd or "").replace("\r\n", "\n").replace("\r", "\n")
    out = out.replace("\u00a7", "\\u00A7")
    out = out.replace("\n", "\\n")
    if mc_version_requires_unicode_escape(mc_version):
        out = _escape_non_ascii(out)
    return out


def normalize_bedrock_server_name(name: str) -> str:
    """Bedrock の server-name を単一行文字列へ正規化する
    (前後空白を除去し、改行はスペースへ畳む)。"""
    import re
    return re.sub(r"\s*\r?\n\s*", " ", name or "").strip()


def _parse_properties(lines: list[str]) -> Dict[str, str]:
    """server.properties の行リストを key=value の dict に変換する。

    - '#' / '!' で始まる行はコメントとして無視する。
    - 先頭空白は許容する (Minecraft 自体は寛容に読むため)。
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


def read_server_properties_port(server_dir: str, server_type: str) -> Optional[int]:
    """server.properties からポート番号を読み取る。存在しなければ None。

    Java 版は ``server-port``、Bedrock 版は ``server-port`` (IPv4) を優先し、
    数値として解釈できない場合は None を返す。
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
    """server.properties → DB 方向の同期。

    管理画面からファイルエディタ等で server.properties の
    ``server-port`` / ``motd`` が手動変更されていた場合に、
    その値を ``MinecraftServer`` レコードへ取り込む。

    [改修④] サブポートキー (Bedrock=server-portv6 / Java=query.port) も
    ``server.port_secondary`` へ取り込む。

    Returns
    -------
    (port_changed, motd_changed)
        いずれかが True の場合、呼び出し側で commit すれば永続化される。
        (サブポートの変更も port_changed に含める)

    Notes
    -----
    サーバーディレクトリが存在しない / server.properties が無い場合は
    何もしない (作成時は順方向同期 ``sync_server_properties`` が作る)。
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
                logger.info(
                    f"Port sync (properties -> db): {server.port} -> {file_port} "
                    f"(server={server.name})"
                )
                server.port = file_port
                port_changed = True
        except (TypeError, ValueError):
            pass

    # ── [改修④] サブポート: server-portv6 (Bedrock) / query.port (Java) を取り込む ──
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

    # ── [今回改修] MOTD / server-name: ファイル側が DB と異なれば取り込む ──
    # Java 版は motd キー、Bedrock 版は server-name キーを読む。
    file_motd = props.get(motd_property_key(getattr(server, "server_type", "")))
    if file_motd is not None and server.motd != file_motd:
        logger.info(f"MOTD sync (properties -> db): server={server.name}")
        server.motd = file_motd
        motd_changed = True

    # ── [TSK-06] RCON 設定の逆方向取り込み (Java 版のみ) ──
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

    port = int(server.port)
    server_type = (server.server_type or "").lower()
    keys = _port_keys(server_type)

    # [改修④] サブポート。
    # port_secondary が明示設定されていればそれを使い、未設定 (None) なら
    # 従来通り Bedrock=port+1 / Java=port で揃える (後方互換)。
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
    # [今回改修] 保存先キーは Java=motd / Bedrock=server-name。
    # Java 版は mc_version に応じて保存形式へエンコードする
    # (§→\u00A7, 改行→\n, 1.19 以下は非 ASCII を \uXXXX)。
    # Bedrock 版は単一行文字列へ正規化する。
    raw_motd = getattr(server, "motd", None)
    if raw_motd is not None:
        if server_type == "bedrock":
            port_values[motd_property_key(server_type)] = normalize_bedrock_server_name(
                str(raw_motd)
            )
        else:
            port_values[motd_property_key(server_type)] = encode_java_motd_for_properties(
                str(raw_motd), getattr(server, "mc_version", "") or ""
            )

    # ── [TSK-06] RCON 連携設定の順方向同期 (Java 版のみ) ──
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
                    # [TSK-06] パスワード自動生成 (OS CSPRNG 経由の secrets を使用)。
                    # DB には暗号化して保存し、properties には Minecraft 本体仕様上
                    # やむを得ず平文で書き込む (設定画面にその旨の注意書きを表示)。
                    rcon_password = secrets.token_urlsafe(24)
                    try:
                        server.rcon_password = encrypt_str(rcon_password)
                        logger.info(
                            f"RCON password auto-generated for server={getattr(server, 'name', '')}"
                        )
                    except Exception as exc:  # noqa: BLE001
                        logger.warning(f"Failed to encrypt auto-generated RCON password: {exc}")
                        rcon_password = ""
                if rcon_password:
                    port_values[_RCON_PASSWORD_KEY] = rcon_password

    props_path = _props_path(server_dir)

    if not os.path.isfile(props_path):
        if not create:
            return
        # ── 新規作成: ポートが作成時点から反映されるようにする ──
        try:
            os.makedirs(server_dir, exist_ok=True)
            with open(props_path, "w", encoding="utf-8") as f:
                f.write("#Minecraft server properties\n")
                f.write("#Generated by Sector-Tail (port sync)\n")
                for key in keys:
                    f.write(f"{key}={port_values[key]}\n")
                motd_key = motd_property_key(server_type)
                if motd_key in port_values:
                    f.write(f"{motd_key}={port_values[motd_key]}\n")
                # [TSK-06] RCON キーも新規作成時に含める (Java 版のみ port_values に存在)
                for rcon_key in _RCON_KEYS:
                    if rcon_key in port_values:
                        f.write(f"{rcon_key}={port_values[rcon_key]}\n")
            logger.info(
                f"server.properties created with port={port} at {server_dir}"
            )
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
            # コメント行はそのまま保持
            if stripped.startswith("#") or stripped.startswith("!"):
                new_lines.append(line)
                continue
            key, sep, _value = stripped.partition("=")
            key = key.strip()
            if sep and key in port_values:
                new_lines.append(f"{key}={port_values[key]}\n")
                written[key] = True
            else:
                new_lines.append(line)

        # ファイル内に存在しなかったキーは末尾に追記
        for key, value in port_values.items():
            if not written[key]:
                new_lines.append(f"{key}={value}\n")

        with open(props_path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
        logger.info(
            f"server.properties synced port={port} "
            f"type={server_type} at {server_dir}"
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"Failed to sync server.properties: {exc}")


# ──────────────────────────────────────────────
# [今回追加: インポート刷新 Part 04] インポート専用の既存キーのみ更新 (REQ-015)
# ──────────────────────────────────────────────


def apply_import_properties(
    directory: str,
    *,
    server_type: str,
    port: int,
    port_secondary: Optional[int],
) -> dict:
    """インポート専用: server.properties が存在する場合のみ、既存キーのみ更新する。

    全体編 §H-3 の確定仕様:
      - ファイル不在: 作成せず ``{"updated": [], "created": False}`` を返す〔補完 C-16〕
      - Java: ``server-port``=port (存在時のみ)、``query.port``=port_secondary (存在時のみ)
      - Bedrock: ``server-port``=port、``server-portv6``=port_secondary (存在時のみ)
      - 存在しないキーを新規追加しない。未知キー・コメント行・並び順は保持する。
      - 戻り値 ``{"updated": [key, ...], "created": False}``

    既存の ``sync_server_properties`` (create=True でファイル作成・キー追記し得る)
    とは意図的に分離し、インポートでは既存ファイルの内容を最小限の変更に留める。
    I/O 失敗時は警告ログのみで例外は投げない (登録フローを阻害しない)。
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
                new_lines.append(f"{key}={values[key]}\n")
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
