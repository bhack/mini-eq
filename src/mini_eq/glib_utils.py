from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from gi.repository import GLib


@contextmanager
def owned_main_context() -> Iterator[None]:
    # Outside a running main loop, GLib can dispatch a registry update on the
    # PipeWire thread while the controller is reading the same list of nodes.
    context = GLib.MainContext.default()
    if not context.acquire():
        raise RuntimeError("The GLib main context is owned by another thread")
    try:
        yield
    finally:
        context.release()


def destroy_glib_source(source_id: int) -> None:
    source = GLib.MainContext.default().find_source_by_id(source_id)
    if source is not None:
        source.destroy()
