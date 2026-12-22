"""A locale change reaches text outside the main window's own widgets (#552, #607).

The change is announced on the main window only, while each refresh was bound on
the widget's own window, so menu rows and everything in a second window kept
the old language.
"""
from __future__ import annotations

from datetime import date

import pytest

import bootstack as bs
from bootstack.i18n import add_translations
from bootstack.widgets._impl.composites.contextmenu import _NativeContextMenu
from bootstack.widgets._impl.composites.menu import MenuModel
from bootstack.widgets._impl.composites.menu.render_native import NativeMenuBar

pytestmark = pytest.mark.gui

_EN, _DE = "Locale refresh reach", "Sprachwechsel erreicht"


@pytest.fixture
def en(app):
    add_translations("de", {_EN: _DE})
    app.locale = "en"
    app._tk_root.update()
    yield app
    app.locale = "en"
    app._tk_root.update()


def _switch(app):
    app.locale = "de"
    app._tk_root.update()


def _texts(widget):
    """Every text shown under `widget`, its pop-ups included."""
    found = []
    try:
        found.append(str(widget.cget("text")))
    except Exception:
        pass
    for child in widget.winfo_children():
        found += _texts(child)
    return found


def test_menu_items_follow_the_locale(en):
    button = bs.MenuButton("x")
    button.add_item(_EN)
    assert _EN in _texts(button._internal), "precondition: the row was built"

    _switch(en)

    assert _DE in _texts(button._internal)


def test_a_second_window_follows_the_locale(en):
    window = bs.Window(title=_EN)
    with window:
        label = bs.Label(_EN)
        field = bs.DateField(value=date(2026, 1, 1))
    try:
        _switch(en)

        assert window._internal.title() == _DE
        assert label._internal.cget("text") == _DE
        assert field.text == "1. Januar 2026"
    finally:
        window._internal.destroy()


def test_a_calendar_follows_the_locale(en):
    calendar = bs.Calendar(value=date(2026, 1, 1))
    assert "January 2026" in _texts(calendar._internal), "precondition"

    _switch(en)

    assert "Januar 2026" in _texts(calendar._internal)


def test_a_range_field_follows_the_locale_without_a_change_event(en):
    field = bs.DateField(
        selection_mode="range", range_start=date(2026, 1, 1), range_end=date(2026, 1, 3),
    )
    changes = []
    field.on_change(changes.append)

    _switch(en)

    assert field.text == "1. Januar 2026 \u2013 3. Januar 2026"
    assert field.value == (date(2026, 1, 1), date(2026, 1, 3))
    assert changes == []


def test_the_native_menu_bar_follows_the_locale_and_keeps_its_state(en):
    root = en._tk_root
    model = MenuModel()
    with model.add_menu(_EN) as menu:
        menu.add_divider()
        menu.add_radio(_EN, value="a", group="g")
    bar = NativeMenuBar(root, model)
    try:
        submenu = root.nametowidget(bar._menubar.entrycget(0, "menu"))
        submenu.invoke(1)

        _switch(en)

        submenu = root.nametowidget(bar._menubar.entrycget(0, "menu"))
        assert bar._menubar.entrycget(0, "label") == _DE
        assert submenu.entrycget(1, "label") == _DE
        assert root.getvar(submenu.entrycget(1, "variable")) == "a"
    finally:
        bar.destroy()


def test_a_native_context_menu_follows_the_locale(en):
    menu = _NativeContextMenu(master=en._tk_root)
    menu.add_separator()
    menu.add_command(text=_EN)
    try:
        _switch(en)
        assert menu._menu.entrycget(1, "label") == _DE
    finally:
        menu.destroy()
