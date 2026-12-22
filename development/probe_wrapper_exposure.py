"""Probe: what the internal widget supports that the public wrapper does not expose (#597).

THE REVERSE OF #463
-------------------
#463 (`probe_wrapper_parameter_delta.py`) asked: does every parameter the
WRAPPER declares reach the internal? It started from the wrapper, so it could
not see a capability the wrapper never declared. This probe starts from the
INTERNAL widget and asks: which of its user-facing options/members has no
public path on the wrapper? #597 (the boolean controls take `label=` once and
expose no label `textsignal`) is the motivating miss.

METHOD (runtime, needs a display)
---------------------------------
For every public wrapper class it can build:
  1. build it inside a `bs.App` container, read `type(w._internal)`;
  2. internal surface =
       explicit `__init__` params
     + keys of the `**kwargs: Unpack[XKwargs]` TypedDict (resolved in the
       module that defines `__init__`; an unresolvable Unpack FAILS LOUDLY)
     + `_configure_delegate_map` keys (`@configure_delegate`)
     + native Tk options (`internal.keys()`)
     + public members (methods/properties) defined on bootstack classes in
       the internal's MRO, tagged with the defining class;
  3. wrapper surface = `__init__` params + every public name on the class;
  4. an internal item is COVERED when its name, or a known public rename of
     it (RENAMES), is on the wrapper surface. Uncovered items are split into
     `toolkit` (TOOLKIT names / INFRA-defined members) and `candidate`.
Candidates are triaged by hand in the report. A name match is not a proof the
path works (that is #463's direction); renames that matter are checked by the
`renames` arm.

ARMS
  --arm scan      per-wrapper uncovered items (default)
  --arm control   non-vacuity: #597 must be FOUND, Label.textsignal must NOT
  --arm check     construction check of every GAP listed in GAP_CHECKS
  --arm siblings  internal items covered on some wrappers but not others
  --arm renames   runtime check of the renamed paths that matter

SCOPE: public classes in `bootstack.__all__` and the dialog wrapper classes in
`bootstack.dialogs.__all__`. Classes that cannot be built, or whose
`_internal` is None/absent after construction, are printed as UNANALYZED --
never as clean. Output is ASCII only (cp1252 console).
"""

from __future__ import annotations

import argparse
import inspect
import sys
import typing

import bootstack as bs
import bootstack.dialogs as bsd

# Names that are deliberately hidden toolkit plumbing (user never sees Tk).
TOOLKIT = {
    "textvariable", "variable", "style", "cursor", "takefocus", "class_",
    "class", "underline", "image", "compound", "master", "name", "bootstyle",
    "style_options", "exportselection", "xscrollcommand", "yscrollcommand",
    "validate", "validatecommand", "invalidcommand", "background", "bg",
    "foreground", "fg", "borderwidth", "bd", "relief", "highlightthickness",
    "highlightbackground", "highlightcolor", "selectbackground",
    "selectforeground", "insertbackground", "insertwidth", "insertofftime",
    "insertontime", "insertborderwidth", "selectborderwidth", "colormap",
    "container", "visual", "screen", "use", "menu", "labelanchor",
    "labelwidget", "default", "orient_native", "mode_native", "phase",
    "maximum_native", "ttk_options", "widget_options", "font_native",
    "configure", "config", "cget", "keys",
}
# Members defined on these classes are generic toolkit/infra plumbing.
INFRA = {
    "WidgetCapabilitiesMixin", "TTKWrapperBase", "TtkStateMixin",
    "ConfigureDelegationMixin", "FontMixin", "EntryMixin",
}
# internal name -> public names that expose it (checked by --arm renames for
# the ones that matter).
RENAMES = {
    "text": {"label", "text", "title", "message"},
    "state": {"disabled", "read_only"},
    "command": {"on_click", "on_change", "on_select", "on_invoke"},
    "onvalue": {"checked_value"},
    "offvalue": {"unchecked_value"},
    "value": {"value", "checked_value"},
    "signal": {"signal"},
    "icon": {"icon"},
    "orient": {"orient", "orientation"},
    "maximum": {"max_value", "maximum"},
    "minimum": {"min_value", "minimum"},
    "from_": {"min_value"},
    "to": {"max_value"},
    "increment": {"step"},
    "length": {"length", "width", "size"},
    "wraplength": {"wrap", "wrap_length", "wraplength"},
    "font": {"font"},
    "padding": {"padding"},
    "show": {"masked", "show_password"},
    "accent": {"accent"},
    "variant": {"variant"},
    "textsignal": {"textsignal", "text_signal"},
    "on_icon": {"on_icon", "selected_icon"},
    "off_icon": {"off_icon", "unselected_icon"},
}


