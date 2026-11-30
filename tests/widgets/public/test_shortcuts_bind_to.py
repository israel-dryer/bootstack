"""`Shortcuts.bind_to(app)` binds on a public window (#572)."""
from __future__ import annotations

import pytest

from bootstack.shortcuts import get_shortcuts

pytestmark = pytest.mark.gui


@pytest.fixture()
def fresh_shortcuts():
    """Start from an empty service; restore the shared root's state after.

    An earlier test's toolbar menu leaves the root bound, which would make
    `register()` bind on its own and the precondition below fail.
    """
    svc = get_shortcuts()
    saved = (dict(svc._shortcuts), list(svc._bound_windows), dict(svc._bindings))
    svc._shortcuts.clear()
    svc._bound_windows.clear()
    svc._bindings.clear()
    try:
        yield svc
    finally:
        svc._shortcuts.clear()
        svc._shortcuts.update(saved[0])
        svc._bound_windows.clear()
        svc._bound_windows.update(saved[1])
        svc._bindings.clear()
        svc._bindings.update(saved[2])


def test_bind_to_and_unbind_from_a_public_app(app, fresh_shortcuts):
    shortcuts = fresh_shortcuts
    root = app.tk
    shortcut = shortcuts.register("probe_572", "Mod+Shift+F9", lambda: None)
    try:
        # Registering alone binds nothing, so the assertion below is bind_to's.
        assert root.bind(shortcut.binding) == ""
        shortcuts.bind_to(app)
        assert root.bind(shortcut.binding) != ""
        shortcuts.unbind_from(app)
        assert root.bind(shortcut.binding) == ""
    finally:
        shortcuts.unregister("probe_572")
        shortcuts.unbind_from(root)
