# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for world layout detection and the transactional reset engine.
JA: ワールド構成の判別と、取り消し可能なリセットエンジンのテスト。
"""

from __future__ import annotations

import json
import os
import shutil
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from services import world_manager
from services.world_reset import engine
from services.world_reset.errors import WorldResetError
from services.world_reset.layout import MAIN_TARGETS, QUARANTINE_DIR, detect_layout
from services.world_reset.options import parse_options
from tests.world_reset_helpers import LAYOUTS, SEED, add_dimension, add_world, make_server, snapshot

JAVA_LAYOUTS = sorted(LAYOUTS)


def _run(server, backup_dir: Path | None, *, job_id: str = "job", label: str = "auto_terrain", **plan):
    plan.setdefault("targets", MAIN_TARGETS)
    return engine.execute_reset(
        engine.build_plan(server, **plan),
        server_id=server.id,
        job_id=job_id,
        label=label,
        backup_dir=str(backup_dir) if backup_dir else None,
    )


def _is_chunk(path: str) -> bool:
    return path.endswith((".mca", ".ldb"))


@pytest.mark.parametrize("layout", JAVA_LAYOUTS)
def test_terrain_reset_erases_chunks_only(layout: str, tmp_path: Path):
    server = make_server(tmp_path / "s", layout)
    before = snapshot(tmp_path / "s")
    result = _run(server, tmp_path / "b")
    after = snapshot(tmp_path / "s")

    assert not any(_is_chunk(path) for path in after)
    removed = set(before) - set(after)
    assert all(_is_chunk(path) or "raids" in path or "ender_dragon_fight" in path for path in removed)
    assert all(before[path] == content for path, content in after.items())
    assert detect_layout(server).seed == str(SEED)
    with zipfile.ZipFile(result.backup_path) as archive:
        assert set(archive.namelist()) - {engine.MANIFEST_NAME} == removed


@pytest.mark.parametrize("layout", JAVA_LAYOUTS)
def test_single_dimension_reset_leaves_the_others(layout: str, tmp_path: Path):
    server = make_server(tmp_path / "s", layout)
    before = snapshot(tmp_path / "s")
    nether = detect_layout(server).target("nether")
    _run(server, tmp_path / "b", targets=("nether",))
    removed = set(before) - set(snapshot(tmp_path / "s"))
    assert removed and all(path.startswith(f"{nether.root}/") for path in removed)


@pytest.mark.parametrize("layout", [*JAVA_LAYOUTS, "bedrock"])
@pytest.mark.parametrize("mode", ["terrain", "recreate"])
def test_backup_restores_the_exact_previous_state(layout: str, mode: str, tmp_path: Path):
    server = make_server(tmp_path / "s", layout)
    before = snapshot(tmp_path / "s")
    targets = ("overworld",) if layout == "bedrock" else MAIN_TARGETS
    backup_dir = Path(world_manager._get_reset_backup_dir())
    result = _run(server, backup_dir, mode=mode, targets=targets, label=f"auto_{mode}")
    assert snapshot(tmp_path / "s") != before
    world_manager.restore_dimension_backup(server, os.path.basename(result.backup_path))
    assert snapshot(tmp_path / "s") == before


@pytest.mark.parametrize("layout", JAVA_LAYOUTS)
@pytest.mark.parametrize("keep", [True, False])
def test_recreate_keeps_only_what_was_requested(layout: str, keep: bool, tmp_path: Path):
    server = make_server(tmp_path / "s", layout)
    _run(server, tmp_path / "b", mode="recreate", keep_player_data=keep, keep_packs=keep)
    after = snapshot(tmp_path / "s")
    assert not any(path.endswith("level.dat") or _is_chunk(path) for path in after)
    assert any(path.endswith("p.dat") for path in after) is keep
    assert ("world/datapacks/pack/pack.mcmeta" in after) is keep
    # EN: Paper refuses to start when a dimension folder exists without its seed file.
    # JA: Paper は、シード値ファイルのない次元フォルダがあると起動を中止する。
    assert not (tmp_path / "s" / "world/dimensions/minecraft/the_nether").exists()


@pytest.mark.parametrize(
    ("seed_mode", "seed", "expected"), [("random", "", ""), ("current", "", str(SEED)), ("fixed", "abc 1", "abc 1")]
)
def test_recreate_writes_only_the_seed_line(seed_mode: str, seed: str, expected: str, tmp_path: Path):
    server = make_server(tmp_path / "s", "vanilla_modern")
    path = tmp_path / "s" / "server.properties"
    original = path.read_text(encoding="utf-8")
    _run(server, None, mode="recreate", seed_mode=seed_mode, seed=seed)
    assert path.read_text(encoding="utf-8") == original.replace("level-seed=old", f"level-seed={expected}")


def test_seed_line_is_added_and_crlf_is_kept():
    assert engine._with_level_seed(b"a=1\r\nb=2", "7") == b"a=1\r\nb=2\r\nlevel-seed=7\r\n"
    assert engine._with_level_seed(b"level-seed: x\nlevel-seed=y\nb=2\n", "") == b"level-seed=\nb=2\n"


def test_bedrock_terrain_reset_keeps_seed_and_packs(tmp_path: Path):
    server = make_server(tmp_path / "s", "bedrock")
    _run(server, tmp_path / "b", targets=("overworld",))
    assert detect_layout(server).seed == str(SEED)
    assert (tmp_path / "s/worlds/Bedrock level/db").is_dir()
    assert set(snapshot(tmp_path / "s")) == {
        "server.properties",
        "worlds/Bedrock level/level.dat",
        "worlds/Bedrock level/world_behavior_packs.json",
    }


def test_additional_worlds_are_selectable_and_survive_recreation(tmp_path: Path):
    legacy = make_server(tmp_path / "old", "paper_legacy")
    add_world(tmp_path / "old", "resource")
    modern = make_server(tmp_path / "new", "paper_modern")
    add_dimension(tmp_path / "new", "mv/resource")
    assert detect_layout(legacy).target("world:resource") is not None
    assert detect_layout(modern).target("dim:mv:resource") is not None

    main_chunk = "world/dimensions/minecraft/overworld/region/r.0.0.mca"
    _run(modern, tmp_path / "b", targets=("dim:mv:resource",))
    assert main_chunk in snapshot(tmp_path / "new")
    assert not (tmp_path / "new/world/dimensions/mv/resource/region").exists()

    add_dimension(tmp_path / "new", "mv/resource")
    _run(modern, tmp_path / "b", mode="recreate")
    _run(legacy, tmp_path / "b", mode="recreate")
    assert (tmp_path / "new/world/dimensions/mv/resource/region/r.0.0.mca").is_file()
    assert (tmp_path / "old/resource/region/r.0.0.mca").is_file()


def test_mod_dimensions_belong_to_the_recreated_world(tmp_path: Path):
    server = make_server(tmp_path / "s", "vanilla_modern", server_type="neoforge")
    add_dimension(tmp_path / "s", "aether/the_aether")
    _run(server, None, mode="recreate")
    assert not (tmp_path / "s/world/dimensions").exists()


def _expect(code: str, server, **plan) -> None:
    before = snapshot(Path(server.directory))
    with pytest.raises(WorldResetError) as caught:
        _run(server, Path(server.directory).parent / "b", **plan)
    assert caught.value.code == code
    assert snapshot(Path(server.directory)) == before


@pytest.mark.parametrize(
    ("properties", "code"),
    [
        ("level-name=../other\n", "unsafe_level_name"),
        ("level-name=C:evil\n", "unsafe_level_name"),
        ("level-name=.hidden\n", "unsafe_level_name"),
        ("level-name: other\n", "properties_unreadable"),
        ("motd=x\\\nlevel-name=other\n", "properties_unreadable"),
        ("level-name=missing\n", "world_not_found"),
    ],
)
def test_unclear_level_name_never_falls_back_to_another_world(properties: str, code: str, tmp_path: Path):
    server = make_server(tmp_path / "s", "vanilla_legacy")
    (tmp_path / "s/server.properties").write_text(properties, encoding="utf-8")
    _expect(code, server)


def test_ambiguous_missing_and_unsupported_targets_are_refused(tmp_path: Path):
    server = make_server(tmp_path / "s", "vanilla_modern")
    _expect("target_missing", server, targets=("dim:mv:gone",))
    _expect("seed_invalid", server, mode="recreate", seed_mode="fixed", seed="a\nb=c")
    (tmp_path / "s/world/region").mkdir()
    _expect("layout_ambiguous", server, targets=("overworld",))
    for server_type in ("velocity", "geyser_standalone", "unknown"):
        _expect("unsupported_server_type", make_server(tmp_path / server_type, "vanilla_legacy", server_type=server_type))


@pytest.mark.skipif(os.name == "nt", reason="creating symlinks needs extra privileges on Windows")
def test_symlinked_worlds_are_refused(tmp_path: Path):
    outside = tmp_path / "outside"
    server = make_server(tmp_path / "s", "vanilla_legacy")
    shutil.move(str(tmp_path / "s/world/region"), outside)
    (tmp_path / "s/world/region").symlink_to(outside)
    with pytest.raises(WorldResetError) as caught:
        _run(server, tmp_path / "b")
    assert caught.value.code == "symlink_unsupported"
    assert (outside / "r.0.0.mca").is_file()


@pytest.mark.skipif(os.name == "nt", reason="uses the POSIX lock that Minecraft takes on Linux")
def test_world_opened_by_an_untracked_process_is_refused(tmp_path: Path):
    import subprocess
    import sys

    server = make_server(tmp_path / "s", "vanilla_legacy")
    lock = tmp_path / "s/world/session.lock"
    lock.write_bytes(b"x")
    code = "import fcntl,sys;f=open(sys.argv[1],'r+b');fcntl.lockf(f,fcntl.LOCK_EX);print('ok',flush=True);input()"
    with subprocess.Popen([sys.executable, "-c", code, str(lock)], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as other:
        assert other.stdout.readline().strip() == b"ok"
        _expect("world_in_use", server)
        other.communicate(b"\n")
    _run(server, tmp_path / "b")


def test_failed_or_unverified_backup_changes_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    server = make_server(tmp_path / "s", "paper_legacy")
    monkeypatch.setattr(engine.shutil, "disk_usage", lambda _path: SimpleNamespace(free=10))
    _expect("insufficient_space", server)
    monkeypatch.undo()
    monkeypatch.setattr(zipfile.ZipFile, "testzip", lambda _self: "broken.mca")
    _expect("backup_failed", server)
    assert list((tmp_path / "b").glob("*.zip")) == []


def _failing_replace(fail_at: int):
    real, calls = os.replace, {"count": 0}

    def replace(src, dst):
        if not str(src).endswith(".tmp"):
            calls["count"] += 1
            if calls["count"] == fail_at:
                raise PermissionError("file is in use")
        return real(src, dst)

    return replace


@pytest.mark.parametrize("layout", ["paper_legacy", "paper_modern", "bedrock"])
@pytest.mark.parametrize("mode", ["terrain", "recreate"])
def test_failure_at_any_move_restores_every_file(layout: str, mode: str, tmp_path: Path, monkeypatch):
    targets = ("overworld",) if layout == "bedrock" else MAIN_TARGETS
    completed = False
    for fail_at in range(1, 40):
        root = tmp_path / str(fail_at)
        server = make_server(root, layout)
        before = snapshot(root)
        monkeypatch.setattr(engine.os, "replace", _failing_replace(fail_at))
        try:
            _run(server, tmp_path / "b", mode=mode, targets=targets)
            completed = True
        except WorldResetError as exc:
            assert exc.world_intact
            assert snapshot(root) == before
            assert not (root / QUARANTINE_DIR).exists()
        finally:
            monkeypatch.undo()
        if completed:
            break
    assert completed and fail_at > 1


class _Killed(BaseException):
    """
    EN: Stands in for a killed process: ordinary exception handlers must not run any cleanup.
    JA: プロセスの強制終了を模擬する。通常の例外処理による後始末が行われない状況を再現する。
    """


@pytest.mark.parametrize("mode", ["terrain", "recreate"])
def test_kill_at_any_move_is_undone_on_the_next_start(mode: str, tmp_path: Path, monkeypatch):
    real = os.replace
    for die_at in range(1, 60):
        root = tmp_path / str(die_at)
        server = make_server(root, "paper_modern")
        before = snapshot(root)
        calls = {"count": 0}

        def replace(src, dst, calls=calls, die_at=die_at):
            calls["count"] += 1
            if calls["count"] == die_at:
                raise _Killed
            return real(src, dst)

        monkeypatch.setattr(engine.os, "replace", replace)
        try:
            _run(server, None, mode=mode)
            break
        except _Killed:
            monkeypatch.undo()
            assert engine.recover_interrupted(server.directory) in ({"job": False}, {})
            assert snapshot(root) == before
            assert not (root / QUARANTINE_DIR).exists()
    else:
        pytest.fail("the reset never completed")
    assert die_at > 3


def test_completed_marker_survives_until_acknowledged(tmp_path: Path):
    server = make_server(tmp_path / "s", "vanilla_legacy")
    engine.execute_reset(
        engine.build_plan(server, targets=MAIN_TARGETS),
        server_id="srv",
        job_id="job",
        label="auto_terrain",
        backup_dir=None,
        keep_marker=True,
    )
    assert engine.recover_interrupted(server.directory) == {"job": True}
    assert not (tmp_path / "s" / QUARANTINE_DIR).exists()


def test_unrecoverable_rollback_is_reported_and_keeps_files(tmp_path: Path):
    server = make_server(tmp_path / "s", "vanilla_legacy")
    base = tmp_path / "s" / QUARANTINE_DIR / "job"
    base.mkdir(parents=True)
    ops = [{"op": "move", "src": "world/gone", "dst": f"{QUARANTINE_DIR}/job/files/gone", "needs": ""}]
    (base / "journal.json").write_text(json.dumps({"phase": "moving", "ops": ops, "properties": None}), encoding="utf-8")
    with pytest.raises(WorldResetError) as caught:
        engine.recover_interrupted(server.directory)
    assert (caught.value.code, caught.value.world_intact) == ("rollback_failed", False)
    assert base.is_dir()


@pytest.mark.parametrize("fail_at", [1, 2])
def test_failed_restore_keeps_the_current_world(fail_at: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    server = make_server(tmp_path / "s", "vanilla_modern")
    result = _run(server, Path(world_manager._get_reset_backup_dir()), targets=("nether",))
    add_dimension(tmp_path / "s", "minecraft/the_nether")
    before = snapshot(tmp_path / "s")
    monkeypatch.setattr(engine.os, "replace", _failing_replace(fail_at))
    with pytest.raises(WorldResetError):
        world_manager.restore_dimension_backup(server, os.path.basename(result.backup_path))
    assert snapshot(tmp_path / "s") == before


@pytest.mark.parametrize("layout", ["vanilla_modern", "paper_modern"])
def test_manual_reset_works_on_current_worlds(layout: str, tmp_path: Path):
    server = make_server(tmp_path / "s", layout)
    world_manager.reset_dimension(server, "overworld")
    assert not (tmp_path / "s/world/dimensions/minecraft/overworld/region").exists()
    info = world_manager.get_world_info(server)
    assert info["level_seed"] == str(SEED)
    assert [item["resettable"] for item in info["dimensions"]] == [False, True, True]


def test_restore_refuses_backups_of_another_layout(tmp_path: Path):
    server = make_server(tmp_path / "s", "vanilla_legacy")
    backup_dir = Path(world_manager._get_reset_backup_dir())
    result = _run(server, backup_dir)
    shutil.rmtree(tmp_path / "s")
    server = make_server(tmp_path / "s", "vanilla_modern")
    before = snapshot(tmp_path / "s")
    with pytest.raises(WorldResetError) as caught:
        world_manager.restore_dimension_backup(server, os.path.basename(result.backup_path))
    assert caught.value.code == "backup_layout_mismatch"
    assert snapshot(tmp_path / "s") == before


def test_single_folder_nether_backup_never_replaces_the_overworld(tmp_path: Path):
    server = make_server(tmp_path / "s", "paper_legacy")
    before = snapshot(tmp_path / "s")
    folder = Path(world_manager._get_reset_backup_dir())
    folder.mkdir(parents=True)
    name = "srv_pre_restore_nether_20261201_000000.zip"
    with zipfile.ZipFile(folder / name, "w") as archive:
        archive.writestr("DIM-1/region/r.0.0.mca", b"old nether")
    world_manager.restore_dimension_backup(server, name)
    after = snapshot(tmp_path / "s")
    assert after["world_nether/DIM-1/region/r.0.0.mca"] == b"old nether"
    assert {k: v for k, v in after.items() if not k.startswith("world_nether/")} == {
        k: v for k, v in before.items() if not k.startswith("world_nether/")
    }


@pytest.mark.parametrize(
    ("params", "server_type", "code"),
    [
        ({"targets": []}, "paper", "targets_required"),
        ({}, "paper", "targets_required"),
        ({"targets": ["world:../x"]}, "paper", "options_invalid"),
        ({"targets": ["dim:a:../b"]}, "paper", "options_invalid"),
        ({"targets": ["world"]}, "paper", "options_invalid"),
        ({"announce_minutes": 61}, "paper", "options_invalid"),
        ({"backup_keep": 0}, "paper", "options_invalid"),
        ({"targets": ["nether"], "backup_enabled": False}, "paper", "backup_ack_required"),
        ({"mode": "recreate", "seed_mode": "fixed"}, "paper", "seed_invalid"),
        ({"targets": ["nether"]}, "bedrock", "bedrock_targets_unsupported"),
        ({"mode": "recreate", "keep_player_data": True}, "bedrock", "bedrock_player_data_unsupported"),
        ({}, "velocity", "unsupported_server_type"),
    ],
)
def test_option_validation(params: dict, server_type: str, code: str):
    with pytest.raises(WorldResetError) as caught:
        parse_options(params, server_type)
    assert caught.value.code == code


def test_option_defaults_are_the_safest():
    options = parse_options({"targets": ["nether"]}, "paper")
    assert (options.mode, options.backup_enabled, options.on_start_failure) == ("terrain", True, "block")
    assert parse_options({}, "bedrock").targets == ["overworld"]
