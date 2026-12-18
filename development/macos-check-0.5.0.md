# macOS checks before 0.5.0

0.5.0 adds two things macOS has not seen: #594 (a click in a list or menu inside a modal dialog) and #597 (labels that change after they are built). #588, #589 and #590 were checked on 2026-12-17 under `macos-check-0.4.11.md` and are not repeated. Delete this file and `demo_macos_050.py` when 0.5.0 ships.

Box: `/Users/israeldryer/PycharmProjects/bootstack`, `.venv/bin/python`. Pull `feat/597-text-signal` (or `main` once PR #600 merges); confirm `.venv/bin/python -c "import bootstack,os;print(os.path.dirname(bootstack.__file__))"` prints the repo's `src/bootstack`.

## 1. The suite

Stage Manager off, Screen Recording granted. `.venv/bin/python tests/run_gui.py > /tmp/suite.txt 2>&1; echo "EXIT=$?"` -- read the exit code, then sum the per-leg summary lines. Last count: `1846 / 45`, 38 legs (2026-12-17 at `2a847144`); expect a small rise. The new modules that have never run on aqua: `test_popup_press_held_focus_loss.py` (#594) and `test_text_signal_rename.py` (#597).

## 2. By hand -- `development/demo_macos_050.py`

| Issue | Do | Expect |
|---|---|---|
| #594 | "Modal FormDialog": pick an option in each of the three selects (scroll the long one with its scrollbar first; type into the searchable one first) | Each pick lands in the field; the dialog's result shows all three |
| #594 | In the same dialog, click a list's scrollbar or padding | The list stays open |
| #594 | "Modal Dialog with menus": pick from the Select | The log shows `Select -> ...` |
| #597 | Change the Select under "#597" | The checkbox label reads `Print Form 2` / `Print Form 3` |
| #597 | Click the toggle button | Its text flips between `Follow` and `Following` |
| #597 | "Relabel the switch" | The switch label changes |
| rename | Run `demo_macos_050.py old` | The terminal shows one `DeprecationWarning` naming `Label(textsignal=)`, reported at `demo_macos_050.py`, and the app opens normally |

The MenuButton and ContextMenu rows in the "menus" dialog use the native menus on aqua, which #594 did not touch -- a failure there is a finding but not a #594 regression.

### Results, 2026-12-18 at `e3976d19`

- Suite: green, `1866 / 51`, 40 legs.
- `rename`: pass.
- #594 Select rows: FAIL -- options ignore mouse clicks in a modal dialog (keyboard works). Pre-existing (same at `3963ad64`), caused by the dialog's grab; filed as #601, does not block 0.5.0 (maintainer). The menu rows are native on aqua and were not exercised.
- #597 rows: pass. Driven in code rather than clicked (`Select.value`, the toggle's and the relabel button's `invoke()`): the checkbox read `Print Form 2`/`Print Form 3`, the toggle `Following`/`Follow`, the switch its new label, both in the property and on screen.

## 3. After

Record the suite count and each row's result in CLAUDE.md. A pass lets #594 and #597 close when 0.5.0 ships; a fail is the maintainer's call (new issue, or blocks the release).
