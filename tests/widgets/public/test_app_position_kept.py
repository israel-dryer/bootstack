"""An App's explicit or remembered position is not overridden by centering (#582).

Each test needs its own root: the App IS the root, and centering runs in its
mainloop.
"""
from __future__ import annotations

import json

import pytest

pytestmark = [pytest.mark.gui, pytest.mark.isolated]


def _opened_position(**kwargs) -> tuple[int, int]:
    import bootstack as bs

    with bs.App(title="t", size=(300, 200), **kwargs) as app:
        bs.Label("hi")
    root = app._tk_root
    seen = {}

    def measure():
        root.update()
        seen["mapped"] = root.winfo_ismapped()
        seen["pos"] = (root.winfo_x(), root.winfo_y())
        seen["center"] = (root.winfo_screenwidth() // 2, root.winfo_screenheight() // 2)
        root.quit()

    root.after(500, measure)
    guard = root.after(15000, root.quit)
    try:
        app.run()
    finally:
        root.after_cancel(guard)
        root.destroy()

    assert seen.get("mapped"), "the window never mapped"
    # The asserted spot is far from a centered window on any screen.
    cx, cy = seen["center"]
    assert abs(cx - 150 - 80) > 100 or abs(cy - 100 - 90) > 100, seen["center"]
    return seen["pos"]


def _near(pos, expected) -> bool:
    # X11 reports the client origin, inside the window manager's frame.
    return abs(pos[0] - expected[0]) <= 40 and abs(pos[1] - expected[1]) <= 40


def test_position_is_kept():
    pos = _opened_position(position=(80, 90))
    assert _near(pos, (80, 90)), pos


def test_remembered_position_is_kept(tmp_path):
    state = tmp_path / "window_state.json"
    state.write_text(json.dumps({"geometry": "300x200+80+90"}))
    pos = _opened_position(remember_window_state=True, state_path=str(state))
    assert _near(pos, (80, 90)), pos
