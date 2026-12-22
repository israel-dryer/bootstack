"""Anchoring uses the target's real size, not the size its content asks for (#609)."""
from __future__ import annotations

import tkinter

import pytest

import bootstack as bs
from bootstack.dialogs import Dialog

pytestmark = pytest.mark.gui


@pytest.fixture
def opened(shown_app, monkeypatch):
    """A window much larger than its content needs, and a dialog opener."""
    window = bs.Window(title="owner", size=(600, 400), position=(300, 0))
    with window:
        button = bs.Button("x", grow=True, horizontal="stretch")
    window.show()
    owner = window._internal
    owner.update()
    assert owner.winfo_reqheight() < 200 < owner.winfo_height(), "precondition"

    def show(**kwargs):
        found = []

        def close(self, dialog):
            dialog.update()
            found.append((dialog.winfo_rootx(), dialog.winfo_rooty(),
                          dialog.winfo_width(), dialog.winfo_height()))
            dialog.destroy()

        monkeypatch.setattr(tkinter.Misc, "wait_window", close)
        Dialog(
            title="d", parent=window, content_builder=lambda: bs.Label("one\ntwo\nthree\nfour"),
        ).show(**kwargs)
        return found[0]

    yield owner, button, show
    owner.destroy()


def test_anchoring_to_the_parent_centers_on_it(opened):
    owner, _, show = opened
    x, y, width, height = show(anchor_to="parent")

    # The title bar shifts the content by less than this.
    assert abs((x + width // 2) - (owner.winfo_rootx() + owner.winfo_width() // 2)) < 60
    assert abs((y + height // 2) - (owner.winfo_rooty() + owner.winfo_height() // 2)) < 60


def test_a_flipped_dialog_clears_its_anchor(opened):
    _, button, show = opened
    target = button._internal
    # No room above the button, so the dialog flips to below it.
    _, y, _, height = show(anchor_to=button, anchor_point="n", window_point="s", auto_flip=True)

    assert height > target.winfo_rooty(), "precondition: it does not fit above"
    assert y >= target.winfo_rooty() + target.winfo_height()
