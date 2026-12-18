# Wrapper exposure audit: internal capability with no public path (#597)

**Run:** 2026-12-17, Windows box, `py -3.12`, detached worktree of `origin/main` @ `3963ad64`. Read-only: nothing under `src/` or `tests/` changed.
**Instrument:** `development/probe_wrapper_exposure.py` (arms `scan`, `control`, `check`, `siblings`, `renames`; needs a display).
**Not decisions.** Every row carries a Recommendation and a reason; the Decision column is the maintainer's. Nothing is exposed by default.

## Result in three lines

1. #597 is confirmed and is the only one of its kind among the boolean controls: `Checkbox`/`Switch`/`ToggleButton` have no label `textsignal` and no `label`/`text` property at all, so the label can never change after construction; the internal supports both.
2. Beyond #597 the wrapper layer is mostly renames, not gaps: of 1003 uncovered internal items, all but ~20 are toolkit plumbing, style-system options that do not apply to the widget, or capabilities already reachable under another name. The real gaps are sibling inconsistencies (`placeholder` on four fields, `undo_block` on `TextArea`, `show_separators` on `Tree`, `show_arrow` on `SelectButton`) plus three `DataTable` capabilities.
3. One finding is closer to a defect than a gap: a `DataTable` wider than its window has **no horizontal scrollbar and no way to enable one** (measured: 30 columns in a 400 px window show 10.6% of the width; `xscrollcommand` unset). The internal's `show_hscrollbar` defaults to `False` and the wrapper does not forward it.

## Controls (`--arm control`, all PASS)

| control | expected | got |
|---|---|---|
| #597 `Checkbox.textsignal` | candidate (gap) | candidate |
| #597 `Switch.textsignal` | candidate | candidate |
| #597 `ToggleButton.textsignal` | candidate | candidate |
| `Label.textsignal` (known exposed) | covered | covered |
| `Button.textsignal` (known exposed) | covered | covered |
| `Badge.textsignal` (forwarded through `**kwargs`, absent from the signature) | via-kwargs:accepted | via-kwargs:accepted |

The `Badge` control exists because the first static pass flagged `Badge.textsignal`, `Checkbox(localize=)` and others as gaps; they are forwarded through `**kwargs`. The scan now constructs each wrapper with each signature-absent internal option (in a throwaway container) and reclassifies anything accepted. Every GAP below was additionally checked by construction (`--arm check`).

## Scope

```
PYTHONPATH=<worktree>/src py -3.12 development/probe_wrapper_exposure.py --arm scan
  targets: every class in bootstack.__all__ (minus App, Signal) + dialogs FormDialog,
           ColorChooserDialog, FontDialog, FilterDialog
  analyzed 61 wrappers, 3894 internal items (ctor params, Unpack[...Kwargs] keys,
  @configure_delegate keys, native Tk options, public members on bootstack classes in the MRO)
```

**Holes - not analyzed, NOT clean (13):** `SplitPane`, `AccordionSection`, `ContextMenuItem`, `StackPage`, `TabPage`, `FieldItem`, `TabItem` (child handles, need a parent widget); `TreeNode`, `GroupItem`, `TabsItem` (no `_internal`); `Notification`, `Snackbar` (build the internal `Toast` lazily at `show()`); `dialogs.FilterDialog` (no `_internal` at construction). Also not covered: the dialog verbs (`ask_*`, `alert`, `confirm`) are functions over internal dialogs; `AppShell`/`Workbench` were scanned but **not** kwarg-trialed (each opens its own application root), so their option rows are static only; `ThemeToggle` is a `Button` subclass and inherits that result. A name match counts as covered: whether a matched name actually reaches the internal is #463's direction, not re-checked here except the `--arm renames` spot checks (`Radio(text_signal=)`, `Badge.text`, `Label(textsignal=)`, `Checkbox(disabled=)`: all reach the internal).

## GAPs (ranked)

SemVer: any new public kwarg/property/method is a MINOR.

