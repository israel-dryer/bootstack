"""`Shortcuts.bind_to(app)` binds on a public window (#572), apart from menus (#581)."""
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


def _toolbar_with_shortcut(app, pattern):
    """A toolbar menu item bound to `pattern`, its rebind flushed."""
    import bootstack as bs

    bar = bs.Toolbar(parent=app)
    with bar.add_menu("File") as file:
        file.add_action("New", shortcut=pattern, on_click=lambda: None)
    app.tk.update_idletasks()  # the menu binds its keys at idle
    return bar


def test_unbind_from_keeps_a_menus_shortcut(app, fresh_shortcuts):
    # #581: the author's unbind_from removed the menu's own key.
    seq = "<Control-Shift-F7>"
    bar = _toolbar_with_shortcut(app, "Ctrl+Shift+F7")
    try:
        assert app.tk.bind(seq) != ""
        fresh_shortcuts.bind_to(app)
        fresh_shortcuts.unbind_from(app)
        assert app.tk.bind(seq) != ""
    finally:
        bar.destroy()
    assert app.tk.bind(seq) == ""  # the destroyed toolbar released it


def test_a_menu_change_does_not_rebind_the_authors_shortcuts(app, fresh_shortcuts):
    # #581: a later menu item re-bound every registered shortcut.
    shortcut = fresh_shortcuts.register("probe_581", "Ctrl+Shift+F8", lambda: None)
    bar = _toolbar_with_shortcut(app, "Ctrl+Shift+F6")
    try:
        fresh_shortcuts.bind_to(app)
        assert app.tk.bind(shortcut.binding) != ""
        fresh_shortcuts.unbind_from(app)
        bar._internal.menu_model.groups[0].add_action("Later", on_click=lambda: None)
        app.tk.update_idletasks()
        assert bar._internal._menu_rebind_pending is None  # the rebind ran
        assert app.tk.bind(shortcut.binding) == ""
    finally:
        bar.destroy()
        fresh_shortcuts.unregister("probe_581")


def test_a_menus_shortcut_stays_off_another_bound_window(app, fresh_shortcuts):
    # #581: bind_to(other) bound the main window's menu keys there too.
    import bootstack as bs

    seq = "<Control-Shift-F5>"
    bar = _toolbar_with_shortcut(app, "Ctrl+Shift+F5")
    win = bs.Window(title="581")
    try:
        assert app.tk.bind(seq) != ""
        fresh_shortcuts.bind_to(win)
        assert win.tk.bind(seq) == ""
    finally:
        fresh_shortcuts.unbind_from(win)
        win.destroy()
        bar.destroy()
