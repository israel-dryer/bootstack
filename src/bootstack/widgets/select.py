from __future__ import annotations

import tkinter
from typing import overload, Any, Callable, Literal, TYPE_CHECKING

from bootstack.widgets._impl.composites.selectbox import SelectBox as _InternalSelectBox
from bootstack.widgets._core.base import PublicWidgetBase
from bootstack.widgets._core.events import register_widget_events
from bootstack.widgets._core.field_mixin import FieldAddonMixin, ValueSignalMixin
from bootstack.widgets._core.options import record_to_dict
from bootstack.events import ChangeEvent, Subscription, ValidationEvent
from bootstack.streams import Stream
from bootstack.widgets.textfield import _INNER_ENTRY_SEQUENCES
from bootstack.widgets.types import AccentToken, Option, OptionDict, WidgetDensity

if TYPE_CHECKING:
    from bootstack.signals import Signal

_SELECT_EVENTS: dict[str, str] = {
    "change":   "<<Change>>",
    "valid":    "<<Valid>>",
    "invalid":  "<<Invalid>>",
    "validate": "<<Validate>>",
}


class Select(ValueSignalMixin, FieldAddonMixin, PublicWidgetBase):
    """A single-selection dropdown field.

    The options list is the first positional argument. All options are
    keyword-only.

    Args:
        options: Choices presented in the popup. Each item is a plain string,
            a `(text, value)` tuple, or a `{'text': ..., 'value': ...}` dict —
            so an option's displayed label can differ from its stored value.
            A dict option may also carry `'icon'` (a glyph rendered beside the
            row label) and `'disabled'` (when `True` the row is dimmed and
            cannot be chosen); any other keys ride along as carried data on
            `selection`. Defaults to an empty list.
        value: Initially selected value (value-space — matches an option's
            value, not its label).
        signal: Reactive `Signal` two-way bound to the selected value — the
            option's value, not the label shown for it. Seeding it with an
            option's value selects that option and displays its text.
        label: Label displayed above the field.
        message: Hint or helper text displayed below the field.
        required: If `True`, marks the field as required and prevents
            empty submission.
        searchable: If `True`, typing in the field filters the option
            list. Defaults to `False`.
        allow_custom_values: If `True`, users may type values not in
            `options`. A typed value takes the type the option values share:
            when every option value is an `int`, or every one a `float`,
            numeric text is read as that type; otherwise, and for text that
            is not a number, the value is the text as typed. Defaults to
            `False`.
        group_by: Name of an option field to cluster the popup rows under
            non-selectable group headers (e.g. `'category'`). The field is read
            from each option's flat record, so it may be any carried bag key (or
            `'text'`/`'value'`). Groups appear in first-appearance order; an
            option missing the field renders headerless. Grouping is
            presentational only — `value`/`selection` are unaffected. `None`
            (default) renders a flat list.
        max_visible_items: Approximate number of option rows the popup shows
            before it scrolls (height is `max_visible_items * row_height`).
            Group headers and separators consume some of that budget, so the
            count is approximate. `None` (default) uses the built-in cap.
        read_only: If `True`, the value is visible but cannot be changed —
            neither the dropdown arrow nor a click in the field opens the
            option list, and the arrow is dimmed to show it. Takes precedence
            over `searchable` and `allow_custom_values` while set, and restores
            them when cleared. Unlike `disabled`, the field keeps its normal
            appearance and stays in the tab order. Defaults to `False`.
        disabled: If `True`, field is fully non-interactive and dimmed.
        width: Width in character units.
        accent: Accent token applied to the focus ring.
        density: Padding density.
        localize: Whether option labels (in the popup and the selected label
            shown in the field) are translated through the catalog — `True`,
            `False`, or `'auto'` (translate when a translation is registered,
            otherwise show the literal). Defaults to the app's `localize_mode`.
            Set `False` to keep proper nouns untranslated; override a single
            option with its `localize` key. When searching is enabled, search
            matches the displayed (translated) labels.
        parent: Explicit parent widget. If omitted, the current
            context-stack container is used.
        **kwargs: Layout placement options applied by the parent container —
            `grow`, `horizontal`, `vertical`, `margin`, and in a `Grid`
            `row`, `column`, `rowspan`, `columnspan`.
            See :doc:`/tasks/layout`.
    """

    # A Select's value kind comes from its OPTIONS, not from the widget, so
    # there is no kind to gate rules on. `SelectBox._validation_value` decodes
    # the displayed label back to the option's value before a rule sees it, so
    # a decoupled option list hands the rule that option's real object -- and a
    # `range` rule over numeric or date option values works. Declaring the
    # mixin's `'text'` default here would reject it at attach time and break
    # code that runs today; measured both ways.
    _VALIDATION_KIND: str | None = None

    def __init__(
        self,
        options: list[Option] | None = None,
        *,
        value: Any = None,
        signal: "Signal | None" = None,
        label: str | None = None,
        message: str | None = None,
        required: bool = False,
        searchable: bool = False,
        allow_custom_values: bool = False,
        group_by: str | None = None,
        max_visible_items: int | None = None,
        read_only: bool = False,
        disabled: bool = False,
        width: int | None = None,
        accent: AccentToken | str | None = None,
        density: WidgetDensity | None = None,
        localize: bool | Literal['auto'] | None = None,
        parent: Any = None,
        **kwargs: Any,
    ) -> None:
        self._parent = self._resolve_parent(parent)
        # Must stay ABOVE the split, which rejects leftovers generically.
        bad = next((k for k in ("text_signal", "textsignal") if k in kwargs), None)
        if bad:
            raise TypeError(
                f"Select does not accept '{bad}=' — a select binds the "
                "option's value, not the label shown for it. Use signal= with a "
                "Signal seeded from an option's value (e.g. Signal('2'))."
            )
        layout_kw = self._split_layout_kwargs(kwargs)
        tk_master = self._parent._child_master() if self._parent else None

        internal_kwargs: dict[str, Any] = {
            "items":               options or [],
            "enable_search":       searchable,
            "allow_custom_values": allow_custom_values,
            "group_by":            group_by,
            "max_visible_items":   max_visible_items,
            "readonly": read_only
        }
        if value is not None:
            internal_kwargs["value"] = value
        if label is not None:
            internal_kwargs["label"] = label
        if message is not None:
            internal_kwargs["message"] = message
        if required:
            internal_kwargs["required"] = True
        if disabled:
            internal_kwargs["state"] = "disabled"
        if width is not None:
            internal_kwargs["width"] = width
        if accent is not None:
            internal_kwargs["accent"] = accent
        if density is not None:
            internal_kwargs["density"] = density
        if localize is not None:
            internal_kwargs["localize"] = localize

        self._internal = _InternalSelectBox(tk_master, **internal_kwargs)
        self._attach_to_parent(layout_kw)

        # Bind through the `value` property, never as the entry's textvariable
        # (#458). The property is the only path that maps the value to the
        # option's display text, keeps the entry's committed value in step, and
        # emits <<Change>>; attaching the Signal's variable directly bypasses
        # all three, so the field showed one option while reporting another.
        if signal is not None:
            # Seeding is not a change. The mixin seeds by assigning `value`,
            # which would emit <<Change>> during construction — `value=` does
            # not, and a handler bound right after the constructor still sees it
            # because the event is queued and dispatched once the loop turns.
            # Suppress the seed only; every later write emits normally.
            self._internal._suppress_changed_event = True
            try:
                self._bind_value_signal(signal)
            finally:
                self._internal._suppress_changed_event = False

    # ----- Validation -----

    def validate(self) -> bool:
        """Run validation rules against the current selection.

        Rules run against the selected `value`, not the label shown for it, so
        a rule on a decoupled option list sees `'US'` rather than
        `'United States'`. A value outside the option list is displayed rather
        than rejected, so a `custom` rule is how you report one.

        Returns:
            `True` if all rules pass, `False` otherwise.
        """
        entry = self._internal._entry
        return entry.validate(entry._get_validation_value(), trigger="manual")

    # ----- Event routing -----

    def _entry_widget(self) -> tkinter.Misc:
        return self._internal._entry

    def _event_target(self, sequence: str) -> tkinter.Misc:
        """Route the entry-editing events to the inner entry, not the frame."""
        if sequence in _INNER_ENTRY_SEQUENCES:
            return self._entry_widget()
        return self._internal

    # ----- Properties -----

    @property
    def value(self) -> Any:
        """The currently selected value, or `None` if unselected.

        This is the option's *value* (value-space). For the displayed label, see
        `text`.
        """
        return self._internal.value

    @value.setter
    def value(self, v: Any) -> None:
        self._internal.value = v
        # The mixin's on_change sync only fires on a user commit, so a
        # programmatic set would otherwise leave a bound signal stale. Read the
        # value back rather than echoing `v` — an off-list value is displayed
        # as given, and the getter is what decodes the option's text.
        self._sync_value_set(self.value)

    @property
    def text(self) -> str:
        """The label currently shown in the field — the selected option's text.

        Read-only; the complement of `value` (the selection's value). Assign to
        `value` to change the selection.
        """
        return self._internal.text

    @property
    def selection(self) -> dict | None:
        """The selected option as a full record dict — the data bag — or `None`.

        `{'text': ..., 'value': ..., ...any extra keys}`, indexed by key like
        any record. `None` when nothing is selected or the value is a custom
        off-list one. Read-only.
        """
        return self._internal.selection

    @property
    def options(self) -> list[OptionDict]:
        """The available options as normalized `{'text', 'value'}` records.

        Assigning a new list rebuilds the popup. Accepts the same `Option`
        forms as the constructor (strings, `(text, value)` tuples, or dicts).
        """
        return [record_to_dict(r) for r in self._internal.cget("items")]

    @options.setter
    def options(self, items: list[Option]) -> None:
        self._internal.configure(items=list(items))

    @property
    def group_by(self) -> str | None:
        """Name of the option field the popup clusters rows under, or `None`.

        Assigning a field name groups the popup the next time it opens; assign
        `None` to render a flat list. Grouping is presentational only — it does
        not affect `value`, `selection`, or `options`.
        """
        return self._internal.cget("group_by")

    @group_by.setter
    def group_by(self, field: str | None) -> None:
        self._internal.configure(group_by=field or "")

    @property
    def max_visible_items(self) -> int | None:
        """Approximate option-row cap before the popup scrolls, or `None`.

        Assigning takes effect the next time the popup opens; assign `None` to
        restore the built-in cap. Height is `max_visible_items * row_height`,
        so group headers and separators make the count approximate.
        """
        return self._internal.cget("max_visible_items")

    @max_visible_items.setter
    def max_visible_items(self, n: int | None) -> None:
        self._internal.configure(max_visible_items=n or 0)

    @property
    def selected_index(self) -> int:
        """Zero-based index of the selected option, or `-1` if none selected."""
        return self._internal.selected_index

    @selected_index.setter
    def selected_index(self, v: int) -> None:
        self._internal.selected_index = v

    @property
    def read_only(self) -> bool:
        """Whether the field is read-only — the value shows but cannot be changed.

        An ordinary `Select` already refuses free typing, which is not the same
        thing. A read-only one also keeps the option list shut, from both the
        dropdown button and the field itself.
        """
        # Report the setting, never the state derived from it — the derived
        # state would make every select claim to be read-only.
        # Read it with `cget`, never `configure(name)`: the delegating form of
        # `configure` answers a query with a 5-tuple, which is unconditionally
        # truthy and would silently restore that behavior.
        return bool(self._internal.cget("readonly"))

    @read_only.setter
    def read_only(self, v: bool) -> None:
        self._internal.configure(readonly=bool(v))

    @property
    def disabled(self) -> bool:
        """Whether the field is fully non-interactive."""
        return str(self._entry_widget().cget("state")) == "disabled"

    @disabled.setter
    def disabled(self, v: bool) -> None:
        self._internal.configure(state="disabled" if v else "normal")

    # ----- Event shorthands -----

    @overload
    def on_change(self) -> Stream: ...
    @overload
    def on_change(self, handler: Callable[[ChangeEvent], Any]) -> Subscription: ...
    def on_change(self, handler: Callable[[ChangeEvent], Any] | None = None) -> Stream | Subscription:
        """Register a callback fired when the selection changes.

        Args:
            handler: Called with a :class:`~bootstack.events.ChangeEvent`. Omit
                to get a composable :class:`~bootstack.streams.Stream` instead.

        Returns:
            A cancellable :class:`~bootstack.events.Subscription` when a
            handler is given, otherwise a :class:`~bootstack.streams.Stream`.
        """
        return self.on("change", handler)

    @overload
    def on_valid(self) -> Stream: ...
    @overload
    def on_valid(self, handler: Callable[[ValidationEvent], Any]) -> Subscription: ...
    def on_valid(self, handler: Callable[[ValidationEvent], Any] | None = None) -> Stream | Subscription:
        """Register a callback fired when validation passes.

        Args:
            handler: Called with a :class:`~bootstack.events.ValidationEvent`. Omit to
                get a composable :class:`~bootstack.streams.Stream` instead.

        Returns:
            A cancellable :class:`~bootstack.events.Subscription` when a
            handler is given, otherwise a :class:`~bootstack.streams.Stream`.
        """
        return self.on("valid", handler)

    @overload
    def on_invalid(self) -> Stream: ...
    @overload
    def on_invalid(self, handler: Callable[[ValidationEvent], Any]) -> Subscription: ...
    def on_invalid(self, handler: Callable[[ValidationEvent], Any] | None = None) -> Stream | Subscription:
        """Register a callback fired when validation fails.

        Args:
            handler: Called with a :class:`~bootstack.events.ValidationEvent`. Omit to
                get a composable :class:`~bootstack.streams.Stream` instead.

        Returns:
            A cancellable :class:`~bootstack.events.Subscription` when a
            handler is given, otherwise a :class:`~bootstack.streams.Stream`.
        """
        return self.on("invalid", handler)

    @overload
    def on_validate(self) -> Stream: ...
    @overload
    def on_validate(self, handler: Callable[[ValidationEvent], Any]) -> Subscription: ...
    def on_validate(self, handler: Callable[[ValidationEvent], Any] | None = None) -> Stream | Subscription:
        """Register a callback fired after any validation run.

        Args:
            handler: Called with a :class:`~bootstack.events.ValidationEvent`. Omit to
                get a composable :class:`~bootstack.streams.Stream` instead.

        Returns:
            A cancellable :class:`~bootstack.events.Subscription` when a
            handler is given, otherwise a :class:`~bootstack.streams.Stream`.
        """
        return self.on("validate", handler)


register_widget_events(Select, _SELECT_EVENTS)
