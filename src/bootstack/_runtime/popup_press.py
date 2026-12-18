"""Hold a popup's focus-loss dismissal while a click on it is in progress.

Popups (the select list, context menus) close when the app loses focus. Under a
modal dialog's grab on X11, pressing anywhere in a popup takes focus from the
whole app for the length of the press, so that check closes the popup before the
release can choose a row or scroll the list (#594). A press that began inside
the popup therefore defers the check to the release: released inside, focus goes
back where it was; released elsewhere, the check runs as it would have.
"""
from __future__ import annotations

import tkinter
from typing import Any, Callable

from bootstack._runtime.utility import debug_log

_TAG = "BsPopupPress"

# Toplevel path -> the press held inside that popup: the popup itself, plus the
# focus-loss handling deferred to its release (empty until a focus loss comes).
_held: dict[str, dict[str, Any]] = {}


def _toplevel(widget: Any) -> Any:
    try:
        return widget.winfo_toplevel()
    except (AttributeError, KeyError, tkinter.TclError):
        return None


def _on_press(event: tkinter.Event) -> None:
    top = _toplevel(event.widget)
    if top is not None:
        _held[str(top)] = {"top": top}


def _on_release(event: tkinter.Event) -> None:
    top = _toplevel(event.widget)
    if top is None or str(top) not in _held:
        return
    try:
        x, y = event.x_root - top.winfo_rootx(), event.y_root - top.winfo_rooty()
        inside = 0 <= x < top.winfo_width() and 0 <= y < top.winfo_height()
    except tkinter.TclError:
        inside = False
    # After idle, so the row's own release handler (which picks the item) runs
    # first; a pick that closes the popup leaves nothing to do here.
    top._root().after_idle(_release, str(top), inside)


def _release(path: str, inside: bool) -> None:
    held = _held.pop(path, None)
    if not held or "dismiss" not in held:
        return
    try:
        if not held["top"].winfo_viewable():
            return
        held["refocus" if inside else "dismiss"]()
    except (tkinter.TclError, KeyError, AttributeError):
        debug_log(f"popup_press: deferred focus handling failed for {path}")


def _forget(event: tkinter.Event) -> None:
    # A popup hidden or destroyed mid-press may never see its release. Only a
    # popup's own path is ever a key; a descendant's pops nothing.
    _held.pop(str(event.widget), None)


def track_popup_press(toplevel: Any) -> None:
    """Mark `toplevel` and every widget in it so a held press can be detected.

    Idempotent; call it again after adding rows to a popup that is reused.
    """
    if not toplevel.bind_class(_TAG, "<ButtonPress-1>"):
        toplevel.bind_class(_TAG, "<ButtonPress-1>", _on_press)
        toplevel.bind_class(_TAG, "<ButtonRelease-1>", _on_release)
        toplevel.bind_class(_TAG, "<Unmap>", _forget)
        toplevel.bind_class(_TAG, "<Destroy>", _forget)
    stack = [toplevel]
    while stack:
        w = stack.pop()
        tags = w.bindtags()
        if _TAG not in tags:
            # First, so a row binding that returns "break" cannot hide the press.
            w.bindtags((_TAG,) + tuple(tags))
        stack.extend(w.winfo_children())


def defer_while_pressed(
    toplevel: Any,
    dismiss: Callable[[], Any],
    refocus: Callable[[], Any],
) -> bool:
    """Defer a focus loss on `toplevel` while a press held inside it lasts.

    At the release, `refocus` runs if the pointer is still inside the popup and
    `dismiss` (the caller's usual focus-loss handling) if it is not; neither runs
    if the popup closed meanwhile.

    Returns `True` if deferred; `False` if no such press is held, in which case
    the caller handles the focus loss now.
    """
    held = _held.get(str(toplevel))
    if held is None:
        return False
    held["dismiss"], held["refocus"] = dismiss, refocus
    return True
