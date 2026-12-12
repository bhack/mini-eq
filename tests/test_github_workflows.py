from __future__ import annotations

import os
import re
import subprocess
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def workflow_text(path: str) -> str:
    return (ROOT / ".github/workflows" / path).read_text(encoding="utf-8")


def pipewire_gobject_requirement() -> str:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    for dependency in pyproject["project"]["dependencies"]:
        if dependency.lower().startswith("pipewire-gobject"):
            return dependency
    raise AssertionError("pyproject.toml does not declare pipewire-gobject")


def pipewire_gobject_floor_version() -> str:
    match = re.search(r">=\s*([0-9]+\.[0-9]+\.[0-9]+)", pipewire_gobject_requirement())
    if match is None:
        raise AssertionError("pipewire-gobject dependency does not have a minimum version")
    return match.group(1)


def test_workflow_expressions_use_bracket_access_for_hyphenated_needs() -> None:
    offenders: list[str] = []
    pattern = re.compile(r"needs\.[A-Za-z0-9_]*-[A-Za-z0-9_-]*")

    for workflow in (ROOT / ".github/workflows").glob("*.yml"):
        for line_number, line in enumerate(workflow.read_text(encoding="utf-8").splitlines(), start=1):
            if pattern.search(line):
                offenders.append(f"{workflow.relative_to(ROOT)}:{line_number}:{line.strip()}")

    assert offenders == []


def test_release_workflow_blocks_publish_on_runtime_gate() -> None:
    release_yml = workflow_text("release.yml")

    assert "tools/release_runtime_gate.py" in release_yml
    assert "flatpak-runtime-smoke:" in release_yml
    assert "runtime-gate:" in release_yml
    assert "needs['flatpak-runtime-smoke'].result != 'success'" in release_yml
    assert "runtime-gate" in release_yml.partition("build:")[2].partition("runs-on:")[0]


def test_ci_pipewire_gobject_requirement_tracks_current_floor() -> None:
    ci_yml = workflow_text("ci.yml")
    requirement = pipewire_gobject_requirement()
    floor_version = pipewire_gobject_floor_version()

    assert f'PWG_VERSION: "{floor_version}"' in ci_yml
    assert f'PWG_REQUIREMENT: "{requirement}"' in ci_yml


def test_release_workflow_does_not_block_publish_on_native_live_ui_gate() -> None:
    release_yml = workflow_text("release.yml")

    assert "force_live_ui_runtime_smoke" not in release_yml
    assert "--scope live-ui" not in release_yml
    assert "live-ui-runtime-smoke:" not in release_yml
    assert "live-ui-gate:" not in release_yml
    assert "tools/run_live_ui_runtime_smoke_ci.sh" not in release_yml


def test_release_workflow_blocks_publish_on_release_preflight() -> None:
    release_yml = workflow_text("release.yml")

    assert "preflight:" in release_yml
    assert "tools/run_release_preflight_container.sh" in release_yml
    assert "preflight" in release_yml.partition("build:")[2].partition("runs-on:")[0]


def test_ci_scope_treats_release_workflow_and_release_gate_tools_as_tested_changes() -> None:
    ci_yml = workflow_text("ci.yml")
    release_gates_py = (ROOT / "tools/release_gates.py").read_text(encoding="utf-8")

    assert "tools/ci_scope.py" in ci_yml
    assert "github.base_ref" in ci_yml
    assert "fallback_scopes true" in ci_yml
    assert ".github/workflows/*.yml" in release_gates_py
    assert "tools/check_autoeq_live.py" in release_gates_py
    assert "tools/release_gates.py" in release_gates_py
    assert "tools/release_runtime_gate.py" in release_gates_py
    assert "tools/check_headless_pipewire_runtime.py" in release_gates_py
    assert "tools/run_headless_pipewire_runtime_smoke_ci.sh" in release_gates_py
    assert "live_ui_runtime_smoke" in ci_yml
    assert "tools/run_live_ui_runtime_smoke_ci.sh" in release_gates_py


def test_autoeq_live_workflow_is_scheduled_and_manual_only() -> None:
    workflow = workflow_text("autoeq-live.yml")

    assert "workflow_dispatch:" in workflow
    assert "schedule:" in workflow
    assert "cron:" in workflow
    assert "pull_request:" not in workflow
    assert "push:" not in workflow
    assert "tools/check_autoeq_live.py" in workflow


