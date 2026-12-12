from __future__ import annotations

import os
import subprocess
from pathlib import Path
from unittest.mock import Mock, call

import pytest

from tools import check_live_ui_runtime


def node_item(item_id: int, name: str) -> dict:
    return {
        "id": item_id,
        "type": "PipeWire:Interface:Node",
        "info": {"props": {"node.name": name, "object.serial": str(item_id + 1000)}},
    }


def link_item(item_id: int, output_node: int, input_node: int, state: str) -> dict:
    return {
        "id": item_id,
        "type": "PipeWire:Interface:Link",
        "info": {
            "state": state,
            "props": {
                "link.output.node": str(output_node),
                "link.input.node": str(input_node),
            },
        },
    }


def test_live_ui_runtime_recognizes_active_processing_path(monkeypatch) -> None:
    monkeypatch.setattr(
        check_live_ui_runtime,
        "read_pw_dump",
        lambda: [
            node_item(10, check_live_ui_runtime.VIRTUAL_SINK_NAME),
            node_item(20, check_live_ui_runtime.FILTER_OUTPUT_NAME),
            node_item(30, "ci_null_sink"),
            node_item(40, "browser"),
            link_item(90, 40, 10, "active"),
            link_item(91, 20, 30, "active"),
        ],
    )

    assert check_live_ui_runtime.processing_path_has_active_links() is True


def test_live_ui_runtime_rejects_inactive_processing_path(monkeypatch) -> None:
    monkeypatch.setattr(
        check_live_ui_runtime,
        "read_pw_dump",
        lambda: [
            node_item(10, check_live_ui_runtime.VIRTUAL_SINK_NAME),
            node_item(20, check_live_ui_runtime.FILTER_OUTPUT_NAME),
            node_item(30, "ci_null_sink"),
            node_item(40, "browser"),
            link_item(90, 40, 10, "active"),
            link_item(91, 20, 30, "paused"),
        ],
    )

    assert check_live_ui_runtime.processing_path_has_active_links() is False


def test_live_ui_runtime_can_skip_static_sink_config(tmp_path) -> None:
    check_live_ui_runtime.write_pipewire_config(tmp_path, include_static_sinks=False)

    assert not (tmp_path / "pipewire" / "pipewire.conf.d" / "10-mini-eq-live-ui-null-sinks.conf").exists()


def test_hidden_startup_waits_for_actual_state_before_and_after_output_appears(monkeypatch, tmp_path) -> None:
    probe = Mock(
        side_effect=[
            RuntimeError("service not yet registered"),
            {"running": False, "routed": False, "window_visible": False},
            {"routed": True, "window_visible": True, "output_sink": check_live_ui_runtime.PRIMARY_SINK_NAME},
            {"routed": True, "window_visible": False, "output_sink": check_live_ui_runtime.ALT_SINK_NAME},
            {"routed": True, "window_visible": False, "output_sink": check_live_ui_runtime.PRIMARY_SINK_NAME},
        ]
    )
    monkeypatch.setattr(check_live_ui_runtime, "control_state", probe)
    monkeypatch.setattr(check_live_ui_runtime.time, "sleep", lambda _seconds: None)
    app = Mock()
    app.poll.return_value = None
    check_live_ui_runtime.wait_for_hidden_startup(app, tmp_path / "log", 1, routed=False)
    assert probe.call_count == 2
    check_live_ui_runtime.wait_for_hidden_startup(app, tmp_path / "log", 1, routed=True)
    assert probe.call_count == 5


def test_hidden_startup_reports_exit_instead_of_waiting_for_dbus(monkeypatch, tmp_path) -> None:
    app = Mock(returncode=1)
    app.poll.return_value = 1
    log = tmp_path / "log"
    log.write_text("startup failed", encoding="utf-8")
    probe = Mock()
    monkeypatch.setattr(check_live_ui_runtime, "control_state", probe)
    with pytest.raises(AssertionError, match="startup failed"):
        check_live_ui_runtime.wait_for_hidden_startup(app, log, 1, routed=True)
    probe.assert_not_called()


def test_private_audio_waits_for_pipewire_and_isolates_wireplumber(monkeypatch, tmp_path) -> None:
    events = []
    probes = iter([1, 0])

    def launch(command, **_kwargs):
        if command[0] == "wireplumber":
            wp_config_home = Path(_kwargs["env"]["XDG_CONFIG_HOME"])
            config = (wp_config_home / "wireplumber/wireplumber.conf.d/90-mini-eq-private.conf").read_text()
            for group in ("audio", "bluetooth", "video-capture"):
                assert f"hardware.{group} = disabled" in config
        events.append(command[0])
        return command[0]

    def probe(command, **kwargs):
        events.append(command[0])
        assert kwargs["timeout"] > 0
        return subprocess.CompletedProcess(command, next(probes))

    monkeypatch.setattr(os, "environ", {"PIPEWIRE_RUNTIME_DIR": "/host", "PIPEWIRE_REMOTE": "other"})
    monkeypatch.setattr(subprocess, "Popen", launch)
    monkeypatch.setattr(subprocess, "run", probe)
    monkeypatch.setattr(Path, "is_socket", lambda path: path == tmp_path / "runtime/pipewire-0")
    monkeypatch.setattr(check_live_ui_runtime.time, "sleep", lambda _seconds: None)

    assert check_live_ui_runtime.start_pipewire_processes(tmp_path, 1) == ("pipewire", "wireplumber")
    assert events == ["pipewire", "pw-dump", "pw-dump", "wireplumber"]
    assert os.environ["PIPEWIRE_RUNTIME_DIR"] == str(tmp_path / "runtime")
    assert "PIPEWIRE_REMOTE" not in os.environ
    assert os.environ["XDG_STATE_HOME"] == str(tmp_path / "state")


def test_pipewire_timeout_stops_server_without_starting_wireplumber(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(os, "environ", {})
    launch = Mock()
    monkeypatch.setattr(subprocess, "Popen", launch)
    terminate = Mock()
    monkeypatch.setattr(check_live_ui_runtime, "terminate_process", terminate)

    with pytest.raises(RuntimeError, match="private PipeWire server"):
        check_live_ui_runtime.start_pipewire_processes(tmp_path, 0)

    assert launch.call_count == 1
    assert terminate.call_args == call(launch.return_value, "PipeWire")


def test_nested_shell_stops_when_wayland_startup_fails(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(check_live_ui_runtime, "require_tool", lambda name: name)
    launch = Mock()
    monkeypatch.setattr(subprocess, "Popen", launch)
    monkeypatch.setattr(check_live_ui_runtime, "wait_for_wayland_socket", Mock(side_effect=RuntimeError("timeout")))
    terminate = Mock()
    monkeypatch.setattr(check_live_ui_runtime, "terminate_process", terminate)

    with pytest.raises(RuntimeError, match="timeout"):
        check_live_ui_runtime.start_nested_shell(tmp_path, "socket", tmp_path / "shell.log")
    assert terminate.call_args == call(launch.return_value, "nested GNOME Shell")


def test_live_ui_runtime_dynamic_sink_properties_create_null_audio_sink() -> None:
    properties = check_live_ui_runtime.dynamic_sink_properties("ci_null_sink", "CI Null Sink")

    assert "factory.name = support.null-audio-sink" in properties
    assert 'node.name = "ci_null_sink"' in properties
    assert 'node.description = "CI Null Sink"' in properties
    assert 'media.class = "Audio/Sink"' in properties
