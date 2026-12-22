"""Regression tests for a range `DateField` parsing its own display text (#606).

The text of a range ("2/1/26 - 2/9/26") is not a date, so parsing it always
failed: validation saw an empty field, and each attempt took most of a second.
"""
from __future__ import annotations

from datetime import date

import bootstack as bs
from bootstack.i18n import IntlFormatter

RANGE = (date(2026, 2, 1), date(2026, 2, 9))


def test_a_required_range_validates_the_stored_range(app):
    field = bs.DateField(selection_mode="range", required=True)
    assert field.validate() is False, "precondition: an empty range is refused"

    field.value = RANGE
    assert field.validate() is True

    field.value = None
    assert field.validate() is False


def test_a_range_is_never_parsed_from_its_text(app, monkeypatch):
    parsed = []
    real = IntlFormatter.parse
    monkeypatch.setattr(
        IntlFormatter, "parse",
        lambda self, text, spec: (parsed.append(text), real(self, text, spec))[1],
    )
    bs.DateField(value="2026-01-01")
    assert parsed, "precondition: the spy sees a single-date field parse"
    parsed.clear()

    field = bs.DateField(selection_mode="range", range_start=RANGE[0], range_end=RANGE[1])
    field.value = (date(2026, 3, 1), date(2026, 3, 5))
    field.validate()
    field._internal._entry.commit()

    assert field.value == (date(2026, 3, 1), date(2026, 3, 5))
    assert parsed == []
