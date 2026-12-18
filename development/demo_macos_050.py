"""macOS by-hand checks for 0.5.0 -- see development/macos-check-0.5.0.md.

#594: lists and menus inside a MODAL dialog keep a click.
#597: checkbox / switch / toggle-button labels change after they are built.
Run with `old` to see the deprecated textsignal= warning point at this file.
"""
import os
import sys

import bootstack as bs
from bootstack.dialogs import Dialog, FormDialog

print("bootstack:", os.path.dirname(bs.__file__))

LONG = [f"Option {i}" for i in range(1, 41)]

with bs.App(title="0.5.0 macOS checks", size=(560, 520), padding=16, gap=8) as app:
    log = bs.Label("Log: (nothing yet)")

    def note(msg):
        print(msg)
        log.text = f"Log: {msg}"

    # -- #594 ---------------------------------------------------------------
    bs.Label("#594 -- modal dialogs", font="heading-md")

    def open_form():
        dlg = FormDialog(
            title="Modal FormDialog",
            items=[
                bs.FieldItem(key="plain", label="Select", editor="select",
                             editor_options={"options": ["Option 1", "Option 2", "Option 3"]}),
                bs.FieldItem(key="search", label="Searchable select", editor="select",
                             editor_options={"options": LONG, "searchable": True}),
                bs.FieldItem(key="long", label="Long select (scroll it)", editor="select",
                             editor_options={"options": LONG}),
            ],
        )
        dlg.show()
        note(f"FormDialog result: {dlg.result}")

    def build_menu_dialog():
        sel = bs.Select(LONG, label="Select in a plain modal Dialog")
        sel.on_change(lambda e: note(f"Select -> {e.value}"))
        mb = bs.MenuButton("MenuButton")
        for name in ("Open", "Save", "Close"):
            mb.add_item(name, on_click=lambda n=name: note(f"MenuButton -> {n}"))
        target = bs.Label("Right-click me for a ContextMenu", padding=12)
        cm = bs.ContextMenu(target)
        for name in ("Cut", "Copy", "Paste"):
            cm.add_item(name, on_click=lambda n=name: note(f"ContextMenu -> {n}"))

    def open_menus():
        Dialog(title="Modal Dialog", content_builder=lambda *a: build_menu_dialog(),
               buttons=[{"text": "Close", "role": "cancel"}]).show()

    with bs.Row(gap=8):
        bs.Button("Modal FormDialog", accent="primary", on_click=open_form)
        bs.Button("Modal Dialog with menus", on_click=open_menus)

    # -- #597 ---------------------------------------------------------------
    bs.Label("#597 -- dynamic labels", font="heading-md")

    form_name = bs.Signal("Form 1")
    bs.Select(["Form 1", "Form 2", "Form 3"], signal=form_name)
    bs.Checkbox(text_signal=form_name.map(lambda name: f"Print {name}"))

    sync = bs.Switch("Sync")
    caption = bs.Signal("Follow")
    toggle = bs.ToggleButton(text_signal=caption)
    toggle.on_change(lambda e: caption.set("Following" if e.value else "Follow"))

    def relabel_switch():
        sync.label = "Sync (last run just now)"
        note(f"sync.label = {sync.label!r}")

    bs.Button("Relabel the switch", on_click=relabel_switch)

    if sys.argv[1:] == ["old"]:
        bs.Label(textsignal=bs.Signal("Built with the deprecated textsignal="))

app.run()
