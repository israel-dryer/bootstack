from __future__ import annotations

from typing import overload, Any, Callable, TYPE_CHECKING

from bootstack.widgets._impl.primitives.checkbutton import CheckButton as _InternalCheckButton
from bootstack.widgets._impl.primitives.switch import Switch as _InternalSwitch
from bootstack.widgets._impl.primitives.checktoggle import CheckToggle as _InternalCheckToggle
from bootstack.widgets._core.base import PublicWidgetBase
from bootstack.widgets._core.events import register_widget_events
from bootstack.events import Subscription, ChangeEvent
from bootstack.streams import Stream
from bootstack.widgets.types import AccentToken, Event, WidgetDensity, ButtonVariant, LocalizeMode

if TYPE_CHECKING:
    from bootstack.signals import Signal

_BOOLEAN_EVENTS: dict[str, str] = {
    "change":   "<<Change>>",
    "check":    "<<ToggleOn>>",
    "uncheck":  "<<ToggleOff>>",
}


class _BooleanControlBase(PublicWidgetBase):
    """Shared base for Checkbox, Switch, and ToggleButton."""

    _internal_class: type  # set by subclass

    def __init__(
        self,
        label: str = "",
        *,
        signal: "Signal | None" = None,
        text_signal: "Signal[str] | None" = None,
        value: Any = None,
        checked_value: Any = True,
        unchecked_value: Any = False,
        on_change: Callable[[], Any] | None = None,
        disabled: bool = False,
        accent: AccentToken | str | None = None,
        localize: LocalizeMode | None = None,
        _tristate: bool = False,
        _internal_options: dict[str, Any] | None = None,
        parent: Any = None,
        **kwargs: Any,
    ) -> None:
        self._parent = self._resolve_parent(parent)
        layout_kw = self._split_layout_kwargs(kwargs)
        if kwargs:
            raise TypeError(
                f"{type(self).__name__}() got unexpected keyword argument(s): "
                f"{', '.join(sorted(kwargs))}"
            )
        self._checked_value = checked_value
        self._unchecked_value = unchecked_value
        self._tristate = _tristate

        tk_master = self._parent._child_master() if self._parent else None

        # Ctor on_change callback — stored so the command wrapper can call it.
        _ctor_callback = on_change

        internal_kwargs: dict[str, Any] = {}
        if label:
            internal_kwargs["text"] = label
        if text_signal is not None:
            internal_kwargs["textsignal"] = text_signal
        if signal is not None:
            internal_kwargs["signal"] = signal
        if checked_value is not True:
            internal_kwargs["onvalue"] = checked_value
        if unchecked_value is not False:
            internal_kwargs["offvalue"] = unchecked_value
        if disabled:
            internal_kwargs["state"] = "disabled"
        if accent is not None:
            internal_kwargs["accent"] = accent
        if localize is not None:
            internal_kwargs["localize"] = localize
        # Per-subclass styling options (icons, variant, density, …) — only the
        # ones a given control actually supports are passed in by the subclass.
        if _internal_options:
            internal_kwargs.update(_internal_options)

        self._internal = self._internal_class(tk_master, **internal_kwargs)

        # Wire command → virtual events so on_change() / on_check() subscriptions work.
        def _command():
            v = self.value
            prev, self._prev_value = self._prev_value, v
            self._internal.event_generate(
                "<<Change>>", data=ChangeEvent(value=v, prev_value=prev)
            )
            if self._internal.instate(("selected",)):
                self._internal.event_generate("<<ToggleOn>>")
            else:
                self._internal.event_generate("<<ToggleOff>>")
            if _ctor_callback is not None:
                _ctor_callback()

        self._internal.configure(command=_command)

        # Seed the initial state when no signal was passed. tristate + no value
        # starts indeterminate (the documented behavior); otherwise start from
        # the given value, defaulting to unchecked. This must run AFTER
        # configure(command=...), which resets the ttk state (clearing an
        # indeterminate `alternate` flag set earlier).
        if signal is None:
            if value is not None:
                self._apply_value(value)
            elif _tristate:
                self._apply_value(None)
            else:
                self._apply_value(unchecked_value)

        # Track the previous value so on_change can report it. The control may be
        # tristate (checked / unchecked / indeterminate), so prev cannot be derived
        # from the new value alone — and the command fires after Tk updates state.
        self._prev_value = self.value

        self._attach_to_parent(layout_kw)

    def _apply_value(self, v: Any) -> None:
        """Drive the internal control to represent `v`.

        Maps the public value onto the ttk widget's on/off values and the
        indeterminate (`alternate`) state. A variable write clears `alternate`,
        so indeterminate is set by writing the off value first and then flagging
        the state.
        """
        on = self._internal.cget("onvalue")
        off = self._internal.cget("offvalue")
        if v is None and self._tristate:
            # Writing the var clears `alternate`, so set the off value first and
            # then flag the indeterminate state.
            self._internal.set(off)
            self._internal.state(("alternate",))
        elif v == self._checked_value:
            self._internal.set(on)
        elif v == self._unchecked_value or v is None:
            self._internal.set(off)
        else:
            # A value that matches neither on nor off — pass it through so the
            # widget reflects it (best effort for custom values).
            self._internal.set(v)

    # ----- Properties -----

    @property
    def value(self) -> Any:
        """The current value.

        Returns `checked_value` when checked, `unchecked_value` when
        unchecked, or `None` when in the indeterminate state (only possible
        when `tristate=True`).
        """
        if self._tristate and self._internal.instate(("alternate",)):
            return None
        if self._internal.instate(("selected",)):
            return self._checked_value
        return self._unchecked_value

    @value.setter
    def value(self, v: Any) -> None:
        self._apply_value(v)

    @property
    def checked(self) -> bool:
        """Whether the control is in the checked/on state."""
        return bool(self._internal.instate(("selected",)))

    @checked.setter
    def checked(self, v: bool) -> None:
        self._apply_value(self._checked_value if v else self._unchecked_value)

    @property
    def signal(self) -> "Signal":
        """The reactive `Signal` linked to this control."""
        return self._internal.signal

    def _get_label_text(self) -> str:
        # cget('text') stays synced from a bound text signal, so it is live either way.
        return str(self._internal.cget("text"))

    def _set_label_text(self, value: str) -> None:
        # A bound text signal owns the text and the option would be ignored;
        # write through it instead, which also updates the signal.
        textvar = getattr(self._internal, "_textvariable", None)
        if textvar is not None:
            textvar.set(value)
        else:
            self._internal.configure(text=value)

    @property
    def disabled(self) -> bool:
        """Whether the control is non-interactive."""
        return str(self._internal.cget("state")) == "disabled"

    @disabled.setter
    def disabled(self, v: bool) -> None:
        self._internal.configure(state="disabled" if v else "normal")

    # ----- Methods -----

    def toggle(self) -> None:
        """Toggle the control's state programmatically."""
        self._internal.invoke()

    # ----- Event shorthands -----

    @overload
    def on_change(self) -> Stream: ...
    @overload
    def on_change(self, handler: Callable[[ChangeEvent], Any]) -> Subscription: ...
    def on_change(self, handler: Callable[[ChangeEvent], Any] | None = None) -> Stream | Subscription:
        """Register a callback fired whenever the value changes.

        Args:
            handler: Called with a :class:`~bootstack.events.ChangeEvent`
                carrying the new `value` and the `prev_value` (useful for
                tristate controls). Omit to get a composable
                :class:`~bootstack.streams.Stream` instead.

        Returns:
            A cancellable :class:`~bootstack.events.Subscription` when a
            handler is given, otherwise a :class:`~bootstack.streams.Stream`.
        """
        return self.on("change", handler)

    @overload
    def on_check(self) -> Stream: ...
    @overload
    def on_check(self, handler: Callable[[Event], Any]) -> Subscription: ...
    def on_check(self, handler: Callable[[Event], Any] | None = None) -> Stream | Subscription:
        """Register a callback fired when the control becomes checked/selected.

        Args:
            handler: Called with the :class:`~bootstack.events.Event`. Omit to
                get a composable :class:`~bootstack.streams.Stream` instead.

        Returns:
            A cancellable :class:`~bootstack.events.Subscription` when a
            handler is given, otherwise a :class:`~bootstack.streams.Stream`.
        """
        return self.on("check", handler)

    @overload
    def on_uncheck(self) -> Stream: ...
    @overload
    def on_uncheck(self, handler: Callable[[Event], Any]) -> Subscription: ...
    def on_uncheck(self, handler: Callable[[Event], Any] | None = None) -> Stream | Subscription:
        """Register a callback fired when the control becomes unchecked/deselected.

        Args:
            handler: Called with the :class:`~bootstack.events.Event`. Omit to
                get a composable :class:`~bootstack.streams.Stream` instead.

        Returns:
            A cancellable :class:`~bootstack.events.Subscription` when a
            handler is given, otherwise a :class:`~bootstack.streams.Stream`.
        """
        return self.on("uncheck", handler)