def build_targets():
    """(public_name, factory(app) -> instance) for every buildable class."""
    def plain(cls):
        return lambda **kw: cls(**kw)

    special = {
        "Tooltip": lambda **kw: bs.Tooltip(bs.Label("t"), text="tip", **kw),
        "Snackbar": lambda **kw: bs.Snackbar("msg", **kw),
        "TabItem": None, "FieldItem": None, "ContextMenuItem": None,
        "SplitPane": None, "AccordionSection": None, "StackPage": None,
        "TabPage": None,
    }
    out = []
    for n in bs.__all__:
        c = getattr(bs, n, None)
        if not inspect.isclass(c) or n in ("App", "Signal"):
            continue
        if n in special:
            out.append((n, special[n]))
        else:
            out.append((n, plain(c)))
    for n in ("FormDialog", "ColorChooserDialog", "FontDialog", "FilterDialog"):
        c = getattr(bsd, n)
        if n == "FormDialog":
            out.append(("dialogs." + n, lambda c=c, **kw: c(items=[{"key": "a"}], **kw)))
        else:
            out.append(("dialogs." + n, lambda c=c, **kw: c(**kw)))
    return out


def init_owner(C):
    for K in C.__mro__:
        if "__init__" in vars(K):
            return K
    return C


def typed_kwargs(C):
    """Keys of the Unpack TypedDict on the first __init__ defining one."""
    for K in C.__mro__:
        init = vars(K).get("__init__")
        if init is None or not K.__module__.startswith("bootstack"):
            continue
        ann = getattr(init, "__annotations__", {}).get("kwargs")
        if ann is None:
            continue
        s = ann if isinstance(ann, str) else repr(ann)
        if "Unpack[" not in s:
            continue
        td_name = s.split("Unpack[", 1)[1].rstrip("]").split(".")[-1].strip("'\"")
        mod = sys.modules[init.__module__]
        td = getattr(mod, td_name, None)
        if td is None or not hasattr(td, "__annotations__"):
            raise RuntimeError(f"UNRESOLVED Unpack[{td_name}] on {K.__name__}")
        keys = set(getattr(td, "__required_keys__", set())) | set(
            getattr(td, "__optional_keys__", set())) | set(td.__annotations__)
        return keys, f"{K.__name__}:{td_name}"
    return set(), None


def explicit_params(C):
    try:
        sig = inspect.signature(C.__init__)
    except (TypeError, ValueError):
        return set()
    return {p.name for p in sig.parameters.values()
            if p.kind not in (p.VAR_POSITIONAL, p.VAR_KEYWORD)
            and p.name not in ("self", "master", "parent")}


def members(C):
    out = {}
    for K in C.__mro__:
        if not K.__module__.startswith("bootstack"):
            continue
        for n, v in vars(K).items():
            if n.startswith("_") or n in out:
                continue
            if callable(v) or isinstance(v, (property, staticmethod, classmethod)):
                out[n] = K.__name__
    return out


def internal_surface(inst):
    """name -> source tag."""
    C = type(inst)
    surf = {}
    for n in explicit_params(C):
        surf.setdefault(n, "param")
    keys, td = typed_kwargs(C)
    for n in keys:
        surf.setdefault(n, "kw")
    for n in getattr(C, "_configure_delegate_map", {}) or {}:
        surf.setdefault(n, "deleg")
    try:
        for n in inst.keys():
            surf.setdefault(n, "native")
    except Exception:
        pass
    for n, owner in members(C).items():
        surf.setdefault(n, "member:" + owner)
    return surf, td


