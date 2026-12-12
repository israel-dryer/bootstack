# macOS checks before 0.4.11

Release 0.4.11 waits on this trip. It verifies the three 0.4.11 fixes (#588, #589, #590) and the four 0.4.10 issues still open until seen on macOS (#570, #579, #581, #582). Delete this file when 0.4.11 ships.

Box: `/Users/israeldryer/PycharmProjects/bootstack`, `.venv/bin/python` (3.14, Tk 8.6). Pull `main` first; confirm `.venv/bin/python -c "import bootstack,os;print(os.path.dirname(bootstack.__file__))"` prints the repo's `src/bootstack`.

## 1. The suite

`.venv/bin/python tests/run_gui.py > /tmp/suite.txt 2>&1; echo "EXIT=$?"` — read the exit code, then sum the per-leg summary lines. The last recorded macOS count is `1699 / 33`, 33 legs (2026-08-29, stale, pandas absent); expect it to have grown, not to match. Record the new count with the date and commit.

Tests that matter most here, because they have never run on aqua: `test_window_centered_by_content.py` (#588), `test_app_size_centered.py` and `test_window_reshow_real_size.py` (#570), `test_app_position_kept.py` (#582), `test_menu_render_native.py` (#560/#579), `test_menu_model.py` and `test_shortcuts_bind_to.py` (#581/#589). A failure in one of them is a finding, not a flake — its centering tolerances (10 px across, 40 px down) were set on Windows and X11.

## 2. By hand — `development/demo_macos_0411.py`

Run `.venv/bin/python development/demo_macos_0411.py`. The View menu is in the native menu bar.

| Issue | Do | Expect |
|---|---|---|
| #570 | Launch | The 700x460 window opens centered on the screen |
| #579 | Open View | Every item, check items included, shows its shortcut (⌘J, ⌘K, ⌘L) |
| #560 | Press ⌘K a few times, opening View between presses | The Ruler checkmark flips each time; the label shows `on_click` ran with the new state |
| #589 | Press ⌘L, then "Show wrap.checked" | `wrap.checked` flips with each press, and View shows the Wrap checkmark following it |
| #581 | "Show get_shortcuts().all()" | `all()={}` — the menu's shortcuts are not listed |
| #588 | "Open window centered on screen", then "…on this one" | Each content-sized window is centered on the screen / on the main window, not offset down-right |
| #588 | Drag one of those windows, press its "Hide, then show again" | It comes back where you dragged it |

Then the two #582 runs:

| Run | Expect |
|---|---|
| `demo_macos_0411.py position` | Opens with its top-left near (120, 120), not centered |
| `demo_macos_0411.py remember`, move the window, close it, run it again | Reopens where it was closed |

## 3. Not applicable on macOS

#590 (arrow-key highlight on shortcut rows) is in the themed menu, which macOS does not use: toolbar menus and `ContextMenu` both use the native backend on aqua. Nothing to check.

## 4. After

Record the suite count and each row's result in CLAUDE.md. A passing issue can then be closed; a failing one gets a new issue and is left out of the release notes, or blocks the release — the maintainer's call.