class Checkbox(_BooleanControlBase):
    """A labeled checkbox — checked or unchecked.

    The label is the first positional argument. All options are keyword-only.

    Args:
        label: Label text displayed beside the checkbox.
        signal: Reactive `Signal` controlling the checked state. When
            provided, `value=` is ignored — seed the Signal directly.
        text_signal: Reactive `Signal[str]` bound to the label text. Updates
            the label live as the signal changes, and setting `label` writes
            back to it.
        value: Initial value. Ignored when `signal=` is passed.
        checked_value: Value representing the checked state. Defaults to
            `True`.
        unchecked_value: Value representing the unchecked state. Defaults
            to `False`.
        tristate: If `True`, enables a third indeterminate state. When
            indeterminate the box shows a dash indicator and `value`
            returns `None`. If no `value=` or `signal=` is provided,
            the checkbox starts in the indeterminate state. Defaults to
            `False`.
        on_change: Shorthand callback fired on every toggle. Equivalent to
            `checkbox.on_change(fn)`.
        on_icon: Bootstrap Icons name shown when the checkbox is checked.
            Pair with `off_icon=` to display different icons per state,
            e.g. `on_icon="check-circle-fill", off_icon="circle"`.
        off_icon: Bootstrap Icons name shown when the checkbox is unchecked.
        icon_only: If `True`, hides the label text and shows only the icon.
            Combine with `on_icon=`/`off_icon=` and
            `show_indicator=False` for fully icon-driven checkboxes.
        show_indicator: If `False`, hides the checkbox box indicator.
            Useful when `on_icon=`/`off_icon=` serve as the visual cue.
        disabled: If `True`, widget is non-interactive and dimmed.
            Defaults to `False`.
        accent: Accent token applied to the box and check mark.
        parent: Explicit parent widget. If omitted, the current
            context-stack container is used.
        **kwargs: Layout placement options applied by the parent container —
            `grow`, `horizontal`, `vertical`, `margin`, and in a `Grid`
            `row`, `column`, `rowspan`, `columnspan`.
            See :doc:`/tasks/layout`.
    """
    _internal_class = _InternalCheckButton

    def __init__(
        self,
        label: str = "",
        *,
        signal: "Signal | None" = None,
        text_signal: "Signal[str] | None" = None,
        value: Any = None,
        checked_value: Any = True,
        unchecked_value: Any = False,
        tristate: bool = False,
        on_change: Callable[[], Any] | None = None,
        on_icon: str | None = None,
        off_icon: str | None = None,
        icon_only: bool = False,
        show_indicator: bool = True,
        disabled: bool = False,
        accent: AccentToken | str | None = None,
        parent: Any = None,
        **kwargs: Any,
    ) -> None:
        options: dict[str, Any] = {}
        if on_icon is not None:
            options["on_icon"] = on_icon
        if off_icon is not None:
            options["off_icon"] = off_icon
        if icon_only:
            options["icon_only"] = True
        if not show_indicator:
            options["show_indicator"] = False
        super().__init__(
            label,
            signal=signal,
            text_signal=text_signal,
            value=value,
            checked_value=checked_value,
            unchecked_value=unchecked_value,
            _tristate=tristate,
            on_change=on_change,
            disabled=disabled,
            accent=accent,
            _internal_options=options,
            parent=parent,
            **kwargs,
        )

    @property
    def label(self) -> str:
        """The label text shown beside the checkbox."""
        return self._get_label_text()

    @label.setter
    def label(self, value: str) -> None:
        self._set_label_text(value)