def wrapper_surface(w):
    C = type(w)
    names = set(explicit_params(C))
    names |= {n for n in dir(C) if not n.startswith("_")}
    names.discard("tk")
    return names


def classify(name, tag, wsurf):
    if name in wsurf:
        return "covered"
    alts = RENAMES.get(name, set()) & wsurf
    if alts:
        return "renamed->" + "/".join(sorted(alts))
    if name in TOOLKIT:
        return "toolkit"
    if tag.startswith("member:") and tag.split(":", 1)[1] in INFRA:
        return "toolkit"
    return "candidate"


# Wrappers whose construction opens a new application root: no kwarg trials.
NO_KW_TRIAL = {"AppShell", "Workbench"}


def kw_trial(fac, name):
    """Does the wrapper ACCEPT `name` through **kwargs? A static signature
    read misses forwarded kwargs (Badge forwards every Label option).
    Each trial runs in its own throwaway container, destroyed afterwards, so
    a half-built widget cannot poison later builds."""
    box = bs.Column()
    try:
        with box:
            try:
                fac(**{name: "x"})
            except TypeError as e:
                if name in str(e):
                    return "rejected"
                return "accepted?(TypeError on value)"
            except Exception as e:
                return f"accepted?({type(e).__name__} on value)"
            return "accepted"
    finally:
        try:
            box.destroy()
        except Exception:
            pass


def collect(verbose=False):
    rows, holes = [], []
    app = bs.App(title="probe")
    with app:
        bs.Column()
        for pname, fac in build_targets():
            if fac is None:
                holes.append((pname, "child handle; needs a parent widget to build"))
                continue
            try:
                w = fac()
            except Exception as e:  # recorded, never swallowed silently
                holes.append((pname, f"construction failed {type(e).__name__}: {e}"[:120]))
                continue
            inst = getattr(w, "_internal", None)
            if inst is None:
                holes.append((pname, "no _internal after construction"))
                continue
            try:
                isurf, td = internal_surface(inst)
            except RuntimeError as e:
                print("FATAL", pname, e)
                raise
            wsurf = wrapper_surface(w)
            has_var_kw = any(
                p.kind == p.VAR_KEYWORD
                for p in inspect.signature(type(w).__init__).parameters.values())
            for n, tag in sorted(isurf.items()):
                cl = classify(n, tag, wsurf)
                if cl == "candidate" and not tag.startswith("member:") and has_var_kw:
                    if pname in NO_KW_TRIAL:
                        cl = "candidate(kw untested)"
                    else:
                        t = kw_trial(fac, n)
                        if t != "rejected":
                            cl = "via-kwargs:" + t
                rows.append((pname, type(inst).__name__, n, tag, cl))
    return rows, holes, app


# ---- GAP construction checks ------------------------------------------------
# (wrapper, kwarg or None, sample factory, attribute names, internal-works probe)
# kw result: TypeError = rejected; ACCEPTED = the wrapper takes it (then the
# row is NOT a gap -- reclassify). attrs: whether a public name exists on the
# instance. internal: a probe showing the internal really supports it.
def _sig():
    return bs.Signal("x")


def shown_text(inst):
    """What the internal displays: its textvariable's value if bound, else text."""
    var = str(inst.cget("textvariable") or "")
    if var:
        return str(inst.tk.globalgetvar(var))
    return str(inst.cget("text"))


def _int_textsignal(w):
    sig = bs.Signal("before")
    w._internal.configure(textsignal=sig)
    sig.set("after")
    return f"internal text follows signal: {shown_text(w._internal) == 'after'}"


def _int_opt(name, value):
    def f(w):
        w._internal.configure(**{name: value})
        return f"internal configure({name}=...) ok"
    return f


def _int_has(name):
    return lambda w: f"internal has {name}: {callable(getattr(w._internal, name, None))}"


