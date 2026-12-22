"""Regression tests for passing a bootstack widget as a dialog's `parent=` (#603).

Every dialog documents `parent=` as a widget but handed the public object
straight to the toolkit, which raised `AttributeError`.
"""
from __future__ import annotations

import tkinter
from tkinter import filedialog

import pytest

import bootstack as bs
from bootstack import dialogs

SHOW = {
    "alert": lambda p: dialogs.alert("m", parent=p),
    "confirm": lambda p: dialogs.confirm("m", parent=p),
    "ask_string": lambda p: dialogs.ask_string("m", parent=p),
    "ask_item": lambda p: dialogs.ask_item("m", ["a"], parent=p),
    "ask_date": lambda p: dialogs.ask_date(parent=p),
    "ask_date_range": lambda p: dialogs.ask_date_range(parent=p),
    "ask_color": lambda p: dialogs.ask_color(parent=p),
    "ask_font": lambda p: dialogs.ask_font(parent=p),
    "ask_filter": lambda p: dialogs.ask_filter(["a"], parent=p),
    "Dialog": lambda p: dialogs.Dialog(title="t", parent=p).show(),
    "FormDialog": lambda p: dialogs.FormDialog(data={"a": "b"}, parent=p).show(),
}


@pytest.fixture
def window(shown_app):
    """A second window holding a button, so falling back to the root is visible."""
    win = bs.Window(title="owner", size=(700, 500), position=(150, 120))
    with win:
        button = bs.Button("x")
    win.show()
    win._internal.update()
    yield win, button
    win._internal.destroy()


@pytest.mark.parametrize("name", SHOW)
def test_a_dialog_opens_centered_over_its_parents_window(window, monkeypatch, name):
    win, button = window
    owner = win._internal
    opened = []

    def close(self, dialog):
        dialog.update()
        opened.append((
            dialog.master,
            dialog.winfo_rootx() + dialog.winfo_width() // 2,
            dialog.winfo_rooty() + dialog.winfo_height() // 2,
        ))
        dialog.destroy()

    monkeypatch.setattr(tkinter.Misc, "wait_window", close)
    for parent in (button, win):
        SHOW[name](parent)

    assert [str(master) for master, _, _ in opened] == [str(owner)] * 2
    if name == "ask_font":
        return  # documented to center on the screen instead
    for _, x, y in opened:
        assert owner.winfo_rootx() < x < owner.winfo_rootx() + owner.winfo_width()
        assert owner.winfo_rooty() < y < owner.winfo_rooty() + owner.winfo_height()


def test_a_file_dialog_gets_its_parents_window(window, monkeypatch):
    win, button = window
    seen = []
    monkeypatch.setattr(filedialog, "askdirectory", lambda **kw: seen.append(kw["parent"]) or "")

    dialogs.ask_directory(parent=button)

    assert [str(p) for p in seen] == [str(win._internal)]
