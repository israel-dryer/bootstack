"""`text_signal=` is the official name; `textsignal` survives as a deprecated alias.

Also covers #597: the boolean controls bind and expose their label text.
"""

from __future__ import annotations

import pathlib
import tomllib
import warnings

import pytest

import bootstack as bs
from bootstack._core.compat import RENAMED, REMOVED_IN

# Every constructor that took `textsignal=` before the rename.
RENAMED_CONSTRUCTORS = [
    "Button", "CodeEditor", "Label", "MenuButton", "PasswordField",
    "PathField", "SpinnerField", "TextArea", "TextField",
]


@pytest.mark.parametrize("name, prop", [
    ("Checkbox", "label"), ("Switch", "label"), ("ToggleButton", "text"),
])
def test_boolean_control_text_follows_its_signal(app, name, prop):
    sig = bs.Signal("Print Form 1")
    widget = getattr(bs, name)(text_signal=sig)
    assert getattr(widget, prop) == "Print Form 1"

    sig.set("Print Form 2")
    assert getattr(widget, prop) == "Print Form 2"

    setattr(widget, prop, "Typed")
    assert sig() == "Typed"


def _deprecations(record):
    return [w for w in record if issubclass(w.category, DeprecationWarning)]


@pytest.mark.parametrize("name", RENAMED_CONSTRUCTORS)
def test_old_constructor_name_still_binds_and_warns_at_the_caller(app, name):
    sig = bs.Signal("old")
    with warnings.catch_warnings(record=True) as record:
        warnings.simplefilter("always")
        widget = getattr(bs, name)(textsignal=sig)
    found = _deprecations(record)
    assert len(found) == 1
    assert "text_signal=" in str(found[0].message)
    assert found[0].filename == __file__

    sig.set("new")
    assert widget.text == "new"


def test_old_statusbar_segment_name_still_binds(app):
    sig = bs.Signal("old")
    bar = bs.StatusBar()
    with warnings.catch_warnings(record=True) as record:
        warnings.simplefilter("always")
        bar.add_text(textsignal=sig)
    assert len(_deprecations(record)) == 1
    with pytest.raises(TypeError, match="bogus"):
        bar.add_text(bogus=1)


def test_old_form_accessor_still_works(app):
    form = bs.Form(items=[bs.FieldItem(key="name", label="Name")])
    with warnings.catch_warnings(record=True) as record:
        warnings.simplefilter("always")
        old = form.field_textsignal("name")
    assert len(_deprecations(record)) == 1
    assert old is form.field_text_signal("name")


def test_both_names_raise(app):
    sig = bs.Signal("x")
    with pytest.raises(TypeError, match="both"):
        bs.Label(text_signal=sig, textsignal=sig)


def test_deprecated_names_are_gone_by_their_removal_release():
    pyproject = pathlib.Path(__file__).resolve().parents[3] / "pyproject.toml"
    version = tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]["version"]
    major_minor = tuple(int(p) for p in version.split(".")[:2])
    removal = tuple(int(p) for p in REMOVED_IN.split("."))
    if major_minor >= removal:
        assert not RENAMED, f"remove these deprecated names before {REMOVED_IN}: {sorted(RENAMED)}"