| # | Widget | Internal option | What the user cannot do | Construction evidence | SemVer | Recommendation | Reason | Decision |
|---|---|---|---|---|---|---|---|---|
| 1 | `Checkbox`, `Switch`, `ToggleButton` | `textsignal` (TextSignalMixin) + live `text` | Bind or change the label after construction (e.g. "Delete 3 files") | `textsignal=` -> TypeError; no `textsignal`/`label`/`text` attribute; internal `configure(textsignal=)` drives the label | minor | expose (`textsignal=` + live `label`) | #597; real runtime need; sibling consistency with `Label`/`Button`/`MenuButton`, which have both | |
| 2 | `DataTable` | `show_hscrollbar` | Reach columns beyond the window width with a scrollbar | `show_hscrollbar=` -> TypeError; 30 cols in 400 px: 10.6% visible, no scrollbar, `xscrollcommand` unset | patch if auto-shown on overflow; minor if a kwarg | needs design (lean: show automatically on overflow) | "framework absorbs the problem": a wide table should not need an opt-in | |
| 3 | `Select`, `NumberField`, `DateField`, `TimeField` | `placeholder` (Field) | Show hint text in an empty field ("Pick a country", "YYYY-MM-DD") | `placeholder=` -> TypeError on all four; each internal accepts `placeholder=` at construction | minor | expose | sibling consistency: `TextField`, `PasswordField`, `PathField`, `SpinnerField`, `TextArea` have it; concrete form-UX need | |
| 4 | `TextArea` | `undo_block_start`/`undo_block_stop` | Group several programmatic edits into one undo step | no `undo_block` attribute; internal methods exist | minor | expose (`undo_block()` context manager, as on `CodeEditor`) | sibling consistency with `CodeEditor.undo_block` | |
| 5 | `DataTable` | `hide_columns`/`unhide_columns`/`move_columns` | Hide, show or reorder columns from code (only the user-driven column chooser exists) | no attribute of those names nor `columns`; internal methods exist | minor | needs design | internal is index-based; public API should be key-based and must agree with the column chooser | |
| 6 | `DataTable` | `search_trigger='input'` | Search as you type (default is on Enter) | `search_trigger=` -> TypeError | minor | needs design | plausible need; name/values are internal vocabulary | |
| 7 | `Tree` | `show_separator` | Draw row separators | `show_separators=` -> TypeError | minor | expose (low priority) | sibling consistency: `ListView(show_separators=)` | |
| 8 | `SelectButton` | `show_dropdown_button` | Hide the dropdown arrow | `show_arrow=` -> TypeError | minor | expose (low priority) | sibling consistency: `MenuButton(show_arrow=)` | |
| 9 | `Select`, `DateField`, `TimeField` | `on_input` (Field) | React to keystrokes before commit | no `on_input` attribute; internal has it | minor | needs design | the other five text-entry fields have it; for `Select` the typed text is display/search text, not the value, so the payload needs thought | |
| 10 | `Checkbox` | `icon` | Show a leading icon beside the label | `icon=` -> TypeError; internal `configure(icon=)` works | minor | keep hidden | no reported need; `on_icon`/`off_icon` already cover icon-driven checkboxes | |
| 11 | `Select`, `DateField`, `TimeField`, `PasswordField`, `PathField` | `justify`, `font` | Align/format entry text | `justify=` -> TypeError on all five; `font=` -> TypeError on `Select`, `DateField` | minor | keep hidden (unless the family is unified) | no reported need; if touched, decide for the whole field family at once (`TextField`/`NumberField`/`SpinnerField` have both) | |
| 12 | Field family (`TextField`, `NumberField`, `DateField`, `TimeField`, `PasswordField`, `PathField`, `SpinnerField`) | `localize` | Opt a field's label/message out of auto-localization | `TextField(localize=False)` -> TypeError | minor | keep hidden | `'auto'` localizes only registered keys, so no reported collision; text widgets (`Label`, `Button`, boolean controls, `Select`) accept it | |
| 13 | `Gauge` | `arc_range`, `arc_offset`, `indicator_width`, `dtype`, `secondary_style` | Custom arc span/start, indicator width, int display | `arc_range=` -> TypeError | minor | keep hidden | `variant=`/`thickness=`/`value_template=` cover the presets; no reported need | |
| 14 | `Switch`, `RadioGroup` | `icon`; `show_indicator` | Icon switch; indicator-less radio group | `Switch(icon=)`, `RadioGroup(show_indicator=)` -> TypeError | minor | keep hidden | `Switch` omissions are documented design (CLAUDE.md); `Radio(show_indicator=)` covers single radios | |

## Sibling inconsistencies (naming, not capability)

