"""A window resized after `size=`, hidden, then shown again is placed by its real size (#570).

The size set on a window stands in for its real size only until it is first
shown; afterwards a hidden window is placed by the size it last had on screen.
"""
from __future__ import annotations

import pytest

import bootstack as bs
from bootstack._runtime.window_utilities import WindowPositioning

pytestmark = pytest.mark.gui


def test_resized_window_reshown_centered_by_its_real_size(shown_app):
    win = bs.Window(title="t", size=(300, 200))
    top = win._internal
    try:
        win.show()
        top.update()
        assert top.winfo_ismapped()
        # A resize by dragging the border: it never goes through geometry().
        top.tk.call("wm", "geometry", top._w, "700x500")
        top.update()
        win.hide()
        top.update()

        win.show(anchor_to="screen")
        top.update()
        assert (top.winfo_width(), top.winfo_height()) == (700, 500)
        mon = WindowPositioning._get_monitor_at_point(top.winfo_pointerx(), top.winfo_pointery()) or (
            0, 0, top.winfo_screenwidth(), top.winfo_screenheight())
        mx, my, mw, mh = mon
        x, y = top.winfo_x(), top.winfo_y()
        # X11 reports the client origin, inside the window manager's frame.
        assert abs(x - (mx + (mw - 700) // 2)) <= 10, ((x, y), mon)
        assert abs(y - (my + (mh - 500) // 2)) <= 40, ((x, y), mon)
    finally:
        win.destroy()