class Switch(_BooleanControlBase):
    """A toggle switch — on or off.

    Renders as a sliding track-and-thumb control. Use in place of a checkbox
    when the action takes effect immediately (e.g. enable/disable a setting).

    Args:
        label: Label text displayed beside the switch.
        signal: Reactive `Signal` controlling the on/off state. When
            provided, `value=` is ignored — seed the Signal directly.
        text_signal: Reactive `Signal[str]` bound to the label text. Updates
            the label live as the signal changes, and setting `label` writes
            back to it.
        value: Initial value. Ignored when `signal=` is passed.
        checked_value: Value representing the on state. Defaults to
            `True`.
        unchecked_value: Value representing the off state. Defaults to
            `False`.
        on_change: Shorthand callback fired on every toggle. Equivalent to
            `switch.on_change(fn)`.
        disabled: If `True`, widget is non-interactive and dimmed.
            Defaults to `False`.
        accent: Accent token applied to the track when on.
        parent: Explicit parent widget. If omitted, the current
            context-stack container is used.
        **kwargs: Layout placement options applied by the parent container —
            `grow`, `horizontal`, `vertical`, `margin`, and in a `Grid`
            `row`, `column`, `rowspan`, `columnspan`.
            See :doc:`/tasks/layout`.
    """
    _internal_class = _InternalSwitch

    def __init__(
        self,
        label: str = "",
        *,
        signal: "Signal | None" = None,
        text_signal: "Signal[str] | None" = None,
        value: Any = None,
        checked_value: Any = True,
        unchecked_value: Any = False,
        on_change: Callable[[], Any] | None = None,
        disabled: bool = False,
        accent: AccentToken | str | None = None,
        parent: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            label,
            signal=signal,
            text_signal=text_signal,
            value=value,
            checked_value=checked_value,
            unchecked_value=unchecked_value,
            on_change=on_change,
            disabled=disabled,
            accent=accent,
            parent=parent,
            **kwargs,
        )

    @property
    def label(self) -> str:
        """The label text shown beside the switch."""
        return self._get_label_text()

    @label.setter
    def label(self, value: str) -> None:
        self._set_label_text(value)



