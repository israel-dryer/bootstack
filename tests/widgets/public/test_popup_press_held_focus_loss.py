"""A popup survives a focus loss that arrives while a press on it is held (#594).

Under a modal dialog's grab on X11, pressing a popup row takes focus from the
whole app until the release, so a focus-loss dismissal closed the popup before
the click could pick anything. Each test holds a press inside an open popup,
delivers the focus loss the window system sends, and checks that the popup is
still open. Released inside, it stays open; released elsewhere, it closes.
"""

from __future__ import annotations

import time
import tkinter

import pytest

import bootstack as bs


def _poll(root, condition, timeout=3.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        root.update()
        if condition():
            return True
        time.sleep(0.02)
    return False


def _open_select(searchable):
    select = bs.Select(["Apple", "Banana", "Cherry"], searchable=searchable)
    internal = select._internal
    internal._show_selection_options()
    popup = lambda: internal._popup_frame.winfo_toplevel() if internal._popup_frame else None
    # The searchable list keeps focus in the entry, so the entry carries the
    # focus-loss binding; otherwise the popup itself does.
    focus_owner = (lambda: internal.entry_widget) if searchable else popup
    close = lambda: internal._popup_open and internal._close_popup(popup(), internal._popup_state)
    return popup, focus_owner, lambda: internal._popup_open, close


def _open_menu():
    menu = bs.MenuButton("Menu")
    menu.add_item("Open")
    menu.add_item("Save")
    menu.show_menu()
    top = menu._internal._context_menu._impl._toplevel
    return (lambda: top), (lambda: top), (lambda: bool(top.winfo_viewable())), menu._internal._context_menu._impl.hide


CASES = {
    "select": lambda: _open_select(False),
    "select-searchable": lambda: _open_select(True),
    "menu": _open_menu,
}


def _skip_native_menu(root, case):
    if case == "menu" and root.tk.call("tk", "windowingsystem") == "aqua":
        pytest.skip("menus are native on macOS")


def _take_focus(root):
    # A popup closes when the app holds no focus, and on X11 destroying a
    # focused popup leaves the app without any; start from a focused app.
    root.focus_force()
    assert _poll(root, lambda: root.focus_get() is not None), "the app never took focus"


def _lose_focus(monkeypatch, focus_owner):
    # What X11 reports mid-press under a modal grab: the app holds no focus.
    monkeypatch.setattr(tkinter.Misc, "focus_get", lambda self: None)
    focus_owner().event_generate("<FocusOut>")


@pytest.mark.parametrize("release", ["inside", "outside"])
@pytest.mark.parametrize("case", list(CASES))
def test_focus_loss_during_a_held_press_waits_for_the_release(shown_app, monkeypatch, case, release):
    root = shown_app._tk_root
    _skip_native_menu(root, case)
    _take_focus(root)
    popup, focus_owner, is_open, close = CASES[case]()
    try:
        assert _poll(root, lambda: is_open() and popup() is not None and popup().winfo_viewable())

        top = popup()
        top.event_generate("<ButtonPress-1>", x=5, y=5)
        _lose_focus(monkeypatch, focus_owner)
        root.update()
        root.update()
        assert is_open(), "the popup closed while the press was still held"

        if release == "inside":
            # A click on the popup that picks nothing (padding, scrollbar) keeps it.
            top.event_generate("<ButtonRelease-1>", x=5, y=5)
            root.update()
            root.update()
            assert is_open(), "a release inside the popup closed it"
        else:
            top.event_generate("<ButtonRelease-1>", x=-50, y=-50)
            assert _poll(root, lambda: not is_open()), "the deferred dismissal never ran"
    finally:
        monkeypatch.undo()
        close()
        root.update()


def test_menu_hidden_mid_press_does_not_defer_later_focus_loss(shown_app, monkeypatch):
    root = shown_app._tk_root
    _skip_native_menu(root, "menu")
    _take_focus(root)
    popup, focus_owner, is_open, close = _open_menu()
    try:
        assert _poll(root, is_open)
        menu = popup()
        menu.event_generate("<ButtonPress-1>", x=5, y=5)
        # Hidden with the button still down: its release never reaches the menu.
        menu.withdraw()
        assert _poll(root, lambda: not is_open())
        menu.deiconify()
        assert _poll(root, is_open)

        _lose_focus(monkeypatch, focus_owner)
        assert _poll(root, lambda: not is_open()), "a stale press held the menu open"
    finally:
        monkeypatch.undo()
        close()
        root.update()