GAP_CHECKS = [
    ("Checkbox", "textsignal", _sig, ("textsignal", "label", "text"), _int_textsignal),
    ("Switch", "textsignal", _sig, ("textsignal", "label", "text"), _int_textsignal),
    ("ToggleButton", "textsignal", _sig, ("textsignal", "label", "text"), _int_textsignal),
    ("Badge", "textsignal", _sig, ("textsignal",), _int_textsignal),
    ("Radio", "textsignal", _sig, ("textsignal", "label", "text"), None),
    ("Checkbox", "localize", lambda: False, ("localize",), None),
    ("Switch", "localize", lambda: False, ("localize",), None),
    ("ToggleButton", "localize", lambda: False, ("localize",), None),
    ("Badge", "localize", lambda: False, ("localize",), None),
    ("Checkbox", "icon", lambda: "star", (), _int_opt("icon", "star")),
    ("Select", "placeholder", lambda: "p", (), None),
    ("NumberField", "placeholder", lambda: "p", (), None),
    ("DateField", "placeholder", lambda: "p", (), None),
    ("TimeField", "placeholder", lambda: "p", (), None),
    ("Select", "justify", lambda: "right", (), None),
    ("DateField", "justify", lambda: "right", (), None),
    ("TimeField", "justify", lambda: "right", (), None),
    ("PasswordField", "justify", lambda: "right", (), None),
    ("PathField", "justify", lambda: "right", (), None),
    ("Select", "font", lambda: "code", (), None),
    ("DateField", "font", lambda: "code", (), None),
    ("SelectButton", "show_arrow", lambda: False, (), None),
    ("SelectButton", "icon_only", lambda: True, (), None),
    ("Tree", "show_separators", lambda: True, (), None),
    ("TextArea", None, None, ("undo_block",), _int_has("undo_block_start")),
    ("DataTable", None, None, ("hide_columns", "unhide_columns", "move_columns", "columns"), _int_has("hide_columns")),
    ("TextField", "show_message", lambda: True, (), None),
    ("Window", None, None, ("size", "position"), _int_has("geometry")),
    ("TextField", "localize", lambda: False, (), None),
    ("Select", None, None, ("on_input",), _int_has("on_input")),
    ("DateField", None, None, ("on_input",), _int_has("on_input")),
    ("TimeField", None, None, ("on_input",), _int_has("on_input")),
    ("DataTable", "show_hscrollbar", lambda: True, (), None),
    ("DataTable", "search_trigger", lambda: "input", (), None),
    ("DataTable", "column_auto_width", lambda: True, (), None),
    ("Gauge", "arc_range", lambda: 270, (), None),
    ("Switch", "icon", lambda: "star", (), None),
    ("RadioGroup", "show_indicator", lambda: False, (), None),
    ("AppShell", None, None, ("sidebar_width", "show_statusbar", "hide_statusbar"), None),
]


def check_gap(wname, kw, sample, attrs, probe):
    cls = getattr(bs, wname)
    if wname in NO_KW_TRIAL:  # builds its own application root: read the class
        return "-", {a: hasattr(cls, a) for a in attrs}, "(class attributes; not built)"
    kw_res = "-"
    if kw is not None:
        try:
            cls(**{kw: sample()})
            kw_res = "ACCEPTED"
        except TypeError:
            kw_res = "TypeError"
        except Exception as e:
            kw_res = type(e).__name__
    w = cls()
    attr_res = {a: hasattr(w, a) for a in attrs}
    try:
        int_res = probe(w) if probe else "-"
    except Exception as e:
        int_res = f"probe raised {type(e).__name__}: {e}"[:80]
    return kw_res, attr_res, int_res


def arm_renames():
    """Renamed paths that matter: do they really reach the internal?"""
    app = bs.App(title="probe")
    with app:
        bs.Column()
        sig = bs.Signal("a")
        r = bs.Radio(label="x", value=1, text_signal=sig)
        sig.set("b")
        print(f"Radio(text_signal=) internal text follows: {shown_text(r._internal) == 'b'}")
        b = bs.Badge("one")
        b.text = "two"
        print(f"Badge.text setter reaches internal: {shown_text(b._internal) == 'two'}")
        lab = bs.Label(textsignal=bs.Signal("y"))
        print(f"Label(textsignal=) reaches internal: {shown_text(lab._internal) == 'y'}")
        c = bs.Checkbox("x", disabled=True)
        print(f"Checkbox disabled -> internal state: {str(c._internal.cget('state'))}")