class ToggleButton(_BooleanControlBase):
    """A button that stays pressed when active — toolbar-style toggle.

    Renders as a depressed button rather than a checkbox or switch. Commonly
    used in toolbars and button groups to represent a persistent on/off state.

    Args:
        text: Button text.
        signal: Reactive `Signal` controlling the pressed state. When
            provided, `value=` is ignored — seed the Signal directly.
        text_signal: Reactive `Signal[str]` bound to the button text. Updates
            the text live as the signal changes, and setting `text` writes
            back to it.
        value: Initial value. Ignored when `signal=` is passed.
        checked_value: Value representing the pressed/active state. Defaults
            to `True`.
        unchecked_value: Value representing the unpressed/inactive state.
            Defaults to `False`.
        on_change: Shorthand callback fired on every toggle. Equivalent to
            `btn.on_change(fn)`.
        icon: Bootstrap Icons name shown in both states — the fallback for
            `on_icon`/`off_icon` when those are not given. Pass `on_icon`/
            `off_icon` to override the icon per state.
        on_icon: Bootstrap Icons name shown when the button is active/pressed.
            Use alone to swap icon on activation, or pair with `off_icon=`
            to show different icons per state,
            e.g. `on_icon="star-fill", off_icon="star"`. Falls back to `icon`.
        off_icon: Bootstrap Icons name shown when the button is inactive.
            Can be used alone or paired with `on_icon=`. Falls back to `icon`.
        icon_only: If `True`, shows only the icon with no label text.
            Requires `icon=`, `on_icon=`, or `off_icon=` to be set.
        disabled: If `True`, widget is non-interactive and dimmed.
            Defaults to `False`.
        accent: Accent token applied to the button when active.
        variant: Button style variant. Default `'solid'`.
        density: Padding density.
        parent: Explicit parent widget. If omitted, the current
            context-stack container is used.
        **kwargs: Layout placement options applied by the parent container —
            `grow`, `horizontal`, `vertical`, `margin`, and in a `Grid`
            `row`, `column`, `rowspan`, `columnspan`.
            See :doc:`/tasks/layout`.
    """
    _internal_class = _InternalCheckToggle

    def __init__(
        self,
        text: str = "",
        *,
        signal: "Signal | None" = None,
        text_signal: "Signal[str] | None" = None,
        value: Any = None,
        checked_value: Any = True,
        unchecked_value: Any = False,
        on_change: Callable[[], Any] | None = None,
        icon: str | None = None,
        on_icon: str | None = None,
        off_icon: str | None = None,
        icon_only: bool = False,
        disabled: bool = False,
        accent: AccentToken | str | None = None,
        variant: ButtonVariant = "default",
        density: WidgetDensity | None = None,
        parent: Any = None,
        **kwargs: Any,
    ) -> None:
        options: dict[str, Any] = {}
        # `icon` is the fallback for both states; on_icon/off_icon override it.
        resolved_on = on_icon if on_icon is not None else icon
        resolved_off = off_icon if off_icon is not None else icon
        if resolved_on is not None:
            options["on_icon"] = resolved_on
        if resolved_off is not None:
            options["off_icon"] = resolved_off
        if icon_only:
            options["icon_only"] = True
        if variant is not None:
            options["variant"] = variant
        if density is not None:
            options["density"] = density
        super().__init__(
            text,
            signal=signal,
            text_signal=text_signal,
            value=value,
            checked_value=checked_value,
            unchecked_value=unchecked_value,
            on_change=on_change,
            disabled=disabled,
            accent=accent,
            _internal_options=options,
            parent=parent,
            **kwargs,
        )

    @property
    def text(self) -> str:
        """The button text."""
        return self._get_label_text()

    @text.setter
    def text(self, value: str) -> None:
        self._set_label_text(value)


register_widget_events(Checkbox, _BOOLEAN_EVENTS)
register_widget_events(Switch, _BOOLEAN_EVENTS)
register_widget_events(ToggleButton, _BOOLEAN_EVENTS)
