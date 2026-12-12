from __future__ import annotations

import io
import json
import subprocess

import pytest

from tools import check_dependency_updates as updates


def git_module(name: str, pin: str) -> str:
    return f"""  - name: {name}
    sources:
      - type: git
        url: https://example.invalid/{name}.git
        tag: "{pin}"
"""


def tags(*versions: str) -> str:
    return "".join(f"abc\trefs/tags/{tag}\n" for tag in versions)


def mock_pypi(monkeypatch, project, releases):
    def fetch(url, *, timeout):
        assert url == f"https://pypi.org/pypi/{project}/json"
        assert timeout > 0
        return io.StringIO(json.dumps({"releases": releases}))

    monkeypatch.setattr(updates.urllib.request, "urlopen", fetch)


def test_pipewire_shows_latest_stable_and_patch_on_pinned_line(monkeypatch):
    def run(args, *, timeout, **kwargs):
        assert args == (
            "git",
            "ls-remote",
            "--tags",
            "--refs",
            "https://example.invalid/pipewire-filter-chain-module.git",
        )
        assert timeout > 0
        stdout = tags("1.6.9", "1.6.10", "1.8.0", "1.9.4", "1.10.0-rc1", "1.10.0^{}")
        return subprocess.CompletedProcess(args, 0, stdout)

    monkeypatch.setattr(updates.subprocess, "run", run)
    manifest = git_module("other", "2.0.0") + git_module("pipewire-filter-chain-module", "1.6.9")
    report = updates.git_report(manifest, "pipewire-filter-chain-module")
    assert "UPDATE" in report
    assert "pinned 1.6.9, latest 1.8.0, latest on 1.6.x 1.6.10" in report


def test_pipewire_gobject_requires_both_git_and_non_yanked_pypi_release(monkeypatch):
    monkeypatch.setattr(updates, "output", lambda *args: tags("0.3.2", "0.3.3", "0.3.4", "0.3.5"))
    mock_pypi(
        monkeypatch,
        "pipewire-gobject",
        {
            "0.3.3": [{"filename": "source.tar.gz", "yanked": False}],
            "0.3.4": [{"filename": "source.tar.gz", "yanked": True}],
            "0.3.6": [{"filename": "source.tar.gz", "yanked": False}],
        },
    )
    report = updates.git_report(git_module("pipewire-gobject", "0.3.2"), "pipewire-gobject")
    assert "latest 0.3.3 (Git 0.3.5, PyPI 0.3.6)" in report


def wheel(release, arch, abi="cp313-cp313", platform="manylinux_2_28", yanked=False):
    return {"filename": f"numpy-{release}-{abi}-{platform}_{arch}.whl", "yanked": yanked}


NUMPY = """    build-commands:
      - pip3 install "numpy==2.1.1"
    sources:
      - type: file
        url: https://example.invalid/numpy-2.1.1-cp313-cp313-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl
      - type: file
        url: https://example.invalid/numpy-2.1.1-cp313-cp313-manylinux_2_27_aarch64.manylinux_2_28_aarch64.whl
"""


def test_numpy_checks_exact_pinned_abi_and_both_arches_for_each_stable_release(monkeypatch):
    releases = {
        "2.1.2": [wheel("2.1.2", "aarch64")],
        "2.1.3": [wheel("2.1.3", "aarch64", yanked=True)],
        "2.1.4": [wheel("2.1.4", "aarch64", abi="cp313-cp313t")],
        "2.1.5": [wheel("2.1.5", "aarch64", abi="cp314-cp314")],
        "2.1.6": [wheel("2.1.6", "aarch64", platform="musllinux_1_2")],
        "2.1.7": [],
        "2.2.0rc1": [wheel("2.2.0rc1", "aarch64")],
    }
    for release, artifacts in releases.items():
        artifacts.append(wheel(release, "x86_64"))
    mock_pypi(monkeypatch, "numpy", releases)
    assert "pinned 2.1.1, latest 2.1.2 (cp313-cp313" in updates.numpy_report(NUMPY)


def test_numpy_rejects_mismatched_pin_before_querying_pypi(monkeypatch):
    monkeypatch.setattr(updates, "pypi_files", lambda project: pytest.fail("unexpected PyPI request"))
    with pytest.raises(ValueError, match="pinned NumPy"):
        updates.numpy_report(NUMPY.replace("numpy==2.1.1", "numpy==2.1.2"))


