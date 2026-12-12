from __future__ import annotations

import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest
from packaging.requirements import Requirement

from tests._mini_eq_imports import import_mini_eq_module
from tools import check_pipewire_gobject

deps = import_mini_eq_module("deps")


def test_dependency_exit_code_fails_only_required_missing_checks() -> None:
    checks = [
        deps.DependencyCheck("required ok", "ok", True, "ready"),
        deps.DependencyCheck("optional missing", "missing", False, "not installed"),
    ]

    assert deps.dependency_exit_code(checks) == 0

    checks.append(deps.DependencyCheck("required missing", "missing", True, "not installed"))

    assert deps.dependency_exit_code(checks) == 1


def test_dependency_report_includes_hints_for_failed_checks() -> None:
    report = deps.format_dependency_report(
        [
            deps.DependencyCheck("required missing", "missing", True, "not installed", "install required package"),
            deps.DependencyCheck("optional ok", "ok", False, "ready"),
        ]
    )

    assert "[MISSING] required missing: not installed" in report
    assert "install hint: install required package" in report
    assert "[OK] optional ok: ready" in report
    assert "One or more required dependencies are missing" in report


def test_first_available_gi_repository_accepts_later_version(monkeypatch) -> None:
    def fake_check(namespace: str, version: str, label: str, required: bool, hint: str) -> deps.DependencyCheck:
        if version == "1.0":
            return deps.DependencyCheck(label, "ok", required, f"GI namespace {namespace} {version}", hint)
        return deps.DependencyCheck(label, "missing", required, f"{namespace} {version} missing", hint)

    monkeypatch.setattr(deps, "check_gi_repository", fake_check)

    check = deps.check_first_available_gi_repository("Example", ("2.0", "1.0"), "Example GI namespace", True, "hint")

    assert check.ok
    assert check.detail == "GI namespace Example 1.0"


def test_first_available_gi_repository_reports_all_failures(monkeypatch) -> None:
    def fake_check(namespace: str, version: str, label: str, required: bool, hint: str) -> deps.DependencyCheck:
        return deps.DependencyCheck(label, "missing", required, f"{namespace} {version} missing", hint)

    monkeypatch.setattr(deps, "check_gi_repository", fake_check)

    check = deps.check_first_available_gi_repository("Example", ("2.0", "1.0"), "Example GI namespace", True, "hint")

    assert not check.ok
    assert "Example 2.0: Example 2.0 missing" in check.detail
    assert "Example 1.0: Example 1.0 missing" in check.detail


def test_gi_repository_attribute_requires_named_attribute(monkeypatch) -> None:
    def fake_check(namespace: str, version: str, label: str, required: bool, hint: str) -> deps.DependencyCheck:
        return deps.DependencyCheck(label, "ok", required, f"GI namespace {namespace} {version}", hint)

    monkeypatch.setattr(deps, "check_gi_repository", fake_check)
    monkeypatch.setattr(
        deps.importlib,
        "import_module",
        lambda _name: SimpleNamespace(Button=SimpleNamespace(set_can_shrink=object())),
    )

    check = deps.check_gi_repository_attribute("Gtk", "4.0", "Button.set_can_shrink", "GTK", True, "hint")

    assert check.ok
    assert check.detail == "Gtk.Button.set_can_shrink is available"


def test_gi_repository_attribute_reports_missing_attribute(monkeypatch) -> None:
    def fake_check(namespace: str, version: str, label: str, required: bool, hint: str) -> deps.DependencyCheck:
        return deps.DependencyCheck(label, "ok", required, f"GI namespace {namespace} {version}", hint)

    monkeypatch.setattr(deps, "check_gi_repository", fake_check)
    monkeypatch.setattr(deps.importlib, "import_module", lambda _name: SimpleNamespace(Button=SimpleNamespace()))

    check = deps.check_gi_repository_attribute("Gtk", "4.0", "Button.set_can_shrink", "GTK", True, "hint")

    assert not check.ok
    assert check.detail == "GI namespace lacks Gtk.Button.set_can_shrink"


def test_pipewire_gobject_minimum_matches_package_metadata() -> None:
    with (Path(__file__).resolve().parents[1] / "pyproject.toml").open("rb") as file:
        dependencies = tomllib.load(file)["project"]["dependencies"]
    pwg = next(req for req in map(Requirement, dependencies) if req.name == "pipewire-gobject")

    assert f">={deps.PWG_REQUIRED_VERSION}" in {str(spec) for spec in pwg.specifier}


@pytest.fixture
def fake_pwg(monkeypatch):
    pwg = SimpleNamespace(init=lambda: None, get_library_version=lambda: "0.3.11")
    for symbol in deps.PWG_REQUIRED_SYMBOLS:
        group, name = symbol.split(".")
        namespace = vars(pwg).setdefault(group, SimpleNamespace())
        setattr(namespace, name, lambda *_args: object())

    repository = SimpleNamespace(Pwg=pwg, GLib=SimpleNamespace(Variant=lambda *_args: object()))
    monkeypatch.setitem(sys.modules, "pipewire_gobject", SimpleNamespace())
    monkeypatch.setitem(sys.modules, "gi", SimpleNamespace(require_version=lambda *_args: None, repository=repository))
    monkeypatch.setitem(sys.modules, "gi.repository", repository)
    monkeypatch.setitem(sys.modules, "gi.repository.Pwg", pwg)
    return pwg


def test_pipewire_gobject_rejects_previous_version_even_with_all_symbols(fake_pwg, capsys) -> None:
    fake_pwg.get_library_version = lambda: "0.3.10"

    check = deps.check_pipewire_gobject()
    assert not check.ok
    assert "older than required 0.3.11" in check.detail
    assert check_pipewire_gobject.main([]) == 1
    assert check.detail in capsys.readouterr().err


@pytest.mark.parametrize("version", ["0.3.11", "0.3.12"])
def test_pipewire_gobject_accepts_compatible_versions(fake_pwg, version) -> None:
    fake_pwg.get_library_version = lambda: version

    assert deps.check_pipewire_gobject().ok
    assert check_pipewire_gobject.main([]) == 0


def test_pipewire_gobject_tool_still_checks_exact_flatpak_version(fake_pwg, capsys) -> None:
    fake_pwg.get_library_version = lambda: "0.3.12"

    assert check_pipewire_gobject.main(["--expect-version", "0.3.11"]) == 1
    assert "expected Pwg 0.3.11, got Pwg 0.3.12" in capsys.readouterr().err


@pytest.mark.parametrize("symbol", ["Core.set_pipewire_property", "Stream.get_graph_rate", "Core.load_module"])
def test_pipewire_gobject_checks_require_each_symbol(fake_pwg, symbol, capsys) -> None:
    group, name = symbol.split(".")
    delattr(getattr(fake_pwg, group), name)

    check = deps.check_pipewire_gobject()
    assert not check.ok
    assert f"Pwg.{symbol}" in check.detail
    assert check_pipewire_gobject.main([]) == 1
    assert check.detail in capsys.readouterr().err


def test_native_ebur128_check_is_optional_when_library_is_missing(monkeypatch) -> None:
    ebur128 = import_mini_eq_module("ebur128")

    monkeypatch.setattr(ebur128, "version", lambda: (_ for _ in ()).throw(RuntimeError("missing lib")))

    check = deps.check_native_ebur128()

    assert check.name == "libebur128 loudness meter"
    assert check.required is False
    assert check.status == "missing"
    assert "missing lib" in check.detail
