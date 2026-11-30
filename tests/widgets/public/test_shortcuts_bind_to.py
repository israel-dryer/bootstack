"""`Shortcuts.bind_to(app)` binds on a public window (#572)."""
from __future__ import annotations

import pytest

from bootstack.shortcuts import get_shortcuts

pytestmark = pytest.mark.gui


def test_bind_to_and_unbind_from_a_public_app(app):
    shortcuts = get_shortcuts()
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
