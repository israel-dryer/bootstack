"""Demo for #552 and #607: text everywhere follows a language change.

Run: python development/demo_552_locale_refresh.py

On macOS, check the native menu bar at the top of the screen:
1. Click "English / Nederlands". The File menu's title and its items change.
2. Choose Large in the File menu and switch again. Large stays selected.
3. The Options menu and the right-click menu change too.
"""
from datetime import date

import bootstack as bs
from bootstack.i18n import add_translations

WORDS = {
    "File": "Bestand", "Open": "Openen", "Exit": "Afsluiten", "Show grid": "Raster tonen",
    "Small": "Klein", "Large": "Groot", "Options": "Opties", "Second window": "Tweede venster",
    "Right-click here": "Klik hier rechts", "Trip": "Reis", "Hello": "Hallo",
}


def switch():
    app.locale = "nl" if app.locale.startswith("en") else "en"


with bs.App(title="Hello", size=(620, 620), locale="en", padding=16, gap=10) as app:
    add_translations("nl", WORDS)
    add_translations("en", {word: word for word in WORDS})

    with app.add_toolbar() as bar:
        with bar.add_menu("File") as menu:
            menu.add_action("Open", shortcut="Mod+O", on_click=lambda: None)
            menu.add_check("Show grid", checked=True)
            menu.add_radio("Small", value="s", group="size")
            menu.add_radio("Large", value="l", group="size")
            menu.add_divider()
            menu.add_action("Exit", on_click=app.close)

    bs.Button("English / Nederlands", accent="primary", on_click=switch)
    options = bs.MenuButton("Options")
    options.add_item("Open")
    options.add_item("Exit")
    size = bs.SelectButton(["Small", "Large"], value="Small")
    spot = bs.Label("Right-click here")
    context = bs.ContextMenu(spot)
    context.add_item("Open")
    context.add_item("Exit")
    trip = bs.DateField(label="Trip", selection_mode="range",
                        range_start=date(2026, 1, 1), range_end=date(2026, 1, 3))
    bs.Calendar(value=date(2026, 1, 1))

second = bs.Window(title="Second window", size=(340, 180), padding=16, gap=10)
with second:
    bs.Label("Hello")
    bs.DateField(label="Trip", value=date(2026, 1, 1))

app.tk.after(300, second.show)
app.run()
