from tkinter import TclError, Toplevel

from typing_extensions import Unpack

from typing import Any

from bootstack._core.localization import bind_locale_refresh
from bootstack._runtime.popup_press import defer_while_pressed, track_popup_press
from bootstack.events import ChangeEvent
from bootstack.widgets._core.options import (
    cluster_records,
    normalize_options,
    option_display,
    option_is_icon_only,
    record_to_dict,
)
from bootstack.widgets._impl.primitives.button import Button
from bootstack.widgets._impl.primitives.frame import Frame
from bootstack.widgets._impl.primitives.label import Label
from bootstack.widgets._impl.primitives.separator import Separator
from bootstack.widgets._impl.composites.scrollview import ScrollView
from bootstack.widgets._impl.composites.field import Field, FieldOptions
from bootstack.widgets._impl.mixins import configure_delegate
from bootstack.widgets.types import Master, Option


class SelectBox(Field):
    """Dropdown-like field widget built on top of Field.

    Renders a field with a suffix button that opens a popup list of available
    items. Selecting an item updates the field value and emits `<<Change>>`.
    """

    _POPUP_MAX_HEIGHT = 200  # px — popup never exceeds this, but shrinks to fit fewer items

    def __init__(
            self,
            master: Master = None,
            value: Any = None,
            items: list[Option] = None,
            label: str = None,
            message: str = None,
            allow_custom_values: bool = False,
            show_dropdown_button: bool = True,
            dropdown_button_icon: str = None,
            enable_search: bool = False,
            group_by: str = None,
            max_visible_items: int = None,
            readonly: bool = False,
            **kwargs: Unpack[FieldOptions]
    ):
        """Args:
            master: Parent widget. If None, uses the default root window.
            value: Initial selected value (value-space). A value that is not in
                the options is displayed but not added to the list.
            items: Options to present in the popup — each a string,
                `(text, value)` tuple, or `{'text', 'value'}` dict. The popup
                and field display each option's text; the selected value is
                emitted in value-space. A dict option may also carry `'icon'`
                (rendered beside the row label) and `'disabled'` (when `True` the
                row is dimmed and cannot be chosen).
            label: Optional label text shown above the field.
            message: Optional helper/error message shown below the field.
            allow_custom_values: If True, the entry is editable so users can type
                arbitrary values in addition to choosing from the list.
            readonly: If True, the value is visible but cannot be changed — no
                typing and no popup, from the dropdown button or the entry. It
                suppresses `allow_custom_values`/`enable_search` rather than
                discarding them, so clearing it restores whichever was asked
                for. Distinct from `state='disabled'`, which also dims the
                whole field and drops it out of the tab order.
            show_dropdown_button: If True (default), the dropdown button is shown. This option is
                ignored if custom values are allowed.
            dropdown_button_icon: The icon to display on the dropdown button.
            enable_search: If True, allows typing in the entry to filter the popup list.
                When combined with allow_custom_values=False, the first filtered item is selected
                when the popup closes. With allow_custom_values=True, any typed value is kept.
            group_by: Name of an option field to cluster the popup rows under
                non-selectable group headers (e.g. `'category'`). The field is
                read from each option's flat record, so it may be any carried bag
                key (or `'text'`/`'value'`). Groups appear in first-appearance
                order; options missing the field render headerless. Grouping is
                presentational only — `value`/`selection` are unaffected. None
                (default) renders a flat list.
            max_visible_items: Approximate number of option rows the popup shows
                before it scrolls (height is `max_visible_items * row_height`).
                Group headers and separators consume some of that budget, so the
                count is approximate. None (default) uses the built-in cap.

        Other Parameters:
            allow_blank: If True, empty input is allowed.
            accent: Accent token for styling the focus ring and active border.
            value_format: ICU format pattern for parsing/formatting.
            font: Font for text display.
            foreground: Text color.
            initial_focus: If True, widget receives focus when created.
            justify: Text justification ('left', 'center', 'right').
            show_message: If True, displays message text below the field.
            padding: Padding around the entry widget.
            state: The widget state ('normal', 'disabled', 'readonly').
            textvariable: Tkinter Variable to link with the entry text.
                See [tkinter Variables](https://docs.python.org/3/library/tkinter.html#tkinter-variables).
            textsignal: Signal object for reactive text updates.
            width: Width of the entry in characters.
            required: If True, field cannot be empty.
        """
        # On select, readonly means the popup does not open and no typing, but allow_custom_values by itself
        # without readonly just means standard combobox behavior.
        #
        # Every input the interaction state is derived from is set BEFORE
        # `super().__init__()`, because Field's constructor calls
        # `_sync_addon_state()`, which this class overrides to read them.
        self._readonly = readonly
        self._search_enabled = enable_search
        # Localization mode for option display (entry face + popup rows). None
        # defers to the app's localize_mode; False keeps the raw labels.
        self._localize = kwargs.pop('localize', None)
        # Normalize options once. The maps only decouple an option's *display
        # text* from its *value*; the entry keeps owning the raw value (so
        # `value_format` parsing, e.g. TimeField's time objects, is preserved).
        # When localization is active the display text is the translated label,
        # so a plain option is treated like a decoupled one (display != value).
        self._records = normalize_options(items)
        self._allow_custom_values = allow_custom_values
        self._rebuild_option_maps()

        # Forward an explicit localize mode to Field so the label/message follow
        # it too; when unset, Field keeps its own 'auto' default.
        if self._localize is not None:
            kwargs['localize'] = self._localize

        # Seed the entry with the display form of the initial value.
        super().__init__(master, value=self._resolve_display(value), label=label, message=message, **kwargs)

        # Decode the entry's LIVE text into value-space before rules see it. A
        # decoupled option shows a label ("United States") whose value ("US") is
        # what a rule means, so validating the label would reject every valid
        # selection. Keep the part's own live parse as the fallback: it reads
        # what is currently typed, which is what key/blur triggers must judge.
        self._entry_live_validation_value = self._entry._get_validation_value
        self._entry._get_validation_value = self._validation_value

        # Re-translate the displayed text + option maps on a live locale switch.
        bind_locale_refresh(self._on_locale_changed_refresh)

        self._group_by = group_by
        self._max_visible_items = max_visible_items
        self._popup_open = False
        self._popup_state = None
        self._dropdown_button_icon = dropdown_button_icon or 'chevron-down'
        self._popup_frame = None
        self._popup_inner = None
        self._item_labels = []
        self._group_headers = []

        # A typeable entry is the only way the popup can lose an entrance: a
        # click there has to place a text cursor rather than open the list, so
        # the button becomes the sole way in. `show_dropdown_button=False` is
        # honored only while the entry is NOT typeable.
        #
        # This decision is made ONCE, here. A later `configure()` that turns
        # typing on does NOT insert a button the caller asked not to build.
        if self._entry_is_typeable() or show_dropdown_button:
            self._insert_dropdown_button()

        # Bind click-to-open unconditionally and gate it inside the handler.
        # Binding on the transition instead would mean unbinding on the way
        # back, and a released tkinter binding name is reused immediately, so a
        # deferred unbind can delete a different, live binding.
        self.entry_widget.bind('<Button-1>', self._on_entry_click, add='+')

        self._apply_interaction_state()

    # ----- Interaction state: typing, popup, dropdown button -----

    def _entry_is_typeable(self) -> bool:
        """Whether the user may type into the entry.

        Read-only SUPPRESSES free typing rather than discarding it, so clearing
        it restores whatever `allow_custom_values`/`enable_search` asked for
        instead of falling back to a plain select.
        """
        if self._readonly:
            return False
        return bool(self._allow_custom_values or self._search_enabled)

    def _popup_allowed(self) -> bool:
        """Whether the option list may open, from either entrance."""
        if self._readonly:
            return False
        return not self.entry_widget.instate(['disabled'])

    def _insert_dropdown_button(self) -> None:
        """Add the dropdown addon, marked read-only safe.

        `active_when_readonly=True` stops `Field` dimming it for the ttk
        `readonly` state, which on a select only means "no free typing" and is
        the default. Dimming for a genuine read-only select is applied in
        `_sync_addon_state` instead, off `_readonly`.
        """
        self.insert_addon(
            Button,
            position="after",
            name="dropdown",
            icon=self._dropdown_button_icon,
            icon_only=True,
            command=self._on_dropdown_click,
            active_when_readonly=True,
        )

    def _apply_interaction_state(self) -> None:
        """Recompute everything derived from readonly / custom values / search.

        The ttk `readonly` state is an output of this method, never storage.
        It doubles as the widget's own "no free typing" flag, so writing it
        from anywhere else silently overwrites a caller's `read_only`.
        """
        typeable = self._entry_is_typeable()
        self.entry_widget.state(['!readonly'] if typeable else ['readonly'])

        # Only a click that actually opens the list should advertise itself.
        if typeable or not self._popup_allowed():
            self.entry_widget.configure(cursor='')
        else:
            self.entry_widget.configure(cursor='hand2')

        self._sync_addon_state()

    def _sync_addon_state(self, event: Any = None) -> None:
        """Match the addons to the field state, then apply the read-only rule.

        `Field` dims every addon while the entry is `readonly`, assuming an
        addon mutates the value. Here `readonly` is also how "no free typing"
        is expressed and the dropdown is the primary interaction, so it opts
        out via `active_when_readonly` and is dimmed from here on the real
        read-only flag instead.
        """
        super()._sync_addon_state(event)
        button = self._addons.get('dropdown')
        if button is None:
            return
        try:
            button.configure(state='!disabled' if self._popup_allowed() else 'disabled')
        except TclError:
            pass

    # ----- Option normalization + value<->text mapping -----

    def _effective_localize(self, item_mode: Any = None) -> Any:
        """Resolve the active localize mode, deferring to the app when unset.

        A per-option `item_mode` (its `localize` bag key) wins; then the
        widget-level mode; then the app's `localize_mode`.
        """
        if item_mode is not None:
            return item_mode
        if self._localize is not None:
            return self._localize
        try:
            from bootstack._runtime.app import get_app_settings
            return get_app_settings().localize_mode
        except Exception:
            return 'auto'

    def _display_text(self, raw: str, item_mode: Any = None) -> str:
        """Map a raw option label to its display text under the active mode.

        Returns the label unchanged when localization is off or no translation
        is registered; otherwise the catalog translation.
        """
        if not raw:
            return raw
        if self._effective_localize(item_mode) is False:
            return raw
        try:
            from bootstack.i18n import MessageCatalog
            return MessageCatalog.translate(raw) or raw
        except Exception:
            return raw

    def _record_display(self, rec) -> str:
        """The display text for one option record (honoring its localize key)."""
        return self._display_text(rec.text, rec.extras.get('localize'))

    def _rebuild_option_maps(self) -> None:
        """Rebuild displaytext<->value lookups from the current records.

        Maps are keyed on each option's *display* text (the translated label
        when localization is active), so the entry's shown text round-trips to
        the option value. Duplicate display texts keep the first value;
        duplicate values keep the first text. Popup selection resolves by the
        chosen row's record, so duplicate texts with distinct values still
        select correctly from the list — only the `value` setter (which keys on
        value) is affected by duplicates.
        """
        self._value_by_text: dict[str, Any] = {}
        self._text_by_value: dict[Any, str] = {}
        # A retired value registered by `_resolve_display` lives only in these
        # maps, so rebuilding from the records drops it — a new option list
        # supersedes whatever the field was holding.
        self._retired_text: str | None = None
        for rec in self._records:
            display = self._record_display(rec)
            self._value_by_text.setdefault(display, rec.value)
            try:
                self._text_by_value.setdefault(rec.value, display)
            except TypeError:
                pass  # unhashable value — no reverse map; popup selection still works

    def _on_locale_changed_refresh(self, _event=None) -> None:
        """Re-translate the displayed label on a live locale change.

        Maps the currently-shown text back to its option value under the OLD
        maps, rebuilds the maps with the new translations, then re-displays that
        option's new label — only when it actually changed. A custom/typed value
        (one not backed by an option, e.g. a `TimeEntry` interval) is left
        untouched, so nothing is reformatted or re-emitted for it.
        """
        current_text = self.entry_widget.get()
        value = self._value_by_text.get(current_text) if current_text else None
        retired = self._retired_text
        self._rebuild_option_maps()
        if retired is not None and retired == current_text:
            # Rebuilding drops the registration for a value that is not in the
            # list, but a translation change does not retire a value the field
            # is still holding — re-register it so it keeps its own type.
            self._register_retired_value(value)
        if value is None:
            return
        new_display = self._text_by_value.get(value, current_text)
        if new_display != current_text:
            self._set_display_text_silently(new_display)

    def _set_display_text_silently(self, text: str) -> None:
        """Replace the entry's displayed text without emitting `<<Change>>`."""
        is_readonly = self.entry_widget.instate(['readonly'])
        if is_readonly:
            self.entry_widget.state(['!readonly'])
        # Field's value setter is programmatic (no emit); display-only here.
        Field.value.fset(self, text)
        if is_readonly:
            self.entry_widget.state(['readonly'])

    def _resolve_display(self, value: Any) -> Any:
        """Map a value-space value to what the entry should hold.

        The entry owns the raw value <-> display text mapping (via
        `value_format`); the option map only kicks in to decouple an option's
        display text from its value:

        - None/empty -> the value itself (the entry clears).
        - A decoupled option (its text differs from its value) -> the option's
          display text, which the entry shows verbatim.
        - A known plain option, a custom value, or a typed value (e.g. a
          `datetime.time`) -> the value itself, so the entry's `value_format`
          parses/formats it.
        - An unknown value -> the value itself. A fixed option list constrains
          what a *user* can pick; it is not a schema for the data the program
          supplies. A stored record whose value has since left the list still
          displays, rather than crashing the editor that opened it. The value
          is shown but never added to the list, so it cannot be picked again
          once changed. Use a `'custom'` validation rule to report one.

        The entry holds text, so every value is coerced to a string on the way
        in and decoded back through the display-text map on the way out. A
        retired value has no option to decode from, so it is registered under
        its own coerced text — otherwise it would come back as that string
        instead of, say, the `int` it was.
        """
        # Whatever was registered describes the OLD value; drop it first so a
        # single registration always tracks what the field currently holds.
        self._clear_retired_value()
        if value is None or value == "":
            return value
        try:
            if value in self._text_by_value:
                text = self._text_by_value[value]
                return text if text != value else value
        except TypeError:
            pass
        self._register_retired_value(value)
        return value

    def _validation_value(self) -> Any:
        """The value validation rules run against — decoded, not the label shown.

        Reads the text currently in the entry (not the last committed value) so
        a key or blur trigger judges what the user is actually typing, then maps
        it back to the option's value when it names one.
        """
        text = self.entry_widget.get()
        if text in self._value_by_text and self._value_by_text[text] != text:
            return self._value_by_text[text]
        return self._decode_custom_text(text, self._entry_live_validation_value)

    def _numeric_option_kind(self):
        """`int` or `float` when every option value shares that type, else None."""
        # type(), not isinstance: bool never reads as int here, so a bool option
        # list falls out as "not numeric" without a special case.
        kinds = {type(rec.value) for rec in self._records}
        if len(kinds) != 1:
            return None
        kind = kinds.pop()
        return kind if kind in (int, float) else None

    def _decode_custom_text(self, text, fallback):
        """Decode text that names no option: the options' own type when they share one.

        A value typed by the user arrives as text with nothing to parse it,
        while one assigned from code arrives already typed. When every option
        value is an `int`, or every one a `float`, numeric text is parsed to
        that type so both routes agree. Anything else — a mixed or empty
        list, `str` or `bool` options, text that is not a number, an entry
        that parses through its own `value_format` — is handed to `fallback`,
        which is what the entry reported before.

        A whole-number `float` narrows to `int` for `int` options; `'6.5'`
        against `int` options stays `6.5` rather than being truncated.
        """
        if self.entry_widget._value_format is not None:
            return fallback()
        if getattr(self.entry_widget, "_showing_placeholder", False):
            return fallback()
        kind = self._numeric_option_kind()
        if kind is None:
            return fallback()
        try:
            parsed = self.entry_widget._fmt.parse(text, "decimal")
        except ValueError:
            return fallback()
        if parsed is None:
            return fallback()
        if kind is int and not parsed.is_integer():
            return parsed
        return kind(parsed)

    def _register_retired_value(self, value: Any) -> None:
        """Make a value that is not in the option list decodable.

        Keyed on the text the entry will actually show. A display that already
        belongs to an option is left alone: two different values rendering the
        same text are indistinguishable to the widget *and* to the user, so the
        option wins rather than being shadowed by a stale registration.
        """
        text = str(value)
        if text in self._value_by_text:
            return
        self._retired_text = text
        self._value_by_text[text] = value

    def _clear_retired_value(self) -> None:
        """Drop a previously registered retired value, if any.

        Called before registering another and whenever the user picks from the
        list, so a stale registration can never hijack a real option.
        """
        text = getattr(self, "_retired_text", None)
        if text is not None:
            self._value_by_text.pop(text, None)
            self._retired_text = None

    def _on_dropdown_click(self):
        """Handle dropdown button click by focusing entry then showing popup."""
        if not self._popup_allowed():
            return
        self.entry_widget.focus_set()
        self._show_selection_options()

    def _on_entry_click(self, _event: Any = None) -> None:
        """Open the list when a click on the entry cannot mean anything else.

        Bound for the widget's whole life and gated here, because a typeable
        entry has to place a text cursor instead — and rebinding on every
        transition risks deleting a recycled binding name (#392).
        """
        if self._entry_is_typeable() or not self._popup_allowed():
            return
        self.after_idle(self._show_selection_options)

    def _show_selection_options(self):
        """Create and display the popup list of selectable items."""
        if not self._records or self._popup_open:
            return
        # Both entrances gate on this too; it is repeated here so no future
        # caller can reach the popup around them.
        if not self._popup_allowed():
            return

        self._popup_open = True
        self.update_idletasks()

        # Create popup toplevel
        toplevel = self._create_popup_toplevel()

        # Create tracking variables for popup state
        popup_state = {
            'item_was_selected': False,
            'popup_closed': False,
            'first_filtered_item': None,
            'entry_focus_handler': None,
            'key_bindings': [],
            # Set once the rows exist — grouping can reorder them, so the
            # initial highlight is computed against render order (see below).
            'highlighted_index': 0,
        }

        # Setup close handler
        def close_popup(event=None):
            self._close_popup(toplevel, popup_state)

        self._popup_state = popup_state

        # Create popup content frame with items
        self._popup_frame = self._create_popup_frame(toplevel, popup_state)
        popup_state['highlighted_index'] = self._initial_highlight_index()

        # Shrink popup to fit content (still withdrawn — resize is invisible)
        self._fit_popup_height(toplevel)

        # Setup event bindings based on mode
        self._setup_popup_bindings(toplevel, popup_state, close_popup)

        # Show popup and set focus
        toplevel.deiconify()
        toplevel.lift()

        # Scroll to the selected item.  Two after_idle calls are needed: the first
        # lets Tkinter process the deiconify/pack events; the second runs once the
        # canvas has finished computing button positions so winfo_y() is accurate.
        idx = popup_state['highlighted_index']
        self.after_idle(lambda: self.after_idle(
            lambda: self._update_highlight(popup_state, idx)
        ))

        if self._search_enabled:
            self.entry_widget.focus_force()
            self.entry_widget.icursor('end')
        else:
            toplevel.focus_force()

    def _compute_popup_position(self, height: int) -> tuple[int, int, int]:
        """Return (x, y, width) for a popup of the given height.

        Flips above the entry when there isn't enough room below — matches
        Tk's combobox PlacePopdown behavior.
        """
        x = self.winfo_rootx() + (1 if self._search_enabled else 3)
        gap_below = 8 if self._search_enabled else 5
        gap_above = 4 if self._search_enabled else 1
        entry_top = self.entry_widget.winfo_rooty()
        entry_bottom = entry_top + self.entry_widget.winfo_height()
        # Clamp to a sane minimum so opening the popup before the field has been
        # laid out (winfo_width() == 1) can't produce a negative geometry.
        width = max(self.winfo_width() - (2 if self._search_enabled else 6), 1)
        screen_h = self.winfo_screenheight()
        if entry_bottom + gap_below + height > screen_h and entry_top - gap_above - height >= 0:
            y = entry_top - gap_above - height
        else:
            y = entry_bottom + gap_below
        return x, y, width

    def _popup_max_height(self, item_h: int = None) -> int:
        """Maximum popup height in px before it scrolls.

        `max_visible_items` (when set) caps the popup at roughly that many option
        rows — `n * row_height` plus a little chrome overhead. Before any row
        exists a nominal row height is assumed; `_fit_popup_height` recomputes
        with the measured height. Falls back to the built-in `_POPUP_MAX_HEIGHT`.
        """
        if self._max_visible_items:
            return self._max_visible_items * (item_h or 30) + 8
        return self._POPUP_MAX_HEIGHT

    def _create_popup_toplevel(self):
        """Create the popup toplevel window (withdrawn, provisional max-height size)."""
        max_h = self._popup_max_height()
        x, y, width = self._compute_popup_position(max_h)

        # The base_window.py warning about overrideredirect on Aqua applies
        # to full app windows that combine it with grab/transient semantics;
        # this popup uses neither (it dismisses via a root <Button-1>
        # binding), so overrideredirect is safe here and matches Tk's own
        # ttk::combobox::PlacePopdown approach for Mac popdowns.
        toplevel = Toplevel(self)
        toplevel.withdraw()
        toplevel.overrideredirect(True)
        toplevel.attributes('-topmost', True)
        toplevel.minsize(width, 0)
        toplevel.maxsize(width * 2, max_h)
        toplevel.geometry(f"{width}x{max_h}+{x}+{y}")
        return toplevel

    def _fit_popup_height(self, toplevel):
        """Shrink the popup to fit its content, up to the max popup height.

        Called after the popup frame is built but before deiconify, so the
        window is still withdrawn and the resize is invisible.
        """
        toplevel.update_idletasks()

        item_h = self._item_labels[0].winfo_reqheight() if self._item_labels else 32
        # Measure the packed content directly so group headers (which are not in
        # _item_labels) are included; fall back to a per-row estimate.
        if self._popup_inner is not None and self._popup_inner.winfo_exists():
            self._popup_inner.update_idletasks()
            content_h = self._popup_inner.winfo_reqheight() + 8
        else:
            content_h = len(self._item_labels) * item_h + 8
        # 8px overhead: outer_frame border (2px each side) + padding (3px each side)
        cap = self._popup_max_height(item_h)
        actual_h = max(min(content_h, cap), item_h)

        x, y, width = self._compute_popup_position(actual_h)
        toplevel.maxsize(width * 2, max(cap, actual_h))
        toplevel.geometry(f"{width}x{actual_h}+{x}+{y}")

    def _create_popup_frame(self, toplevel, popup_state):
        """Create popup frame with scrollable item list."""
        # Outer frame with border and padding — match the entry's input
        # surface so the popup fill blends with the field background.
        outer_frame = Frame(toplevel, padding=3, show_border=True, surface='content')
        outer_frame.pack(fill='both', expand=True)

        # Create scrollview inside the outer frame
        scrollview = ScrollView(
            outer_frame,
            scroll_direction='vertical',
            scrollbar_visibility='always',
            scrollbar_variant='thin',
            surface='content',
        )
        scrollview.pack(fill='both', expand=True)

        # Create inner frame for items
        inner_frame = Frame(scrollview)
        scrollview.add(inner_frame)
        self._popup_inner = inner_frame

        # Make inner frame fill the canvas width
        def on_canvas_configure(event):
            scrollview.canvas.itemconfig(scrollview._window_id, width=event.width - 2)
        scrollview.canvas.bind('<Configure>', on_canvas_configure, add='+')

        # Expand scrollregion to include vertical padding so content doesn't clip borders
        def on_inner_frame_configure(event):
            bbox = scrollview.canvas.bbox('all')
            if bbox:
                x0, y0, x1, y1 = bbox
                padding_y = 1
                scrollview.canvas.configure(scrollregion=(x0, y0 - padding_y, x1, y1 + padding_y))
        inner_frame.bind('<Configure>', on_inner_frame_configure, add='+')

        self._item_labels = []
        self._group_headers = []
        self._popup_rows = []
        current_text = self.entry_widget.get()

        # Get accent from Field's _accent attribute, fallback to primary if None
        accent = getattr(self, '_accent', None) or 'primary'

        def pack_row(row, **kw):
            # Pack a popup row and remember its pack options, so search re-packs
            # (which forget then re-pack) preserve per-row spacing.
            kw.setdefault('fill', 'x')
            row._pack_kw = kw
            row.pack(**kw)
            self._popup_rows.append(row)

        # Cluster rows by the grouping field (a no-op single bucket when
        # group_by is None). A named group gets a bold header, preceded by a
        # separator except at the very top. Option buttons keep their
        # render-order slot in _item_labels so the existing nav/search/highlight
        # indexing is unchanged. Headers and separators are non-selectable.
        i = 0
        for group_label, recs in cluster_records(self._records, self._group_by):
            header_widgets = []
            if group_label is not None:
                if self._popup_rows:  # not the first row — divide from above
                    sep = Separator(inner_frame, orient='horizontal')
                    sep._is_separator = True
                    pack_row(sep, pady=(5, 2))
                    header_widgets.append(sep)
                header = self._create_group_header(inner_frame, group_label)
                pack_row(header)
                header_widgets.append(header)
            group_buttons = []

            for rec in recs:
                icon, disabled = option_display(rec)
                # Translate the row label once (honoring a per-option localize
                # key); pass localize=False so the Button shows it verbatim and
                # the entry/search/value all agree on the same display text.
                display = self._record_display(rec)
                btn_kwargs = {}
                if icon is not None:
                    btn_kwargs['icon'] = icon
                    if option_is_icon_only(rec):
                        btn_kwargs['icon_only'] = True
                btn = Button(
                    inner_frame,
                    text=display,
                    localize=False,
                    accent=accent,
                    variant='selectbox_item',
                    takefocus=False,
                    command=lambda v=rec.value: self._on_item_click(v, toplevel, popup_state),
                    **btn_kwargs,
                )
                pack_row(btn)

                # Store the option's value (for selection) and display text (for
                # filtering — search matches what the user sees).
                btn._item_value = rec.value
                btn._item_text = display
                btn._item_index = i
                btn._item_disabled = disabled
                # When highlighted, scroll to reveal the group's header/separator
                # above the button (not just the button) so the section heading
                # stays on screen.
                btn._reveal_top = header_widgets[0] if header_widgets else btn
                i += 1

                # A disabled option is dimmed and cannot be chosen — clicking it
                # does nothing (ttk blocks the command) and it is skipped by the
                # keyboard navigation and search auto-select below.
                if disabled:
                    btn.state(['disabled'])
                # Apply selected state if this row matches the displayed text
                if display == current_text:
                    btn.state(['selected'])

                self._item_labels.append(btn)
                group_buttons.append(btn)

            if header_widgets:
                self._group_headers.append((header_widgets, group_buttons))

        return scrollview

    def _repack_popup_rows(self, is_visible):
        """Re-pack popup rows in canonical render order, hiding filtered ones.

        Forgets every row then re-packs the visible ones in their original
        order, so a row that reappears after being filtered out lands back in
        its correct slot (rather than at the end, which a bare `pack()` of a
        previously-forgotten widget would do). The forget/pack pass is coalesced
        at idle, so there is no visible flicker.

        Args:
            is_visible: Predicate called with each row widget; truthy keeps it.
        """
        for row in self._popup_rows:
            row.pack_forget()
        seen_content = False
        for row in self._popup_rows:
            if not is_visible(row):
                continue
            is_sep = getattr(row, '_is_separator', False)
            if is_sep and not seen_content:
                continue  # a divider with nothing visible above it — drop it
            row.pack(**getattr(row, '_pack_kw', {'fill': 'x'}))
            seen_content = seen_content or not is_sep

    def _create_group_header(self, parent, text):
        """Create a non-selectable group-header label for the popup.

        Rendered in the option rows' font, bold, and verbatim — the group value
        is never transformed, so `selection`/`group_by` keep the original text.
        """
        return Label(parent, text=str(text), font='body[bold]', anchor='w', padding=(8, 4, 4, 3))

    def _initial_highlight_index(self) -> int:
        """Render-order index of the row to highlight when the popup opens.

        The currently-selected option when it is present and enabled, otherwise
        the first enabled option. Computed against `_item_labels` (render order)
        so it stays correct when grouping reorders rows.
        """
        selected = self.value
        first_enabled = None
        for idx, btn in enumerate(self._item_labels):
            if getattr(btn, '_item_disabled', False):
                continue
            if first_enabled is None:
                first_enabled = idx
            if btn._item_value == selected:
                return idx
        return first_enabled if first_enabled is not None else 0

    def _on_item_click(self, value, toplevel, popup_state):
        """Handle click on item."""
        popup_state['item_was_selected'] = True
        self._set_selected_value(value, toplevel, popup_state)

    def _first_enabled_index(self) -> int:
        """Index of the first non-disabled option, or 0 if all are disabled."""
        return next(
            (i for i, rec in enumerate(self._records) if not option_display(rec)[1]),
            0,
        )

    def _step_highlight(self, popup_state, step):
        """Move the highlight by `step`, skipping disabled rows.

        Stops at the first non-disabled visible row in the given direction;
        keeps the current highlight when the edge is reached.
        """
        visible_buttons = [btn for btn in self._item_labels if btn.winfo_manager()]
        if not visible_buttons:
            return
        idx = popup_state['highlighted_index']
        n = len(visible_buttons)
        while True:
            idx += step
            if idx < 0 or idx >= n:
                return  # reached the edge — keep the current highlight
            if not getattr(visible_buttons[idx], '_item_disabled', False):
                self._update_highlight(popup_state, idx)
                return

    def _update_highlight(self, popup_state, new_index):
        """Update the highlighted item in the popup."""
        visible_buttons = [btn for btn in self._item_labels if btn.winfo_manager()]
        if not visible_buttons:
            return

        # Clamp index to valid range
        new_index = max(0, min(new_index, len(visible_buttons) - 1))
        old_index = popup_state['highlighted_index']

        # Remove highlight from old button
        if 0 <= old_index < len(visible_buttons):
            visible_buttons[old_index].state(['!selected'])

        # Add highlight to new button
        visible_buttons[new_index].state(['selected'])
        popup_state['highlighted_index'] = new_index

        # Scroll to make highlighted item visible
        btn = visible_buttons[new_index]
        if self._popup_frame and self._popup_frame.winfo_exists():
            self._popup_frame.canvas.update_idletasks()
            # Get button position relative to canvas
            btn_y = btn.winfo_y()
            btn_height = btn.winfo_height()
            canvas_height = self._popup_frame.canvas.winfo_height()

            # Scroll if needed
            scroll_top = self._popup_frame.canvas.canvasy(0)
            scroll_bottom = scroll_top + canvas_height

            # When scrolling up, reveal the group's header/separator above the
            # button (not just the button) so the section heading stays visible.
            reveal = getattr(btn, '_reveal_top', None) or btn
            reveal_y = reveal.winfo_y()

            if reveal_y < scroll_top:
                self._popup_frame.canvas.yview_moveto(reveal_y / self._popup_frame.canvas.bbox('all')[3])
            elif btn_y + btn_height > scroll_bottom:
                target = (btn_y + btn_height - canvas_height) / self._popup_frame.canvas.bbox('all')[3]
                self._popup_frame.canvas.yview_moveto(target)

    def _setup_popup_bindings(self, toplevel, popup_state, close_popup):
        """Setup all event bindings for the popup."""
        # Escape always closes
        toplevel.bind("<Escape>", close_popup)

        # Arrow key navigation (skips disabled rows)
        def on_arrow_down(event):
            self._step_highlight(popup_state, 1)
            return 'break'

        def on_arrow_up(event):
            self._step_highlight(popup_state, -1)
            return 'break'

        def on_enter(event):
            visible_buttons = [btn for btn in self._item_labels if btn.winfo_manager()]
            idx = popup_state['highlighted_index']
            if 0 <= idx < len(visible_buttons):
                btn = visible_buttons[idx]
                if getattr(btn, '_item_disabled', False):
                    return 'break'  # a disabled row can't be chosen
                popup_state['item_was_selected'] = True
                self._set_selected_value(btn._item_value, toplevel, popup_state)
            return 'break'

        toplevel.bind("<Down>", on_arrow_down)
        toplevel.bind("<Up>", on_arrow_up)
        toplevel.bind("<Return>", on_enter)

        # Also bind to entry widget for search mode
        if self._search_enabled:
            self._setup_search_bindings(toplevel, popup_state, close_popup)
            entry_down = self.entry_widget.bind('<Down>', on_arrow_down, add='+')
            entry_up = self.entry_widget.bind('<Up>', on_arrow_up, add='+')
            entry_enter = self.entry_widget.bind('<Return>', on_enter, add='+')
            popup_state['key_bindings'].append(('<Down>', entry_down))
            popup_state['key_bindings'].append(('<Up>', entry_up))
            popup_state['key_bindings'].append(('<Return>', entry_enter))
        else:
            toplevel.bind(
                "<FocusOut>",
                lambda e: defer_while_pressed(toplevel, close_popup, toplevel.focus_force)
                or close_popup(),
            )
        track_popup_press(toplevel)

        # Initial highlight state is applied after deiconify (see _show_selection_options)

    def _apply_search_filter(self, popup_state):
        """Filter the popup rows to those matching the entry text.

        Shows option buttons whose display text contains the (case-insensitive)
        search text; a group's header and separator show only while the group
        has a visible option. The first enabled match drives the auto-select
        target and the reset highlight. A no-op when the text is unchanged or the
        popup is gone.
        """
        if popup_state['popup_closed'] or not self._popup_frame or not self._popup_frame.winfo_exists():
            return

        search_text = self.entry_widget.get().lower()

        # Skip if search text hasn't changed (e.g., arrow key release)
        if search_text == popup_state['last_search_text']:
            return
        popup_state['last_search_text'] = search_text

        # Decide which option buttons match — on the visible TEXT. The first
        # ENABLED match drives auto-select + the reset highlight.
        match = {}
        first_visible = None
        for btn in self._item_labels:
            ok = search_text in btn._item_text.lower()
            match[btn] = ok
            if ok and first_visible is None and not getattr(btn, '_item_disabled', False):
                first_visible = btn

        # A group's header + separator show only while it has a visible option.
        header_visible = {}
        for header_widgets, group_buttons in self._group_headers:
            vis = any(match.get(b, False) for b in group_buttons)
            for w in header_widgets:
                header_visible[w] = vis
        self._repack_popup_rows(
            lambda row: match.get(row, header_visible.get(row, True))
        )

        # Track first filtered item for auto-select (value-space)
        popup_state['first_filtered_item'] = first_visible._item_value if first_visible else None

        # Reset highlight to the first enabled visible item
        visible_buttons = [b for b in self._item_labels if b.winfo_manager()]
        target = next(
            (i for i, b in enumerate(visible_buttons)
             if not getattr(b, '_item_disabled', False)),
            0,
        )
        self._update_highlight(popup_state, target)

    def _setup_search_bindings(self, toplevel, popup_state, close_popup):
        """Setup search-specific event bindings."""
        # Initialize first filtered item (stored in value-space); skip disabled
        # so an auto-select on close never lands on a non-selectable option.
        enabled = [rec for rec in self._records if not option_display(rec)[1]]
        if enabled:
            popup_state['first_filtered_item'] = enabled[0].value
        popup_state['last_search_text'] = self.entry_widget.get().lower()
        # Remember the text the popup opened on: an auto-select at close is only
        # meaningful if the user actually typed a filter.
        popup_state['opened_search_text'] = popup_state['last_search_text']

        # Bind KeyRelease for filtering (delegates to the testable method)
        keyrelease_binding = self.entry_widget.bind(
            '<KeyRelease>', lambda e: self._apply_search_filter(popup_state), add='+'
        )
        popup_state['key_bindings'].append(('<KeyRelease>', keyrelease_binding))

        # Bind Tab to select highlighted item
        def on_tab(event):
            if popup_state['popup_closed']:
                return
            visible_buttons = [btn for btn in self._item_labels if btn.winfo_manager()]
            idx = popup_state['highlighted_index']
            if 0 <= idx < len(visible_buttons):
                btn = visible_buttons[idx]
                if getattr(btn, '_item_disabled', False):
                    return 'break'  # a disabled row can't be chosen
                popup_state['item_was_selected'] = True
                self._set_selected_value(btn._item_value, toplevel, popup_state)
            return 'break'

        tab_binding = self.entry_widget.bind('<Tab>', on_tab)
        popup_state['key_bindings'].append(('<Tab>', tab_binding))

        def _hide_if_app_lost_focus():
            if popup_state['popup_closed']:
                return
            try:
                if toplevel.winfo_viewable() and self.focus_get() is None:
                    close_popup()
            except (TclError, KeyError):  # destroyed; focus_get() raises KeyError for a Tcl-created window
                pass

        def on_entry_focus_out(_event):
            check = lambda: self._root().after_idle(_hide_if_app_lost_focus)
            if not defer_while_pressed(toplevel, check, self.entry_widget.focus_force):
                check()

        focusout_binding = self.entry_widget.bind('<FocusOut>', on_entry_focus_out, add="+")
        popup_state['key_bindings'].append(('<FocusOut>', focusout_binding))

        # Setup click-outside detection
        def on_root_click(event):
            x, y = event.x_root, event.y_root

            # Check if click is inside entry widget
            ex, ey = self.entry_widget.winfo_rootx(), self.entry_widget.winfo_rooty()
            ew, eh = self.entry_widget.winfo_width(), self.entry_widget.winfo_height()
            if ex <= x <= ex + ew and ey <= y <= ey + eh:
                return

            # Check if click is inside toplevel
            if toplevel.winfo_exists():
                tx, ty = toplevel.winfo_rootx(), toplevel.winfo_rooty()
                tw, th = toplevel.winfo_width(), toplevel.winfo_height()
                if tx <= x <= tx + tw and ty <= y <= ty + th:
                    return

            close_popup()

        def bind_click():
            if popup_state['popup_closed']:
                return
            root = self.winfo_toplevel()
            bind_id = root.bind('<Button-1>', on_root_click, add='+')
            popup_state['entry_focus_handler'] = bind_id

        self.after(100, bind_click)

    def _close_popup(self, toplevel, popup_state):
        """Close the popup and cleanup bindings."""
        if popup_state['popup_closed']:
            return

        popup_state['popup_closed'] = True
        self._popup_open = False

        # Unbind handlers
        if popup_state['entry_focus_handler'] is not None and self._search_enabled:
            root = self.winfo_toplevel()
            root.unbind('<Button-1>', popup_state['entry_focus_handler'])

        # Unbind key bindings
        for sequence, funcid in popup_state['key_bindings']:
            self.entry_widget.unbind(sequence, funcid)

        # Destroy toplevel
        if toplevel.winfo_exists():
            toplevel.destroy()

        # Clean up popup references
        self._popup_frame = None
        self._popup_inner = None
        self._item_labels = []
        self._group_headers = []
        self._popup_rows = []
        self._popup_state = None

        # Handle value selection for search mode without custom values
        # A search popup commits its top match when the user typed a filter and
        # dismissed without clicking. Without a filter there is no match to
        # commit, and rewriting the field would silently replace a value the
        # user only opened the list to look at.
        if self._search_enabled and not self._allow_custom_values:
            typed = (popup_state.get('last_search_text')
                     != popup_state.get('opened_search_text'))
            if not popup_state['item_was_selected'] and typed:
                if popup_state['first_filtered_item'] is not None:
                    self._clear_retired_value()
                    self._last_selected_value = popup_state['first_filtered_item']
                    self.value = popup_state['first_filtered_item']

    def _set_selected_value(self, selected_value, toplevel, popup_state):
        """Set the selected value and close the popup."""
        if selected_value is None:
            return

        # The user picked from the list, so any retired value it was holding is
        # gone; drop its registration before it can shadow a real option.
        self._clear_retired_value()
        self._last_selected_value = selected_value
        self.value = selected_value
        self._close_popup(toplevel, popup_state)

    @configure_delegate('items')
    def _delegate_items(self, value: list[Option] = None):
        """Get the normalized option records, or set new options."""
        if value is None:
            return list(self._records)
        else:
            self._records = normalize_options(value)
            self._rebuild_option_maps()
            # Reconcile the displayed selection: if its text is no longer an
            # option (and custom values aren't allowed), clear it.
            if self.entry_widget.get() not in self._value_by_text and not self._allow_custom_values:
                self.value = None
        return None

    @configure_delegate('allow_custom_values')
    def _delegate_allow_custom_values(self, value: bool = None):
        """Get or set whether free-form text entry is allowed."""
        if value is None:
            return self._allow_custom_values
        else:
            self._allow_custom_values = value
            self._apply_interaction_state()
        return None

    @configure_delegate('enable_search')
    def _delegate_enable_search(self, value: bool = None):
        """Get or set whether search filtering is enabled."""
        if value is None:
            return self._search_enabled
        else:
            self._search_enabled = value
            self._apply_interaction_state()
        return None

    @configure_delegate('readonly')
    def _delegate_readonly(self, value: bool = None):
        """Get or set read-only: the value is visible but cannot be changed.

        Distinct from a plain select, which is already untypeable but whose
        list still opens, and from `disabled`, which additionally dims the
        field and drops it out of the tab order.
        """
        if value is None:
            return self._readonly
        self._readonly = bool(value)
        self._apply_interaction_state()
        return None

    @configure_delegate('state')
    def _delegate_state(self, value=None):
        """Apply the field state, then re-derive what read-only owns.

        `Field` writes `readonly`/`normal` straight onto the entry, so
        `state='normal'` — which is what clearing `disabled` sends — would
        otherwise silently clear a read-only select as well.
        """
        result = super()._delegate_state(value)
        if value is not None:
            self._apply_interaction_state()
        return result

    @configure_delegate('group_by')
    def _delegate_group_by(self, value=None):
        """Get or set the option field the popup clusters rows under.

        The change takes effect the next time the popup opens (it is rebuilt on
        each open). Following the configure-delegate convention, `None` reads the
        current field; disable grouping at runtime by setting it to `''`.
        """
        if value is None:
            return self._group_by
        self._group_by = value or None
        return None

    @configure_delegate('max_visible_items')
    def _delegate_max_visible_items(self, value=None):
        """Get or set the approximate visible-row cap before the popup scrolls.

        The change takes effect the next time the popup opens. Following the
        configure-delegate convention, `None` reads the current value; set it to
        `0` to restore the built-in default cap.
        """
        if value is None:
            return self._max_visible_items
        self._max_visible_items = value or None
        return None

    @configure_delegate('value')
    def _delegate_value(self, value=None):
        if value is None:
            return self.value
        self.value = value
        return None

    @property
    def selected_index(self) -> int:
        """Get or set the selected index.

        Returns -1 if nothing is selected (the displayed text matches no
        option). Setting to -1 or None clears the selection.
        """
        text = self.entry_widget.get()
        for i, rec in enumerate(self._records):
            if self._record_display(rec) == text:
                return i
        return -1

    @selected_index.setter
    def selected_index(self, index):
        if index is None or index == -1:
            self.value = None
        elif 0 <= index < len(self._records):
            self.value = self._records[index].value
        else:
            raise IndexError(f"index {index} out of range for {len(self._records)} options")

    @property
    def text(self) -> str:
        """The current display text shown in the field (the formatted string)."""
        return self.entry_widget.get()

    @property
    def selection(self) -> dict | None:
        """The selected option as a full record dict (the data bag), or None.

        Returns the matching option's `{text, value, ...extras}`; None when
        nothing is selected or the current value is a custom/off-list one (not
        one of the options).
        """
        value = self.value
        if value is None:
            return None
        for rec in self._records:
            if rec.value == value:
                return record_to_dict(rec)
        return None

    @property
    def value(self):
        """The selected value, or None when the field is empty.

        For a decoupled option (its display text differs from its value) this
        returns the option's value. A custom value typed by the user takes the
        type the options share when that is `int` or `float`. Otherwise it
        returns the entry's own raw value, so `value_format` parsing — e.g.
        TimeField's `datetime.time` — is preserved.
        """
        text = self.entry_widget.get()
        if text == "":
            return None
        if text in self._value_by_text and self._value_by_text[text] != text:
            return self._value_by_text[text]
        return self._decode_custom_text(text, lambda: Field.value.fget(self))

    @value.setter
    def value(self, value):
        """Select `value`, updating the displayed text and emitting `<<Change>>`.

        A decoupled option shows its text; a plain/typed/custom value is handed
        to the entry, which owns the raw value <-> text formatting. A value that
        is not in the list is displayed as given and is not added to the list.
        """
        prev_value = self.value
        display = self._resolve_display(value)
        is_readonly = self.entry_widget.instate(['readonly'])
        if is_readonly:
            self.entry_widget.state(['!readonly'])
        if display is None or display == "":
            # The entry part's value() setter doesn't reliably clear the field;
            # empty it directly.
            self.entry_widget.delete(0, 'end')
        else:
            # The entry owns raw<->text; setting its value is programmatic (no emit).
            Field.value.fset(self, display)
        if is_readonly:
            self.entry_widget.state(['readonly'])
        new_value = self.value
        if new_value != prev_value:
            self.entry_widget._prev_changed_value = new_value
            if not getattr(self, "_suppress_changed_event", False):
                self.entry_widget.event_generate(
                    '<<Change>>',
                    data=ChangeEvent(
                        value=new_value,
                        prev_value=prev_value,
                        text=self.entry_widget.get(),
                    ),
                    when="tail"
                )