| Item | Finding | Recommendation | Reason | Decision |
|---|---|---|---|---|
| `Radio`/`RadioToggleButton` `text_signal=` | Works (`--arm renames`), but every other widget spells it `textsignal=` (`Label`, `Button`, `Badge`, `MenuButton`, `TextField`, `TextArea`, `CodeEditor`, ...) | needs design: rename in the `0.5.0` migration | consistency; a rename is a break, so batch it | |
| Undocumented `**kwargs` forwarding | `Checkbox`/`Switch`/`ToggleButton`/`Badge` accept `localize=`; `RadioToggleButton` accepts `show_indicator=`; `ThemeToggle` accepts `textsignal=`/`icon_only=`/`width=`; `MenuButton` accepts `show_dropdown_button=`/`popdown_options=` (aliases of `show_arrow=`/`menu_options=`) - none in the signature | needs design | either document them in the signature or stop forwarding; `MenuButton` accepting two names for one option is a #383-style cleanup | |
| `Checkbox` has `on_icon`/`off_icon`; `Radio` calls them `selected_icon`/`unselected_icon` | both work | keep as is | "checked" vs "selected" matches each widget's state vocabulary | |

## Construction-only (internal supports runtime change)

| Widget | Option | Recommendation | Reason | Decision |
|---|---|---|---|---|
| `Checkbox`, `Switch`, `ToggleButton`, `Radio`, `RadioToggleButton` | label text (no `label`/`text` property) | expose a live `label` (with GAP 1) | runtime need: counts and state in labels; `Button.text`/`Label.text` are live | |
| `Window` | `size`, `position` (internal `geometry`/`place_*`) | needs design | already in the CLAUDE.md backlog (`bs.Window`, own branch) | |
| `AppShell` | `sidebar_width` (internal `set_sidebar_width`), `show_statusbar` (internal `statusbar_visible`) | keep hidden | live properties only for runtime needs; none reported | |

## Unclear

| Item | What would settle it | Recommendation | Decision |
|---|---|---|---|
| `DataTable` `column_auto_width` | whether per-column `width`/`minwidth` in `ColumnSpec` is enough for real data; ask for a use case | keep hidden for now | |
| `DataTable` `export_scope`, `allow_export_selection`, `allow_select_all`, `search_mode='advanced'` | a user need; read what "advanced" search does | keep hidden | |
| `FormDialog` `mode='popover'` | whether a non-modal form dialog is wanted | keep hidden (`scrollable` is deprecated internally) | |
| `TextField` `show_message` (reserve the message line before any message) | whether the layout jump on first validation error is reported | keep hidden | |
| `TimeField` `allow_custom_values`, `max_visible_items`, `group_by` (inherited from the select popup) | whether a time list needs them | keep hidden | |

## Aside (not exposure)

`bs.Label("x", textsignal=sig)` overwrites the caller's signal: `Signal("y")` holds `"x"` afterwards. Mirror image of the backlog item "`value=` ignored when `signal=` passed". Unclear whether intended.

## Toolkit and non-applicable items (compact)

**Blanket reason: the user never sees Tk, and these are either Tk plumbing, generic style-system options the internal base accepts but the widget does not use, or internal accessors/callback plumbing already expressed through the public `on_*` Subscription model. Recommendation for all: keep hidden.**

- Tk plumbing: `textvariable`, `variable`, `style`, `cursor`, `takefocus`, `class_`, `underline`, `image`/`compound` (where the wrapper has `icon`/`image`), `padx`/`pady`, `exportselection`, `xscrollcommand`/`yscrollcommand`, `validate*`, `screenName`/`baseName`/`className`/`useTk`/`sync`, `protocol`, `attributes`, `transient`, `overrideredirect`, `toolwindow`, `windowtype`, `mainloop`, `geometry`, `iconify`/`deiconify`/`withdraw`, `place_*`/`position_center`, `xview`/`yview`, `bindtags_*`, `pack`/`grid` methods, `instate`/`state`, `configure`/`cget`/`config`, `configure_style_options`/`rebuild_style`, `register_localized_field`, `bbox`/`icursor`/`index`/`scan_*`/`selection_*` (EntryMixin).
- Style-system options applied generically (`StyledKwargs`): `font` (deleg), `variant`, `surface`, `input_background`, `show_border`, `padding`, `width`/`height`, `accent` where absent, `anchor` (collides with the layout keyword, raises the layout advice).
- Covered under another name or another route: `get`/`set` (`.value`), `on_changed`/`off_*` (`on_change` + `Subscription.cancel`), `enable`/`disable` (`disabled`), `readonly` (`read_only`), `on_enter` (`on_submit`), `*_widget` accessors (internal handles), `datasource` (`data_source`), `minvalue`/`maxvalue` (`min_value`/`max_value`), `tick_interval` (`tick_step`), `show_spin_buttons` (`show_steppers`), `set_min/max/disabled_dates` (properties), `set_source`/`set_text` (`image`/`set_initials`), `scrollbar_visibility` (`show_scrollbar`), `get_field_signal` (`field_signal`), `Tabs` tab events (`on_change`/`on_tab_add`/`on_tab_close`), `enable_hover` (row hover removed by design), `Splash` window methods (by design a minimal surface), `AppShell`/`Workbench` rail vs sidebar members (different shells by design).

