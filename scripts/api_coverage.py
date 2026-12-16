"""Measure how much of Textual's public Python API exists in rustual (used for features.md).

    cd crates/rustual-py && uv run --with textual==8.2.8 python ../../scripts/api_coverage.py

Counts public names only: names defined in each Textual module (not re-imported ones), the
public attributes of ``App``, ``Screen``, ``Widget`` and ``widget.styles``, and those of each
widget class beyond the ``Widget`` base. Handler hooks (``on_*``, ``watch_*``, ``validate_*``,
``compute_*``) and ``action_*`` methods are left out, since rustual runs those natively.

Each name is counted once, under the Textual class that defines it: ``Screen`` doesn't count
``Widget``'s names again, and a name that several widgets inherit (``ScrollView.refresh_line``)
counts once, credited by the share of those widgets that have it in rustual.

A name that exists is *partial* when it is a stub (``pass`` / ``...`` / ``NotImplementedError``),
lacks some of Textual's parameters, or is another kind of object (a property for a method).
Behaviour isn't measured here: the behaviour percentages in features.md stay estimates, and
``scripts/usage_coverage.py`` weighs the names by how real apps use them.
"""

from __future__ import annotations

import ast
import importlib
import inspect
import sys
import textwrap
from collections import defaultdict
from typing import Any

MODULES = [
    "app",
    "screen",
    "widget",
    "containers",
    "binding",
    "reactive",
    "message",
    "events",
    "color",
    "command",
    "content",
    "geometry",
    "validation",
    "worker",
    "theme",
    "markup",
    "pilot",
    "css.query",
    "css.scalar",
    "dom",
    "timer",
    "signal",
    "fuzzy",
    "highlight",
    "coordinate",
    "strip",
    "style",
    "suggester",
    "keys",
    "actions",
    "await_complete",
    "cache",
    "getters",
    "lazy",
    "design",
    "notifications",
    "system_commands",
    "types",
    "errors",
]
HOOKS = ("_", "on_", "watch_", "validate_", "compute_", "action_")
_MISSING = object()


def public(obj: object) -> set[str]:
    return {n for n in dir(obj) if not n.startswith("_")}


def api(names: set[str]) -> set[str]:
    return {n for n in names if not n.startswith(HOOKS)}


def module_names(module: object) -> set[str]:
    """Public names defined in ``module`` itself (classes, functions, UPPER_CASE constants)."""
    source = inspect.getsource(module)
    names = set()
    for name in public(module):
        obj = getattr(module, name)
        if inspect.ismodule(obj) or name in ("annotations", "TYPE_CHECKING"):
            continue
        owner = getattr(obj, "__module__", None)
        if owner is None:
            if name.isupper() and (f"\n{name} =" in source or f"\n{name}:" in source):
                names.add(name)
        elif owner == module.__name__:
            names.add(name)
    return names


# ------------------------------------------------------------------------------ partial checks


def _unwrap(obj: Any) -> Any:
    if isinstance(obj, (staticmethod, classmethod)):
        return obj.__func__
    return obj


def kind(obj: Any) -> str:
    obj = _unwrap(obj)
    if inspect.isclass(obj):
        return "class"
    if inspect.isfunction(obj) or inspect.isbuiltin(obj) or inspect.ismethoddescriptor(obj):
        return "function"
    return "value"  # properties, descriptors, constants


def is_stub(func: Any) -> bool:
    """A function whose body is only ``pass``, ``...`` or ``raise NotImplementedError``."""
    try:
        tree = ast.parse(textwrap.dedent(inspect.getsource(inspect.unwrap(func))))
    except (OSError, TypeError, SyntaxError):
        return False
    node = tree.body[0] if tree.body else None
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return False
    body = [
        s
        for s in node.body
        if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str))
    ]
    if not body:
        return True
    if len(body) == 1:
        s = body[0]
        if isinstance(s, ast.Pass) or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)):
            return True
        if isinstance(s, ast.Raise) and "NotImplementedError" in ast.unparse(s):
            return True
    return False


def missing_parameters(theirs: Any, ours: Any) -> list[str]:
    """Textual's parameters (by name) that ours can't take."""
    try:
        their_sig, our_sig = inspect.signature(theirs), inspect.signature(ours)
    except (TypeError, ValueError):
        return []
    our_params = our_sig.parameters.values()
    names = {p.name for p in our_params}
    var_kw = any(p.kind is p.VAR_KEYWORD for p in our_params)
    var_pos = any(p.kind is p.VAR_POSITIONAL for p in our_params)
    missing = []
    for p in their_sig.parameters.values():
        if p.name in ("self", "cls") or p.name.startswith("_") or p.name in names:
            continue
        if (p.kind is p.VAR_KEYWORD and var_kw) or (p.kind is p.VAR_POSITIONAL and var_pos):
            continue
        if p.kind in (p.VAR_KEYWORD, p.VAR_POSITIONAL):
            missing.append(("**" if p.kind is p.VAR_KEYWORD else "*") + p.name)
        elif not (var_kw and p.kind is not p.POSITIONAL_ONLY):
            missing.append(p.name)
    return missing


