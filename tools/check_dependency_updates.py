#!/usr/bin/env python3
"""Compare Mini EQ's Flatpak pins with published stable releases, without changing them."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import urllib.request
from http.client import HTTPException
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHES = {"aarch64", "x86_64"}
TIMEOUT = 30
Version = tuple[int, ...]


def version(tag: str) -> Version:
    return tuple(map(int, tag.removeprefix("v").split(".")))


def display(value: Version) -> str:
    return ".".join(map(str, value))


def compare(pin: Version, releases: set[Version]) -> str:
    if not releases:
        raise ValueError("no matching stable releases found")
    latest = max(releases)
    status = "UPDATE" if latest > pin else "CURRENT" if latest == pin else "REVIEW"
    return f"{status}  pinned {display(pin)}, latest {display(latest)}"


def output(*args: str) -> str:
    result = subprocess.run(
        args, capture_output=True, text=True, timeout=TIMEOUT, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    )
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"{args[0]} exited with {result.returncode}")
    return result.stdout


def pypi_files(project: str) -> dict[Version, list[str]]:
    with urllib.request.urlopen(f"https://pypi.org/pypi/{project}/json", timeout=TIMEOUT) as response:
        payload = json.load(response)
    if not isinstance(payload, dict) or not isinstance(payload.get("releases"), dict):
        raise ValueError("missing PyPI release metadata")
    files = {}
    for tag, artifacts in payload["releases"].items():
        if re.fullmatch(r"\d+\.\d+\.\d+", tag):
            try:
                names = [item["filename"] for item in artifacts if not item["yanked"]]
            except (KeyError, TypeError) as exc:
                raise ValueError(f"invalid PyPI file metadata for {project} {tag}") from exc
            if not all(isinstance(name, str) and name for name in names):
                raise ValueError(f"invalid PyPI filename for {project} {tag}")
            if names:
                files[version(tag)] = names
    if not files:
        raise ValueError(f"no stable {project} releases on PyPI")
    return files


def field(text: str, key: str) -> str:
    # Read simple scalars in the checked-in manifest layout.
    match = re.search(rf"^ *{re.escape(key)}: +([^\s#]+)", text, re.MULTILINE)
    if not match:
        raise ValueError(f"missing manifest field {key}")
    return match[1].strip("\"'")


def git_report(manifest: str, module: str) -> str:
    _, found, rest = manifest.partition(f"  - name: {module}\n")
    if not found:
        raise ValueError(f"missing module {module}")
    block = rest.partition("\n  - ")[0]
    pin = version(field(block, "tag"))
    url = field(block, "url")
    if not url.startswith("https://"):
        raise ValueError("expected an HTTPS Git URL")
    tags = output("git", "ls-remote", "--tags", "--refs", url)
    releases = {version(tag) for tag in re.findall(r"\srefs/tags/v?(\d+\.\d+\.\d+)$", tags, re.MULTILINE)}
    if not releases:
        raise ValueError("no stable Git tags found")
    detail = ""
    if module == "pipewire-filter-chain-module":
        releases = {v for v in releases if v[1] % 2 == 0}
        line = [v for v in releases if v[:2] == pin[:2]]
        detail = f", latest on {display(pin[:2])}.x {display(max(line)) if line else 'unavailable'}"
    elif module == "pipewire-gobject":
        published = set(pypi_files(module))
        detail = f" (Git {display(max(releases))}, PyPI {display(max(published))})"
        releases &= published
        if not releases:
            raise ValueError(f"no stable release on both Git and PyPI{detail}")
    return compare(pin, releases) + detail


def wheel_arches(names: list[str], release: Version, abi: str) -> set[str]:
    prefix = f"numpy-{display(release)}-{abi}-"
    arches = set()
    for name in names:
        if name.startswith(prefix) and name.endswith(".whl"):
            for platform in name[len(prefix) : -4].split("."):
                match = re.fullmatch(r"manylinux(?:\d+|_\d+_\d+)_(x86_64|aarch64)", platform)
                if match:
                    arches.add(match[1])
    return arches


def numpy_report(manifest: str) -> str:
    match = re.search(r"numpy==(\d+\.\d+\.\d+)", manifest)
    if not match:
        raise ValueError("missing NumPy version pin")
    pin = version(match[1])
    wheels = re.findall(r"^ *url: +.*/(numpy-[^\s]+\.whl)", manifest, re.MULTILINE)
    abis = {m[1] for name in wheels if (m := re.match(r"numpy-[\d.]+-(cp\d+-cp\d+t?)-", name))}
    if len(abis) != 1:
        raise ValueError("expected a single NumPy wheel ABI")
    abi = abis.pop()
    if wheel_arches(wheels, pin, abi) != ARCHES:
        raise ValueError("expected pinned NumPy manylinux wheels for x86_64 and aarch64")
    releases = {v for v, names in pypi_files("numpy").items() if wheel_arches(names, v, abi) == ARCHES}
    if not releases:
        raise ValueError(f"no stable {abi} manylinux wheels for both x86_64 and aarch64 on PyPI")
    return f"{compare(pin, releases)} ({abi}, manylinux x86_64 and aarch64)"


def flathub_scope() -> str:
    # An unqualified remote-ls is ambiguous when both installations have Flathub.
    for scope in ("--user", "--system"):
        if "flathub" in output("flatpak", "remotes", scope, "--columns=name").splitlines():
            return scope
    raise ValueError("no enabled flathub remote in the user or system installation")


def gnome_report(manifest: str) -> str:
    pin = version(field(manifest, "runtime-version"))
    refs = {(field(manifest, key), arch): set() for key in ("runtime", "sdk") for arch in ARCHES}
    rows = output(
        "flatpak", "remote-ls", flathub_scope(), "--runtime", "--arch=*", "--columns=application,arch,branch", "flathub"
    )
    for row in rows.splitlines():
        match row.split():
            case [app, arch, branch] if (app, arch) in refs and branch.isdigit():
                refs[app, arch].add(version(branch))
    return compare(pin, set.intersection(*refs.values())) + " (Flathub x86_64 and aarch64)"


def main(argv: list[str] | None = None) -> int:
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    manifest = ROOT / "io.github.bhack.mini-eq.yaml"
    checks = (
        ("PipeWire", manifest, lambda text: git_report(text, "pipewire-filter-chain-module")),
        ("pipewire-gobject", manifest, lambda text: git_report(text, "pipewire-gobject")),
        ("libebur128", manifest, lambda text: git_report(text, "libebur128")),
        ("NumPy", ROOT / "python3-dependencies.yaml", numpy_report),
        ("GNOME Platform and SDK", manifest, gnome_report),
    )
    status = 0
    for name, path, check in checks:
        try:
            report = check(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, HTTPException, subprocess.TimeoutExpired) as exc:
            report = f"UNAVAILABLE  {exc}"
            status = 1
        print(f"{name}: {report}", flush=True)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
