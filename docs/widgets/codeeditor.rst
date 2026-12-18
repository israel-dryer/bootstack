CodeEditor
==========

A full-featured code editor with syntax highlighting, line numbers, bracket
matching, smart indent, and built-in search/replace.

.. image:: /_static/examples/codeeditor-hero-light.png
   :class: bs-screenshot-light
   :alt: CodeEditor — light theme

.. image:: /_static/examples/codeeditor-hero-dark.png
   :class: bs-screenshot-dark
   :alt: CodeEditor — dark theme

Usage
-----

Think of it as a standalone editing *surface*, not a form input: it ships the
editor behaviors (a gutter, a search bar, undo grouping) built in, and it is
**not** Field-wrapped — there is no label or ``disabled`` state.
Reach for :doc:`textarea` when you want a labeled multi-line field in a form.

Basic usage
~~~~~~~~~~~

.. code-block:: python

   bs.CodeEditor()

Syntax highlighting
~~~~~~~~~~~~~~~~~~~

Pass ``language=`` to enable Pygments syntax highlighting. Any Pygments lexer
name is accepted.

.. code-block:: python

   bs.CodeEditor(value=python_source, language="python")
   bs.CodeEditor(value=sql_source,    language="sql")
   # Any Pygments lexer name works — "javascript", "html", "yaml", …

.. image:: /_static/examples/codeeditor-languages-light.png
   :class: bs-screenshot-light
   :alt: CodeEditor languages — light theme

.. image:: /_static/examples/codeeditor-languages-dark.png
   :class: bs-screenshot-dark
   :alt: CodeEditor languages — dark theme

Color themes
~~~~~~~~~~~~

By default (``theme='auto'``), the editor switches between ``light_theme``
and ``dark_theme`` to match the active bootstack theme. Pass an explicit
Pygments style name to pin the scheme.

.. code-block:: python

   bs.CodeEditor(language="python", theme="auto")           # follows app theme
   bs.CodeEditor(language="python", theme="monokai")        # always dark
   bs.CodeEditor(language="python", theme="default")        # always light
   bs.CodeEditor(language="python",
                 light_theme="friendly",
                 dark_theme="dracula")                      # custom pair

Read-only state
~~~~~~~~~~~~~~~

.. code-block:: python

   bs.CodeEditor(value=code, language="python")                   # editable
   bs.CodeEditor(value=code, language="python", read_only=True)   # read-only

Read-only blocks *typing*, not programmatic edits: ``editor.value = ...``,
``editor.insert(...)``, and ``editor.clear()`` all still apply, leaving the
editor read-only afterward.

.. image:: /_static/examples/codeeditor-states-light.png
   :class: bs-screenshot-light
   :alt: CodeEditor states — light theme

.. image:: /_static/examples/codeeditor-states-dark.png
   :class: bs-screenshot-dark
   :alt: CodeEditor states — dark theme

Editor options
~~~~~~~~~~~~~~

.. code-block:: python

   bs.CodeEditor(
       language="python",
       tab_width=4,           # spaces per tab stop (default 4)
       insert_spaces=True,    # Tab inserts spaces (default True)
       auto_indent=True,      # match indentation on Return (default True)
       show_line_numbers=True,  # line-number gutter (default True)
       show_indent_guides=False,  # vertical guide marks (default False)
       wrap=False,            # horizontal scroll (default; True to wrap)
   )

Handling changes
~~~~~~~~~~~~~~~~

``on_change()`` fires on every edit, delivering a
:class:`~bootstack.events.ChangeEvent` whose ``value`` is the editor text. Use
``on_input()`` for keystroke-level feedback before the change is committed. See
:doc:`/reference/events` for the full event model.

.. code-block:: python

   editor = bs.CodeEditor(language="python")

   editor.on_change(lambda e: autosave(editor.value))

   # Debounced Stream — save 500ms after the last keystroke
   editor.on_change().debounce(500).listen(lambda e: autosave(editor.value))

Cursor position
~~~~~~~~~~~~~~~

``on_cursor_move()`` fires after any key press or mouse click that moves the
insertion cursor. Read ``cursor_position`` — a 1-indexed ``(line, column)``
tuple — to drive a status-bar readout.

.. code-block:: python

   editor = bs.CodeEditor(language="python")

   def show_pos(e):
       line, col = editor.cursor_position
       status.text = f"Ln {line}, Col {col}"

   editor.on_cursor_move(show_pos)

Text positions
~~~~~~~~~~~~~~

Positions are **1-indexed** ``line`` and ``col`` numbers — ``(1, 1)`` is the
start of the content. The same coordinates flow through every position method:
``insert()`` accepts them, ``cursor_position`` reports them, and ``goto()`` moves
to them. Omit ``col`` to mean the start of the line. Most edits need no position
at all — ``insert()`` defaults to the cursor, and ``append()`` adds to the end.

.. code-block:: python

   editor.insert("snippet")               # at the cursor (the common case)
   editor.append("\n# appended")          # add a trailing line
   editor.insert("#!/usr/bin/env python\n", 1, 1)  # prepend at the start
   editor.insert(">>> ", 3)               # at the start of line 3
   editor.goto(42)                        # jump to the start of line 42
   editor.goto(42, 8)                      # jump to line 42, column 8

   line, col = editor.cursor_position     # e.g. (42, 8) for a status bar