def partial_reason(theirs: Any, ours: Any) -> str | None:
    """Why ``ours`` only partly stands in for ``theirs`` (``None`` if it fully does)."""
    if ours is _MISSING or theirs is _MISSING:
        return None  # served dynamically (e.g. `styles` properties): nothing to compare
    their_kind, our_kind = kind(theirs), kind(ours)
    if their_kind != our_kind and "value" not in (their_kind, our_kind):
        return f"{our_kind}, not {their_kind}"
    # A property for a method (or the reverse): `app.is_mounted` vs `app.is_mounted(widget)`.
    if {their_kind, our_kind} == {"function", "value"} and callable(_unwrap(theirs)) != callable(_unwrap(ours)):
        return f"{our_kind}, not {their_kind}"
    theirs, ours = _unwrap(theirs), _unwrap(ours)
    if inspect.isfunction(ours) and is_stub(ours):
        return "stub"
    if callable(theirs) and callable(ours):
        missing = missing_parameters(theirs, ours)
        if missing:
            return "no " + ", ".join(missing)
    return None


def static(owner: Any, name: str) -> Any:
    target = owner if inspect.isclass(owner) or inspect.ismodule(owner) else type(owner)
    try:
        return inspect.getattr_static(target, name)
    except AttributeError:
        return _MISSING


# ------------------------------------------------------------------------------------ tally


class Tally:
    """Present / partial / total per name, each name counted once (see the module docstring)."""

    def __init__(self) -> None:
        # key -> list of statuses ("full" / "partial" / "missing"), one per row it appears in
        self.statuses: dict[tuple[str, str], list[str]] = defaultdict(list)
        self.partials: dict[str, str] = {}

    def add(self, key: tuple[str, str], status: str) -> None:
        self.statuses[key].append(status)

    def totals(self) -> tuple[float, float, int]:
        present = partial = 0.0
        for statuses in self.statuses.values():
            present += sum(s != "missing" for s in statuses) / len(statuses)
            partial += sum(s == "partial" for s in statuses) / len(statuses)
        return present, partial, len(self.statuses)


def row(
    tally: Tally,
    label: str,
    theirs: Any,
    ours: Any,
    want: set[str],
    owner_of: Any = None,
) -> None:
    have = public(ours) if ours is not None else set()
    missing, partial = sorted(want - have), []
    for name in sorted(want):
        owner = owner_of(name) if owner_of else label
        if name not in have:
            tally.add((owner, name), "missing")
            continue
        reason = partial_reason(static(theirs, name), static(ours, name))
        if reason:
            partial.append(name)
            tally.partials[f"{label.split('`')[1]}.{name}"] = reason
        tally.add((owner, name), "partial" if reason else "full")
    present = len(want & have)
    pct = 100 * present / len(want) if want else 100
    shown = ", ".join(missing[:10]) + (", …" if len(missing) > 10 else "")
    print(f"| {label} | {present}/{len(want)} | {pct:.0f}% | {len(partial) or ''} | {shown} |")


def total(label: str, tally: Tally) -> None:
    present, partial, count = tally.totals()
    print(f"| **{label}** | **{present:.0f}/{count}** | **{100 * present / count:.0f}%** | **{partial:.0f}** | |\n")


def defining_class(cls: type, name: str) -> str:
    """The class in ``cls``'s MRO that defines ``name`` (its qualified name)."""
    for klass in cls.__mro__:
        if name in vars(klass):
            return f"{klass.__module__}.{klass.__qualname__}"
    return f"{cls.__module__}.{cls.__qualname__}"


def main() -> int:
    import textual.widgets
    from textual.app import App as TApp
    from textual.screen import Screen as TScreen
    from textual.widget import Widget as TWidget

    import rustual.widgets
    from rustual.app import App as RApp
    from rustual.screen import Screen as RScreen
    from rustual.widget import Widget as RWidget

    header = "| {} | Names | % | Partial | Missing |\n|---|---|---|---|---|"
    print(header.format("Module"))
    modules = Tally()
    for name in MODULES:
        textual_module = importlib.import_module(f"textual.{name}")
        try:
            ours = importlib.import_module(f"rustual.{name}")
        except ImportError:
            ours = None
        row(modules, f"`textual.{name}`", textual_module, ours, module_names(textual_module))
    total("Modules", modules)

    print(header.format("Class"))
    classes = Tally()
    base = public(TWidget)
    pairs: list[tuple[str, Any, Any, set[str]]] = [
        ("`Widget` (base)", TWidget, RWidget, api(base)),
        ("`App`", TApp, RApp, api(public(TApp))),
        ("`Screen`", TScreen, RScreen, api(public(TScreen))),
        # Instances: rustual's `Styles` serves properties from `__getattr__` (listed by `__dir__`).
        ("`Styles` (`widget.styles`)", TWidget().styles, RWidget().styles, api(public(TWidget().styles))),
    ]
    for name in textual.widgets.__all__:
        cls = getattr(textual.widgets, name)
        if inspect.isclass(cls):
            pairs.append((f"`{name}`", cls, getattr(rustual.widgets, name, None), api(public(cls) - base)))
    for label, theirs, ours, want in pairs:
        cls = theirs if inspect.isclass(theirs) else type(theirs)
        row(classes, label, theirs, ours, want, lambda n, cls=cls: defining_class(cls, n))
    total("Classes", classes)

    print("| Partial | Why |\n|---|---|")
    for name, reason in sorted({**modules.partials, **classes.partials}.items()):
        print(f"| `{name}` | {reason} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