def test_headless_pipewire_runtime_smoke_is_optional_ci_gate_without_nested_gnome() -> None:
    ci_yml = workflow_text("ci.yml")
    job = ci_yml.partition("headless-pipewire-runtime-smoke:")[2].partition("live-ui-runtime-smoke:")[0]
    script = (ROOT / "tools/run_headless_pipewire_runtime_smoke_ci.sh").read_text(encoding="utf-8")

    assert "headless_pipewire_runtime_smoke" in ci_yml
    assert "tools/run_headless_pipewire_runtime_smoke_ci.sh" in job
    assert "gnome-shell" not in job
    assert "python3-pyatspi" not in job
    assert 'timeout="${MINI_EQ_HEADLESS_PIPEWIRE_TIMEOUT:-90}"' in script
    assert 'audio_duration="${MINI_EQ_HEADLESS_PIPEWIRE_AUDIO_DURATION:-180}"' in script
    assert 'idle_gap="${MINI_EQ_HEADLESS_PIPEWIRE_IDLE_GAP:-8}"' in script


def test_live_ui_runtime_smoke_uses_host_gir_build_environment() -> None:
    ci_yml = workflow_text("ci.yml")
    script = (ROOT / "tools/run_live_ui_runtime_smoke_ci.sh").read_text(encoding="utf-8")

    assert "patchelf" in ci_yml
    assert "pipewire-gobject" in script
    assert "--no-build-isolation" in script
    assert "pip install -e ." in script
    assert ".[dev]" not in script


def test_flatpak_runtime_smoke_tolerates_pipewire_startup_race() -> None:
    script = (ROOT / "tools/run_flatpak_runtime_smoke_ci.sh").read_text(encoding="utf-8")

    assert "{ pw-dump 2>/dev/null || true; }" in script
    assert "first(.[] | select(" in script
    assert "| head -n 1" not in script
    assert 'idle_gap="${MINI_EQ_FLATPAK_SMOKE_IDLE_GAP:-8}"' in script


@pytest.mark.parametrize("sink_ready", [True, False])
def test_flatpak_smoke_waits_for_sink_before_starting_wireplumber(tmp_path: Path, sink_ready: bool) -> None:
    def stub(command: str, body: str) -> None:
        path = tmp_path / command
        path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
        path.chmod(0o700)

    stub("dbus-run-session", 'shift; exec "$@"')
    stub("flatpak", 'test "$1" = info')
    for tool in ("pw-cat", "pw-metadata"):
        stub(tool, "exit 0")
    stub("seq", "echo 1 2 3 4")
    stub("pipewire", "echo $$ > pipewire.pid; exec sleep 5")
    # Fail the first probe. Later probes may expose a sink ID through the stubbed jq.
    stub(
        "pw-dump",
        'test "$PIPEWIRE_RUNTIME_DIR" = "$XDG_RUNTIME_DIR" && test -z "$PIPEWIRE_REMOTE" || exit 1\n'
        'if [ ! -f probed ]; then touch probed; exit 1; fi\n[ "$READY" = 1 ] && touch ready && echo 23',
    )
    stub("jq", "cat")
    stub(
        "wireplumber",
        'echo $$ >> wireplumber.pid; test -f ready && test "$XDG_STATE_HOME" = "$MINI_EQ_CONFIG_HOME/state" || exit 1\n'
        'test -f "$XDG_CONFIG_HOME/wireplumber/wireplumber.conf.d/90-mini-eq-private.conf" || exit 1\n'
        "touch connected; exec sleep 5",
    )
    stub("wpctl", 'test -f connected && test "$*" = "set-default 23"')
    stub("python3", "touch smoke")

    result = subprocess.run(
        ["bash", ROOT / "tools/run_flatpak_runtime_smoke_ci.sh"],
        cwd=tmp_path,
        env={
            "PATH": f"{tmp_path}:{os.defpath}",
            "MINI_EQ_RUNTIME_DIR": str(tmp_path / "runtime"),
            "MINI_EQ_CONFIG_HOME": str(tmp_path / "config"),
            "MINI_EQ_FLATPAK_BUILD": "0",
            "PIPEWIRE_RUNTIME_DIR": "/host",
            "PIPEWIRE_REMOTE": "other",
            "READY": str(int(sink_ready)),
        },
        capture_output=True,
        text=True,
        timeout=5,
    )

    assert result.returncode == (0 if sink_ready else 1), result.stdout + result.stderr
    if not sink_ready:
        assert "timed out waiting for PipeWire" in result.stderr
    assert (tmp_path / "smoke").exists() is sink_ready
    assert (tmp_path / "pipewire.pid").exists()
    assert (tmp_path / "wireplumber.pid").exists() is sink_ready
    for pid_file in tmp_path.glob("*.pid"):
        with pytest.raises(ProcessLookupError):
            os.kill(int(pid_file.read_text()), 0)