## Review (2026-12-17, main session) — is each gap real, and is it reasonable?

**Method.** "The exact option name raises `TypeError`" is not "not exposed", so every GAP widget's public signature and members were grepped for any other route to the same capability (alternate names, `Divider`-era renames, methods instead of kwargs). Script and result are in the session; the gist is below.

**Every gap is real — no alternate route exists**, with one partial exception:
- #6 search-as-you-type: `DataTable.set_search()` is public, so an app can wire its own `TextField(on_input=...)` to it today. Real gap, but a workaround exists.
- #2 re-measured (table filling an 800x400 window, one process per case): 6 columns fit (columns stretch to the width); 12 show 53% of the width, 30 show 21%; no horizontal scrollbar, `xscrollcommand` unset. `show_hscrollbar` was never public (internal since the #1005 API standardization). **Horizontal scrolling IS built in** (maintainer's hunch): Tk's `Treeview` class binds `<Shift-MouseWheel>` (and `<Shift-Button-4/5>` on X11) to `xview scroll`, and bootstack does not override it. But one notch moves **1 px on Windows** (Tk 8.6.15; measured) and 5 px on X11, and nothing shows the overflow. Unmeasured: macOS; trackpad/tilt horizontal input (Windows delivers it as Shift+wheel with small deltas, and the binding's `-%D / 120` may round them to 0).

| # | Gap | Real? | Reasonable to expose? | Suggested home |
|---|---|---|---|---|
| 1 | boolean controls: `textsignal=` + live `label` | yes | **yes** — concrete user request, siblings have both | #597, next minor |
| 2 | `DataTable` horizontal scroll | partly — Shift+wheel works, at 1 px/notch on Windows, with no scrollbar | **yes, as a fix not an option** — show the scrollbar on overflow and route Shift+wheel through `_runtime/wheel.py` (as `ScrollView` does) for a usable step; no new kwarg | patch candidate; file as a bug |
| 3 | `placeholder` on `Select`/`NumberField`/`DateField`/`TimeField` | yes | **yes** — five siblings have it; check `DateField`'s format mask doesn't fight it (`test_field_placeholder_mask.py`) | next minor |
| 4 | `TextArea.undo_block()` | yes | yes, low demand — cheap, mirrors `CodeEditor` | next minor, optional |
| 5 | `DataTable` hide/show/move columns from code | yes | not yet — needs a key-based design that agrees with the column chooser; wait for a request | backlog |
| 6 | `DataTable` search-as-you-type | yes (workaround exists) | not yet — `set_search` covers it | backlog |
| 7 | `Tree(show_separators=)` | yes | low — consistency only, no request | backlog |
| 8 | `SelectButton(show_arrow=)` | yes | low — consistency only, no request | backlog |
| 9 | `on_input` on `Select`/`DateField`/`TimeField` | yes | `DateField`/`TimeField`: reasonable for family consistency; `Select`: needs design (typed text is search text, not a value) | needs design |
| 10-14 | keep-hidden rows | — | agree: keep hidden | — |

**Outside the gap list:**
- `Radio(text_signal=)` → `textsignal=`: agree, batch into `0.5.0` (a rename is a break).
- Undocumented `**kwargs` forwarding (`Checkbox(localize=)`, `MenuButton`'s two names for one option): belongs with #383's strictness sweep, not here.
- `Label("x", textsignal=sig)` overwrites `sig` with `"x"`: a behavior question, not exposure. It is the opposite rule from the boolean controls (`value=` ignored when `signal=` passed). One rule should win across the framework — decide once, then file.
