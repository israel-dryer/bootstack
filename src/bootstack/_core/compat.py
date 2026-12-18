"""Deprecated public names, kept working until they are removed in 1.0.

Every rename the public API has made is registered in `RENAMED` with its
replacement, and every place that still accepts an old name goes through the
helpers here. That keeps the whole compatibility surface in one module, so it
can be deleted at once when 1.0 removes it; a test fails if any entry
survives into 1.0.
"""
from __future__ import annotations

import os
import warnings
from typing import Any

REMOVED_IN = "1.0"

# Old public name -> its replacement.
RENAMED: dict[str, str] = {
    "textsignal=": "text_signal=",
    "Form.field_textsignal()": "Form.field_text_signal()",
}

# Report a warning at the caller's line, however many framework frames sit
# between it and the helper.
_PACKAGE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + os.sep


def warn_deprecated(old: str, new: str) -> None:
    """Emit the standard warning for a deprecated name still in use."""
    warnings.warn(
        f"{old} is deprecated and will be removed in {REMOVED_IN}; use {new} instead.",
        DeprecationWarning,
        skip_file_prefixes=(_PACKAGE_DIR,),
    )


def renamed_kwarg(kwargs: dict[str, Any], old: str, new: str, value: Any, owner: str) -> Any:
    """Resolve a keyword argument renamed from `old` to `new`.

    Pops `old` from `kwargs` when present, warns, and returns its value;
    otherwise returns `value`, the argument given under `new`.

    Args:
        kwargs: The caller's catch-all keyword arguments; `old` is removed.
        old: The deprecated keyword.
        new: The keyword that replaces it.
        value: What the caller received under `new` (`None` when not given).
        owner: The callable named in messages, e.g. `'Label'`.

    Raises:
        TypeError: Both names were given.
    """
    if old not in kwargs:
        return value
    if value is not None:
        raise TypeError(
            f"{owner}() got both '{new}=' and its deprecated name '{old}='; pass only '{new}='."
        )
    warn_deprecated(f"{owner}({old}=)", f"{owner}({new}=)")
    return kwargs.pop(old)