For a live readout, drive a :class:`~bootstack.Signal` from the
``on_cursor_move`` event stream. ``cursor_position`` is a point-in-time tuple,
so map the stream — not the property — and read the position inside the map:

.. code-block:: python

   status = bs.Signal("Ln 1, Col 1")
   bs.Label(text_signal=status)

   (
       editor.on_cursor_move()
           .map(lambda e: "Ln {}, Col {}".format(*editor.cursor_position))
           .listen(status.set)
   )

Selection and block indent
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``selection`` reads and writes the selected range as a pair of 1-indexed
``(line, col)`` tuples — the same coordinates the position methods use — or
``None`` when nothing is selected. ``selected_text`` returns the selected string.

.. code-block:: python

   editor = bs.CodeEditor(value="line one\nline two\nline three")

   sel = editor.selection          # e.g. ((1, 1), (2, 5)), or None
   text = editor.selected_text     # the selected text, or ""

   editor.selection = ((2, 1), (3, 1))  # select line 2
   editor.selection = None              # clear the selection

``indent()`` and ``dedent()`` shift whole lines by one tab stop. With a
selection they act on every selected line and leave those lines selected;
with no selection ``indent()`` inserts a tab stop at the cursor and
``dedent()`` outdents the current line. They are the programmatic form of
pressing ``Tab`` / ``Shift+Tab`` (see Keyboard).

.. code-block:: python

   editor.selection = ((2, 1), (3, 1))
   editor.indent()    # indent lines 2–3 by one tab stop
   editor.dedent()    # and back out again

Validation
~~~~~~~~~~

Attach rules with ``add_validation_rule()``; ``validate()`` runs them
immediately. Validation also runs automatically on blur. Listen for results with
``on_valid`` / ``on_invalid``, or read the reactive ``valid`` and ``error``
signals for binding.

.. code-block:: python

   editor = bs.CodeEditor(language="python")
   editor.add_validation_rule("required", message="Content is required.")
   editor.add_validation_rule("stringLength", min=10)

   btn = bs.Button("Run", accent="primary")

   def on_validity_change(ok):
       btn.disabled = not ok

   editor.valid.subscribe(on_validity_change)
   editor.on_invalid(lambda e: print("invalid:", e.message))

See :doc:`/reference/validation` for the full rule set.

Undo and redo
~~~~~~~~~~~~~

The editor maintains a built-in undo/redo stack. Use ``undo_block()`` to
group multiple programmatic edits into a single undo step.

.. code-block:: python

   editor = bs.CodeEditor(language="python")
   editor.undo()
   editor.redo()

   # Group edits into one undo step
   with editor.undo_block():
       editor.insert("# Auto-generated\\n", 1, 1)
       editor.value = reformatted

Dirty tracking
~~~~~~~~~~~~~~

``is_dirty`` is ``True`` after any edit since the last ``mark_saved()`` call.

.. code-block:: python

   editor = bs.CodeEditor(language="python")
   editor.on_modified(lambda e: update_title(editor.is_dirty))

   # After saving
   editor.mark_saved()

Search and replace
~~~~~~~~~~~~~~~~~~

.. code-block:: python

   editor.show_search()   # open find bar
   editor.show_replace()  # open find/replace bar
   editor.hide_search()   # close the bar

Keyboard
~~~~~~~~

The editor uses editor-grade key bindings rather than form-field traversal.
Undo and redo bind to the platform's native shortcuts (``Ctrl+Z`` / ``Ctrl+Y``
on Windows and Linux, ``Cmd+Z`` / ``Cmd+Shift+Z`` on macOS).

============================  ============================================================
Key                           Action
============================  ============================================================
``Tab``                       Indent the selected lines, or insert a tab stop at the cursor
``Shift+Tab``                 Dedent the selected lines, or the current line
``Return``                    New line, matching the current indent (``auto_indent``)
Undo / redo                   Native per-platform shortcut (see above)
``Ctrl+F`` / ``Cmd+F``        Open the find bar
``Ctrl+H`` / ``Cmd+H``        Open the find/replace bar
``Escape``                    Close the find/replace bar
============================  ============================================================

.. note::

   ``Tab`` indents, so it does not move focus out of the editor — that is
   deliberate for a code surface, matching desktop editors. Move focus away by
   clicking another control. When you instead want a labeled multi-line field
   where ``Tab`` advances focus, use :doc:`textarea`.

.. note::

   The ``Tab`` / ``Shift+Tab`` block indent/dedent keys are active when
   ``auto_indent=True`` (the default). The :meth:`~bootstack.CodeEditor.indent`
   and :meth:`~bootstack.CodeEditor.dedent` methods work regardless of the
   setting — see `Selection and block indent`_.

Widget sizing
~~~~~~~~~~~~~

.. include:: ../shared/widget-sizing.rst

See also
--------

* :doc:`textarea` — plain multi-line text input for form fields

API
---

The complete reference for :class:`CodeEditor <bootstack.CodeEditor>` lives on the
:doc:`Widgets </api-reference/widgets>` API page. At a glance:

.. autosummary::
   :nosignatures:

   ~bootstack.CodeEditor

Full Example
------------

.. literalinclude:: ../../docs/examples/codeeditor.py
   :language: python
   :linenos:
   :start-after: import bootstack as bs