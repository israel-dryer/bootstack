"""An App opened with `size=` is centered on screen (#570).

The window is centered while still unmapped, when it does not report the size
it was given. Needs its own root: the App IS the root, and centering runs in
its mainloop.
"""
from __future__ import annotations

import pytest

pytestmark = [pytest.mark.gui, pytest.mark.isolated]


def test_app_with_size_opens_centered():
    import bootstack as bs
    from bootstack._runtime.window_utilities import WindowPositioning

    with bs.App(title="t", size=(600, 400)) as app:
        bs.Label("hi")
    root = app._tk_root
    seen = {}

    def measure():
        root.update()
        seen["mapped"] = root.winfo_ismapped()
        seen["size"] = (root.winfo_width(), root.winfo_height())
        seen["pos"] = (root.winfo_x(), root.winfo_y())
        px, py = root.winfo_pointerx(), root.winfo_pointery()
        seen["monitor"] = WindowPositioning._get_monitor_at_point(px, py) or (
            0, 0, root.winfo_screenwidth(), root.winfo_screenheight())
        root.quit()

    root.after(500, measure)
    guard = root.after(15000, root.quit)
    try:
        app.run()
    finally:
        root.after_cancel(guard)
        root.destroy()

    assert seen.get("mapped"), "the window never mapped"
    assert seen["size"] == (600, 400), seen["size"]
    mx, my, mw, mh = seen["monitor"]
    x, y = seen["pos"]
    # X11 reports the client origin, inside the window manager's frame.
    assert abs(x - (mx + (mw - 600) // 2)) <= 10, (seen["pos"], seen["monitor"])
    assert abs(y - (my + (mh - 400) // 2)) <= 40, (seen["pos"], seen["monitor"])
