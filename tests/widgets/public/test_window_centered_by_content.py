"""A `Window` with no `size=` is centered by the size of its content (#588).

Centering is asked for at construction, before the `with` body builds the
content, so it must be applied again when the window is first shown.
"""
from __future__ import annotations

import pytest

import bootstack as bs
from bootstack._runtime.window_utilities import WindowPositioning

pytestmark = pytest.mark.gui


@pytest.mark.parametrize("target", ["screen", "parent"])
def test_content_sized_window_is_centered_by_its_content(shown_app, target):
    # A parent big and central enough that centering on it is never clamped.
    parent = bs.Window(title="p", size=(900, 700), center_on_screen=True)
    parent.show()
    kwargs = {"center_on_screen": True} if target == "screen" else {
        "center_on_parent": True, "parent": parent}
    with bs.Window(title="t", **kwargs) as win:
        for _ in range(8):
            bs.Label("A label wide enough to stretch the window " * 2)
    top = win._internal
    try:
        win.show()
        top.update()
        assert top.winfo_ismapped()
        w, h = top.winfo_width(), top.winfo_height()
        # Far enough from the 200x200 placeholder that centering by it is caught.
        assert w - 200 > 100, (w, h)

        if target == "screen":
            area = WindowPositioning._get_monitor_at_point(top.winfo_pointerx(), top.winfo_pointery()) or (
                0, 0, top.winfo_screenwidth(), top.winfo_screenheight())
        else:
            p = parent._internal
            area = (p.winfo_rootx(), p.winfo_rooty(), p.winfo_width(), p.winfo_height())
            assert (area[2], area[3]) == (900, 700), area
        ax, ay, aw, ah = area
        # Compare centers, so a placement made by 200x200 is off by (w-200)/2.
        cx, cy = top.winfo_x() + w // 2, top.winfo_y() + h // 2
        # X11 reports the client origin, inside the window manager's frame.
        assert abs(cx - (ax + aw // 2)) <= 10, ((cx, cy), (w, h), area)
        assert abs(cy - (ay + ah // 2)) <= 40, ((cx, cy), (w, h), area)
    finally:
        win.destroy()
        parent.destroy()
