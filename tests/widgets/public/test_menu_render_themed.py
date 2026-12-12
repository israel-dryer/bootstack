"""Smoke tests for the themed (Windows/Linux) menu-bar renderer.

Structural only — asserts the strip builds the right triggers and items from a
model. Visual appearance is verified by hand. One module-scoped App (creating
several Apps in one process crashes Tk).
"""
from __future__ import annotations

import pytest

from bootstack._runtime.shortcuts import format_shortcut, get_shortcuts
from bootstack.widgets._impl.composites.menu import MenuModel
from bootstack.widgets._impl.composites.menu.render_themed import ThemedMenuBar
from bootstack.widgets._impl.primitives import Label

pytestmark = pytest.mark.gui


def _sample_model() -> MenuModel:
    model = MenuModel()
    with model.add_menu("File") as file:
        file.add_action("Open", icon="folder2-open", shortcut="Mod+O", on_click=lambda: None)
        file.add_divider()
        file.add_action("Quit", shortcut="Mod+Q", on_click=lambda: None)
    with model.add_menu("Edit") as edit:
        edit.add_action("Undo", on_click=lambda: None)
        edit.add_check("Word wrap", checked=True)
        edit.add_radio("Light", value="light", group="theme")
        edit.add_radio("Dark", value="dark", group="theme")
    return model


def test_strip_builds_one_trigger_per_group(app):
    bar = ThemedMenuBar(app._tk_root, _sample_model())
    try:
        assert len(bar._triggers) == 2
        assert [t.configure_style_options("text") or t.cget("text") for t in bar._triggers]
    finally:
        bar.destroy()


def test_trigger_items_match_model(app):
    model = _sample_model()
    bar = ThemedMenuBar(app._tk_root, model)
    try:
        file_trigger, edit_trigger = bar._triggers
        # File: Open, separator, Quit
        assert len(file_trigger.keys()) == 3
        # Edit: Undo, Word wrap, Light, Dark
        assert len(edit_trigger.keys()) == 4
    finally:
        bar.destroy()


def test_radio_items_in_same_group_share_a_variable(app):
    model = MenuModel()
    with model.add_menu("View") as view:
        view.add_radio("Light", value="light", group="theme")
        view.add_radio("Dark", value="dark", group="theme")
    bar = ThemedMenuBar(app._tk_root, model)
    try:
        assert "theme" in bar._radio_vars
        assert len(bar._radio_vars) == 1
    finally:
        bar.destroy()


def test_rebuild_after_model_change(app):
    model = MenuModel()
    model.add_menu("File")
    bar = ThemedMenuBar(app._tk_root, model)
    try:
        assert len(bar._triggers) == 1
        model.add_menu("Edit")
        bar.rebuild()
        assert len(bar._triggers) == 2
    finally:
        bar.destroy()


def test_disabled_check_item_cannot_be_toggled(app):
    if app._tk_root.tk.call("tk", "windowingsystem") == "aqua":
        pytest.skip("menu rows are native entries on aqua, not invokable widgets")
    ran = []
    model = MenuModel()
    with model.add_menu("View") as view:
        view.add_check("Wrap", disabled=True, on_click=lambda: ran.append("wrap"))
        view.add_check("Ruler", on_click=lambda: ran.append("ruler"))
    bar = ThemedMenuBar(app._tk_root, model)
    try:
        menu = bar._triggers[0]._context_menu
        menu.item(1).invoke()
        assert ran == ["ruler"]  # invoking an enabled row runs it
        menu.item(0).invoke()
        assert ran == ["ruler"]
    finally:
        bar.destroy()


def test_check_item_shortcut_flips_its_row(app):
    # Calls the registered command: the routine a keypress runs.
    if app._tk_root.tk.call("tk", "windowingsystem") == "aqua":
        pytest.skip("menu rows are native entries on aqua, not themed widgets")
    ran = []
    model = MenuModel()
    with model.add_menu("View") as view:
        view.add_check("Wrap", shortcut="Mod+W", on_click=lambda: ran.append("wrap"))
    bar = ThemedMenuBar(app._tk_root, model)
    model.bind_shortcuts()
    try:
        row_var = bar._triggers[0]._context_menu.item(0)._button._variable
        assert row_var.get() is False
        model._shortcut_commands[0][1]()
        assert ran == ["wrap"]
        assert row_var.get() is True
    finally:
        model.unbind_shortcuts()
        bar.destroy()


def test_arrow_key_highlight_reaches_rows_with_a_shortcut(app):
    # Calls the routine the Down key runs.
    if app._tk_root.tk.call("tk", "windowingsystem") == "aqua":
        pytest.skip("menu rows are native entries on aqua, not themed widgets")
    model = MenuModel()
    with model.add_menu("View") as view:
        view.add_action("Open", shortcut="Mod+O", on_click=lambda: None)
        view.add_check("Wrap", shortcut="Mod+W")
    bar = ThemedMenuBar(app._tk_root, model)
    try:
        menu = bar._triggers[0]._context_menu
        rows = [menu.item(0), menu.item(1)]
        # Each child of a shortcut row: the item widget and its shortcut label.
        children = [r.winfo_children() for r in rows]
        assert all(len(c) == 2 for c in children)
        assert not any("focus" in w.state() for c in children for w in c)

        menu._on_arrow_down(None)
        assert all("focus" in w.state() for w in children[0])
        menu._on_arrow_down(None)
        assert not any("focus" in w.state() for w in children[0])
        assert all("focus" in w.state() for w in children[1])
    finally:
        bar.destroy()


def _shortcut_row(app, checked: bool):
    if app._tk_root.tk.call("tk", "windowingsystem") == "aqua":
        pytest.skip("menu rows are native entries on aqua, not themed widgets")
    model = MenuModel()
    with model.add_menu("View") as view:
        view.add_check("Wrap", shortcut="Mod+W", checked=checked)
    bar = ThemedMenuBar(app._tk_root, model)
    return bar, bar._triggers[0]._context_menu.item(0)


def test_check_item_shows_its_shortcut(app):
    bar, row = _shortcut_row(app, checked=False)
    try:
        texts = [c.cget("text") for c in row.winfo_children() if isinstance(c, Label)]
        assert texts == [format_shortcut("Mod+W")]
    finally:
        bar.destroy()


def test_check_item_with_shortcut_keeps_its_checkmark_on_hover(app):
    # The row shares hover state across its children; that must not clear the check.
    bar, row = _shortcut_row(app, checked=True)
    try:
        check = row._button
        assert check.instate(["selected"])
        label = next(c for c in row.winfo_children() if isinstance(c, Label))
        label.event_generate("<Enter>")
        assert row.instate(["hover"])  # the hover reached the row
        assert check.instate(["selected"])
    finally:
        bar.destroy()


def test_empty_model_builds_no_triggers(app):
    bar = ThemedMenuBar(app._tk_root, MenuModel())
    try:
        assert bar._triggers == []
    finally:
        bar.destroy()