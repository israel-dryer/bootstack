"""macOS hand checks for 0.4.11 and the 0.4.10 issues still open (#570 #579 #581 #582 #588 #589).

Run from the repo root with the macOS venv:

    .venv/bin/python development/demo_macos_0411.py            # #570 #579 #581 #588 #589
    .venv/bin/python development/demo_macos_0411.py position   # #582: opens at (120, 120)
    .venv/bin/python development/demo_macos_0411.py remember   # #582: run, move, close, run again

See development/macos-check-0.4.11.md for what to look for.
"""
import os
import sys
import tempfile

import bootstack as bs
from bootstack.shortcuts import get_shortcuts

mode = sys.argv[1] if len(sys.argv) > 1 else "main"
kwargs = {"title": f"0.4.11 macOS checks ({mode})", "size": (700, 460), "padding": 16, "gap": 8}
if mode == "position":
    kwargs["position"] = (120, 120)
elif mode == "remember":
    kwargs["remember_window_state"] = True
    kwargs["state_path"] = os.path.join(tempfile.gettempdir(), "bs_demo_0411_state.json")


def log(text):
    print(text)
    status.text = text


def open_window(**center):
    with bs.Window(title="Content sized", **center) as win:
        bs.Label("Heading", font="heading-lg")
        for i in range(6):
            bs.Label(f"A label wide enough to stretch the window, row {i}")

        def hide_and_show():
            win.hide()
            win.schedule.delay(500, win.show)

        bs.Button("Hide, then show again", on_click=hide_and_show)
    win.show()


with bs.App(**kwargs) as app:
    with bs.Toolbar() as bar:
        with bar.add_menu("View") as view:
            view.add_action("Action (Cmd+J)", shortcut="Mod+J", on_click=lambda: log("action ran"))
            ruler = view.add_check("Ruler, with on_click (Cmd+K)", shortcut="Mod+K",
                                   on_click=lambda: log(f"ruler on_click, checked={ruler.checked}"))
            wrap = view.add_check("Wrap, no on_click (Cmd+L)", shortcut="Mod+L")
    status = bs.Label("Press a shortcut or open View.")
    bs.Button("Show wrap.checked (#589)", on_click=lambda: log(f"wrap.checked={wrap.checked}"))
    bs.Button("Show get_shortcuts().all() (#581)", on_click=lambda: log(f"all()={get_shortcuts().all()}"))
    bs.Button("Open window centered on screen (#588)", on_click=lambda: open_window(center_on_screen=True))
    bs.Button("Open window centered on this one (#588)", on_click=lambda: open_window(center_on_parent=True))
app.run()