def arm_check():
    app = bs.App(title="probe")
    with app:
        bs.Column()
        for wname, kw, sample, attrs, probe in GAP_CHECKS:
            kw_res, attr_res, int_res = check_gap(wname, kw, sample, attrs, probe)
            a = ", ".join(f"{k}={'yes' if v else 'no'}" for k, v in attr_res.items()) or "-"
            print(f"{wname}({kw or ''}) kw={kw_res}; attrs {a}; {int_res}")


def arm_scan(verbose):
    rows, holes, _ = collect()
    per = {}
    for p, ic, n, tag, cl in rows:
        per.setdefault((p, ic), []).append((n, tag, cl))
    for (p, ic), items in per.items():
        cand = [f"{n}[{t}]" for n, t, c in items if c.startswith("candidate")]
        via = [f"{n}({c.split(':', 1)[1]})" for n, t, c in items if c.startswith("via-kwargs")]
        ren = [f"{n}{c[7:]}" for n, t, c in items if c.startswith("renamed")]
        tk = [n for n, t, c in items if c == "toolkit"]
        print(f"== {p}  (internal {ic})  items={len(items)} candidates={len(cand)}")
        if cand:
            print("   candidate: " + ", ".join(cand))
        if via:
            print("   via **kwargs (not in signature): " + ", ".join(via))
        if verbose and ren:
            print("   renamed:   " + ", ".join(ren))
        if verbose and tk:
            print("   toolkit:   " + ", ".join(sorted(set(tk))))
    print("\nUNANALYZED (holes, NOT clean):")
    for p, why in holes:
        print(f"   {p}: {why}")
    print(f"\nwrappers analyzed={len(per)} holes={len(holes)} rows={len(rows)}")


def arm_control():
    rows, holes, _ = collect()
    idx = {(p, n): c for p, ic, n, t, c in rows}
    ok = True
    for w in ("Checkbox", "Switch", "ToggleButton"):
        c = idx.get((w, "textsignal"))
        good = c == "candidate"
        ok &= good
        print(f"{'PASS' if good else 'FAIL'} #597 {w}.textsignal expected candidate, got {c}")
    c = idx.get(("Label", "textsignal"))
    good = c == "covered"
    ok &= good
    print(f"{'PASS' if good else 'FAIL'} Label.textsignal expected covered, got {c}")
    c = idx.get(("Badge", "textsignal"))
    good = c == "via-kwargs:accepted"
    ok &= good
    print(f"{'PASS' if good else 'FAIL'} Badge.textsignal (forwarded through **kwargs, absent from"
          f" the signature) expected via-kwargs:accepted, got {c}")
    c = idx.get(("Button", "textsignal"))
    good = c == "covered"
    ok &= good
    print(f"{'PASS' if good else 'FAIL'} Button.textsignal expected covered, got {c}")
    print("CONTROLS", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def arm_siblings():
    rows, holes, _ = collect()
    by = {}
    for p, ic, n, tag, cl in rows:
        if cl == "toolkit":
            continue
        key = (tag if tag.startswith("member:") else "opt", n)
        by.setdefault(key, {"yes": set(), "no": set()})
        by[key]["no" if cl.startswith("candidate") else "yes"].add(p)
    for (tag, n), d in sorted(by.items()):
        if d["yes"] and d["no"]:
            print(f"{n} [{tag}]  exposed on: {', '.join(sorted(d['yes']))}")
            print(f"{' ' * len(n)}   MISSING on: {', '.join(sorted(d['no']))}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default="scan",
                    choices=["scan", "control", "check", "siblings", "renames"])
    ap.add_argument("-v", action="store_true")
    a = ap.parse_args()
    print("bootstack from:", bs.__file__)
    if a.arm == "scan":
        arm_scan(a.v)
    elif a.arm == "control":
        sys.exit(arm_control())
    elif a.arm == "check":
        arm_check()
    elif a.arm == "siblings":
        arm_siblings()
    elif a.arm == "renames":
        arm_renames()


if __name__ == "__main__":
    main()