def test_numpy_reports_invalid_pypi_filenames(monkeypatch):
    mock_pypi(monkeypatch, "numpy", {"2.1.3": [{"filename": None, "yanked": False}]})
    with pytest.raises(ValueError, match="invalid PyPI filename"):
        updates.numpy_report(NUMPY)


@pytest.mark.parametrize("scope", ["--user", "--system"])
def test_gnome_uses_one_explicit_flathub_installation_and_requires_both_ids_on_both_arches(monkeypatch, scope):
    rows = [
        f"org.gnome.{app}\t{arch}\t{branch}"
        for app in ("Sdk", "Platform")
        for arch in ("aarch64", "x86_64")
        for branch in ("50", "51", "52beta")
    ]
    rows.remove("org.gnome.Sdk\taarch64\t51")

    def output(*args):
        if args[:2] == ("flatpak", "remotes"):
            assert args[3] == "--columns=name"
            if args[2] == "--user" and scope == "--system":
                return "flathub-beta\n"
            return "flathub\nflathub-beta\n"
        assert args == (
            "flatpak",
            "remote-ls",
            scope,
            "--runtime",
            "--arch=*",
            "--columns=application,arch,branch",
            "flathub",
        )
        return "\n".join(rows)

    monkeypatch.setattr(updates, "output", output)
    manifest = 'runtime: org.gnome.Platform\nruntime-version: "50"\nsdk: org.gnome.Sdk\n'
    assert "CURRENT  pinned 50, latest 50" in updates.gnome_report(manifest)


def test_cli_updates_are_advisory_and_unavailable_checks_do_not_stop_the_rest(monkeypatch, tmp_path, capsys):
    manifest = 'runtime: org.gnome.Platform\nruntime-version: "50"\nsdk: org.gnome.Sdk\n'
    for name in ("pipewire-filter-chain-module", "pipewire-gobject", "libebur128"):
        manifest += git_module(name, "v1.2.3")
    (tmp_path / "io.github.bhack.mini-eq.yaml").write_text(manifest, encoding="utf-8")
    (tmp_path / "python3-dependencies.yaml").write_text(NUMPY, encoding="utf-8")
    monkeypatch.setattr(updates, "ROOT", tmp_path)
    monkeypatch.setattr(updates, "output", lambda *args: tags("v1.2.4") if args[0] == "git" else "")
    monkeypatch.setattr(updates, "pypi_files", lambda project: {(1, 2, 4): ["source.tar.gz"]})
    assert updates.main([]) == 1
    report = capsys.readouterr().out
    assert "libebur128: UPDATE  pinned 1.2.3, latest 1.2.4" in report
    assert "NumPy: UNAVAILABLE" in report
    assert "GNOME Platform and SDK: UNAVAILABLE  no enabled flathub remote" in report
    monkeypatch.setattr(updates, "gnome_report", lambda text: "CURRENT")
    monkeypatch.setattr(updates, "numpy_report", lambda text: "CURRENT")
    assert updates.main([]) == 0


def test_checkout_manifests_reach_each_lookup_and_report_network_failures(monkeypatch, capsys):
    def run(args, *, timeout, **kwargs):
        if args[0] == "flatpak":
            raise FileNotFoundError("missing flatpak")
        if args[-1].endswith("/pipewire.git"):
            raise subprocess.TimeoutExpired(args, timeout)
        if args[-1].endswith("/libebur128.git"):
            return subprocess.CompletedProcess(args, 1, stderr="no connection")
        return subprocess.CompletedProcess(args, 0, stdout=tags("0.3.2"))

    def fetch(url, *, timeout):
        if url.endswith("/numpy/json"):
            return io.StringIO("{}")
        raise OSError("PyPI offline")

    monkeypatch.setattr(updates.subprocess, "run", run)
    monkeypatch.setattr(updates.urllib.request, "urlopen", fetch)
    assert updates.main([]) == 1
    report = capsys.readouterr().out
    assert "PipeWire: UNAVAILABLE" in report and "timed out" in report
    assert "pipewire-gobject: UNAVAILABLE  PyPI offline" in report
    assert "libebur128: UNAVAILABLE  no connection" in report
    assert "NumPy: UNAVAILABLE  missing PyPI release metadata" in report
    assert "GNOME Platform and SDK: UNAVAILABLE  missing flatpak" in report
