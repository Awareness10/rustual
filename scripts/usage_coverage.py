"""How much of the Textual API that real code uses works in rustual-py: a usage-weighted coverage.

    cd crates/rustual-py
    uv run --with textual==8.2.8 python ../../scripts/usage_coverage.py fetch CORPUS_DIR
    uv run --with textual==8.2.8 python ../../scripts/usage_coverage.py scan CORPUS_DIR

``fetch`` downloads the corpus into ``CORPUS_DIR`` (wheels of popular Textual apps from PyPI, and
Textual's own ``examples`` and ``docs/examples`` at the measured version); nothing is installed
or run: ``scan`` reads the sources with ``ast``. Each corpus is reported separately:

* ``apps``: the apps in ``APPS`` (one app per package),
* ``examples``: Textual's example apps (one per file),
* ``docs``: the snippets of Textual's docs (one per file).

A *use* is a Textual name the code refers to: an import from ``textual.*``, a constructor call,
or an attribute of a Textual object (``self.query_one``, ``event.button``, ``table.add_row``).
Attributes are only counted when the object's type is known: imports, subclasses (``self``),
``query_one(T)``, annotations, assignments and the return annotations of Textual's own API.
Handler hooks (``on_*``, ``watch_*``, ...) aren't uses (rustual runs those natively).

Each use is *full* (rustual has it), *partial* (it has it, but it is a stub, or it can't take a
keyword argument the code passes) or *missing*. Headline: the share of distinct (app, name)
pairs that work, so a name counts once per app that uses it, however often.
"""

from __future__ import annotations

import ast
import importlib
import inspect
import subprocess
import sys
import textwrap
import typing
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from api_coverage import HOOKS, MODULES, is_stub

TEXTUAL_VERSION = "8.2.8"
#: Popular apps built on Textual (PyPI names). `textual-dev` is left out: Textual's own tool.
APPS = [
    "posting",
    "toolong",
    "frogmouth",
    "dolphie",
    "elia-chat",
    "oterm",
    "harlequin",
    "memray",
    "trogon",
    "browsr",
    "bagels",
    "smassh",
    "textual-paint",
    "dooit",
    "kupo",
    "sqlit-tui",
    "lazy-github",
]
#: Methods whose result is the widget type passed in (``query_one(DataTable)``).
QUERY_ONE = {"query_one", "query_exactly_one", "get_child_by_type", "query_one_optional", "query_ancestor"}


# ----------------------------------------------------------------------------------- fetch


def fetch(corpus: Path) -> None:
    wheels, apps = corpus / "wheels", corpus / "apps"
    wheels.mkdir(parents=True, exist_ok=True)
    for app in APPS:
        subprocess.run(
            ["uvx", "pip", "download", "--no-deps", "--only-binary=:all:", "-q", "-d", str(wheels), app],
            check=False,
        )
    for wheel in sorted(wheels.glob("*.whl")):
        target = apps / wheel.name.split("-")[0]
        with zipfile.ZipFile(wheel) as zf:
            for name in zf.namelist():
                if name.endswith(".py"):
                    zf.extract(name, target)
    source = corpus / "textual-src"
    if not source.exists():
        subprocess.run(
            ["git", "-c", "advice.detachedHead=false", "clone", "-q", "--depth", "1", "--branch", f"v{TEXTUAL_VERSION}",
             "https://github.com/Textualize/textual.git", str(source)],
            check=True,
        )  # fmt: skip


# ------------------------------------------------------------------------------ references


@dataclass(frozen=True)
class Ref:
    """A Textual object by import path: ``Ref("textual.widgets", ("Button", "Pressed"))``."""

    module: str
    chain: tuple[str, ...] = ()

    def attr(self, name: str) -> Ref:
        return Ref(self.module, (*self.chain, name))

    @property
    def name(self) -> str:
        return ".".join((self.module, *self.chain))


_missing = object()


def _import(module: str) -> Any:
    try:
        return importlib.import_module(module)
    except Exception:  # any import failure means "not there"
        return _missing


def resolve(ref: Ref, lib: str) -> Any:
    """The object ``ref`` names in ``lib`` ("textual" or "rustual"), or ``_missing``."""
    obj = _import(lib + ref.module[len("textual") :])
    for name in ref.chain:
        if obj is _missing:
            return _missing
        obj = getattr(obj, name, _missing)
    return obj


def _public_index() -> dict[int, Ref]:
    """Textual classes by identity -> their public import path (``textual.widgets.DataTable``).

    ``textual.widgets`` first, then the public module that defines the class, then any public
    module that re-exports it."""
    index: dict[int, Ref] = {}
    import pkgutil

    widgets = _import("textual.widgets")
    sources = [("textual.widgets", widgets, list(widgets.__all__), False)]
    for info in pkgutil.iter_modules(widgets.__path__):  # textual.widgets.text_area, ...
        if not info.name.startswith("_"):
            module = _import(f"textual.widgets.{info.name}")
            if module is not _missing:
                sources.append((module.__name__, module, dir(module), False))
    for m in MODULES:
        module = _import(f"textual.{m}")
        if module is not _missing:
            sources.append((module.__name__, module, dir(module), True))
    for own_only in (True, False):
        for module_name, module, names, check_owner in sources:
            for name in names:
                obj = getattr(module, name, None)
                if not inspect.isclass(obj) or not obj.__module__.startswith("textual"):
                    continue
                if own_only and check_owner and obj.__module__ != module_name:
                    continue
                index.setdefault(id(obj), Ref(module_name, (name,)))
                for inner, value in vars(obj).items():
                    if inspect.isclass(value) and not inner.startswith("_"):
                        index.setdefault(id(value), Ref(module_name, (name, inner)))
    return index


PUBLIC: dict[int, Ref] = {}


def ref_of(cls: Any) -> Ref | None:
    if not inspect.isclass(cls) or not getattr(cls, "__module__", "").startswith("textual"):
        return None
    if id(cls) in PUBLIC:
        return PUBLIC[id(cls)]
    return Ref(cls.__module__, tuple(cls.__qualname__.split(".")))


def attributes(obj: Any) -> set[str]:
    """Public attributes of a class, including those its ``__init__`` methods assign."""
    names = {n for n in dir(obj) if not n.startswith("_")}
    for klass in getattr(obj, "__mro__", ()):
        init = vars(klass).get("__init__")
        try:
            tree = ast.parse(textwrap.dedent(inspect.getsource(init)))
        except (OSError, TypeError, SyntaxError):
            continue
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.ctx, ast.Store)
                and isinstance(node.value, ast.Name)
                and node.value.id == "self"
                and not node.attr.startswith("_")
            ):
                names.add(node.attr)
    return names


_ATTRS: dict[tuple[Ref, str], set[str] | None] = {}


def counterpart(ref: Ref) -> Any:
    """rustual's object for ``ref``: at the same path, else (for a type Textual's code reaches
    through annotations, like ``Logger``) a rustual class of the same name in any module."""
    obj = resolve(ref, "rustual")
    if obj is not _missing or len(ref.chain) != 1:
        return obj
    for name, module in list(sys.modules.items()):
        if name.startswith("rustual") and module is not None:
            candidate = getattr(module, ref.chain[0], None)
            if inspect.isclass(candidate) and candidate.__module__.startswith("rustual"):
                return candidate
    return _missing


def attrs_of(ref: Ref, lib: str) -> set[str] | None:
    key = (ref, lib)
    if key not in _ATTRS:
        if ref == STYLES:  # `widget.styles`: an instance (rustual serves properties dynamically)
            widget = resolve(Ref("textual.widget", ("Widget",)), lib)
            _ATTRS[key] = {n for n in dir(widget().styles) if not n.startswith("_")}
        else:
            obj = resolve(ref, lib) if lib == "textual" else counterpart(ref)
            _ATTRS[key] = None if obj is _missing else attributes(obj)
    return _ATTRS[key]


#: Stand-in for the type of ``widget.styles``.
STYLES = Ref("textual.css.styles", ("RenderStyles",))


def annotation_ref(annotation: Any, namespace: dict[str, Any]) -> Ref | None:
    """The Textual class an annotation names (the first one, for unions / generics)."""
    if isinstance(annotation, str):
        text = annotation.split("[")[0].split("|")[0].strip().strip("'\"")
        obj: Any = namespace.get(text.split(".")[0], _missing)
        for part in text.split(".")[1:]:
            obj = getattr(obj, part, _missing)
        return ref_of(obj) if obj is not _missing else None
    ref = ref_of(annotation) or ref_of(typing.get_origin(annotation))
    if ref:
        return ref
    for arg in typing.get_args(annotation):
        ref = annotation_ref(arg, namespace)
        if ref:
            return ref
    return None


def returns(ref: Ref, name: str, call: bool) -> Ref | None:
    """The type of ``<instance of ref>.name`` (``call``: of calling it), from Textual's annotations."""
    if ref == Ref("textual.widget", ("Widget",)) and name == "styles":
        return STYLES
    cls = resolve(ref, "textual")
    if cls is _missing or not inspect.isclass(cls):
        return None
    value = inspect.getattr_static(cls, name, _missing)
    if inspect.isclass(value):
        return ref_of(value)
    func = value.fget if isinstance(value, property) else getattr(value, "__func__", value)
    if isinstance(value, property) == call and not (call and inspect.isfunction(func)):
        if not isinstance(value, property):
            return None
    annotation = getattr(func, "__annotations__", {}).get("return")
    if annotation is None:
        return None
    namespace = vars(sys.modules.get(getattr(func, "__module__", ""), typing))
    return annotation_ref(annotation, namespace)


# ------------------------------------------------------------------------------------ scan


@dataclass
class Use:
    name: str  # "textual.widgets.DataTable.add_row", "textual.widgets.DataTable()"
    status: str  # full / partial / missing
    why: str = ""


@dataclass
class App:
    name: str
    files: list[Path]
    uses: list[Use] = field(default_factory=list)
    classes: dict[str, tuple[ast.ClassDef, dict[str, Ref]]] = field(default_factory=dict)


def bindings(tree: ast.Module) -> dict[str, Ref]:
    """Names bound to Textual modules / objects by the file's imports."""
    out: dict[str, Ref] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] == "textual":
            for alias in node.names:
                if alias.name != "*":
                    submodule = f"{node.module}.{alias.name}"
                    value = getattr(_import(node.module), alias.name, _missing)
                    if _import(submodule) is not _missing:
                        ref = Ref(submodule)
                    elif inspect.ismodule(value) and value.__name__.startswith("textual"):
                        ref = Ref(value.__name__)  # `from textual.app import events`
                    else:
                        ref = ref_of(value) or Ref(node.module, (alias.name,))
                    out[alias.asname or alias.name] = ref
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] == "textual":
                    out[alias.asname or "textual"] = Ref(alias.name if alias.asname else "textual")
    return out


class Scanner:
    def __init__(self, app: App) -> None:
        self.app = app

    # --- types

    def class_ref(self, name: str, seen: frozenset[str] = frozenset()) -> Ref | None:
        """The Textual class a class of the app derives from."""
        if name not in self.app.classes or name in seen:
            return None
        node, binds = self.app.classes[name]
        for base in node.bases:
            ref = self.expr_ref(base, binds, {}, None)
            if ref and resolve(ref, "textual") is not _missing:
                return ref
            if isinstance(base, (ast.Name, ast.Attribute)):
                base_name = base.id if isinstance(base, ast.Name) else base.attr
                ref = self.class_ref(base_name, seen | {name})
                if ref:
                    return ref
        return None

    def expr_ref(self, node: ast.AST, binds: dict[str, Ref], local: dict[str, Ref], cls: str | None) -> Ref | None:
        """The Textual type (or object, for names of classes) of an expression, if known."""
        if isinstance(node, ast.Name):
            if node.id == "self" and cls:
                return self.class_ref(cls)
            if node.id in local:
                return local[node.id]
            if node.id in binds:
                return binds[node.id]
            if node.id in self.app.classes:
                return self.class_ref(node.id)
            return None
        if isinstance(node, ast.Attribute):
            if isinstance(node.value, ast.Name) and node.value.id == "self" and cls:
                attr_type = self.self_attrs(cls, binds).get(node.attr)
                if attr_type:
                    return attr_type
            base = self.expr_ref(node.value, binds, local, cls)
            if base is None:
                return None
            target = resolve(base, "textual")
            if inspect.ismodule(target):
                sub = f"{base.module}.{node.attr}"
                return Ref(sub) if _import(sub) is not _missing else base.attr(node.attr)
            if inspect.isclass(target) and inspect.isclass(getattr(target, node.attr, None)):
                return ref_of(getattr(target, node.attr)) or base.attr(node.attr)
            return returns(base, node.attr, call=False)
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Attribute) and func.attr in QUERY_ONE:
                args = [a for a in node.args if not isinstance(a, ast.Constant)]
                expect = next((k.value for k in node.keywords if k.arg == "expect_type"), None)
                target = expect or (args[0] if args else None)
                if target is not None:
                    return self.expr_ref(target, binds, local, cls)
                return Ref("textual.widget", ("Widget",))
            callee = self.expr_ref(func, binds, local, cls)
            if callee and inspect.isclass(resolve(callee, "textual")):
                return callee
            if isinstance(func, ast.Attribute):
                base = self.expr_ref(func.value, binds, local, cls)
                if base:
                    return returns(base, func.attr, call=True)
            return None
        if isinstance(node, ast.Await):
            return self.expr_ref(node.value, binds, local, cls)
        return None

    def self_attrs(self, cls: str, binds: dict[str, Ref]) -> dict[str, Ref]:
        """``self.x`` types of an app class: class annotations and ``self.x = Widget(...)``."""
        cache = getattr(self, "_self_attrs", {})
        self._self_attrs = cache
        if cls in cache:
            return cache[cls]
        cache[cls] = {}
        node, binds = self.app.classes[cls]
        out: dict[str, Ref] = {}
        for item in node.body:
            if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                ref = self.expr_ref(item.annotation, binds, {}, None)
                if ref:
                    out[item.target.id] = ref
        for sub in ast.walk(node):
            if isinstance(sub, ast.Assign) and len(sub.targets) == 1:
                target = sub.targets[0]
                if (
                    isinstance(target, ast.Attribute)
                    and isinstance(target.value, ast.Name)
                    and target.value.id == "self"
                ):
                    ref = self.expr_ref(sub.value, binds, {}, None)
                    if ref and inspect.isclass(resolve(ref, "textual")):
                        out.setdefault(target.attr, ref)
        cache[cls] = out
        return out

    def own_init(self, func: ast.AST) -> bool:
        """Whether ``func`` names an app class that has its own ``__init__`` (or is decorated,
        e.g. a dataclass), so its keyword arguments aren't Textual's."""
        name = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else None
        seen: set[str] = set()
        while name in self.app.classes and name not in seen:
            seen.add(name)
            node, _ = self.app.classes[name]
            if node.decorator_list or any(
                isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name == "__init__"
                for item in node.body
            ):
                return True
            base = node.bases[0] if node.bases else None
            name = base.id if isinstance(base, ast.Name) else base.attr if isinstance(base, ast.Attribute) else None
        return False

    # --- uses

    def record(self, name: str, status: str, why: str = "") -> None:
        self.app.uses.append(Use(name, status, why))

    def check_call(self, ours: Any, call: ast.Call) -> str:
        """Why ``ours`` can't take the call's keyword arguments ("" if it can)."""
        if inspect.isfunction(ours) and is_stub(ours):
            return "stub"
        try:
            params = inspect.signature(ours).parameters.values()
        except (TypeError, ValueError):
            return ""
        if any(p.kind is p.VAR_KEYWORD for p in params):
            return ""
        names = {p.name for p in params if p.kind is not p.POSITIONAL_ONLY}
        bad = [k.arg for k in call.keywords if k.arg and k.arg not in names]
        return f"no {', '.join(bad)}=" if bad else ""

    def use_attr(self, base: Ref, attr: str, call: ast.Call | None) -> None:
        if attr.startswith(HOOKS):
            return
        theirs = attrs_of(base, "textual")
        if theirs is None or attr not in theirs:
            return  # the app's own attribute, or not a class we know
        name = f"{base.name}.{attr}"
        ours = attrs_of(base, "rustual")
        if ours is None or attr not in ours:
            self.record(name, "missing")
            return
        why = ""
        if call is not None and base != STYLES:
            obj = counterpart(base)
            why = self.check_call(getattr(obj, attr, None), call) if obj is not _missing else ""
        self.record(name, "partial" if why else "full", why)

    def scan_file(self, tree: ast.Module, binds: dict[str, Ref]) -> None:
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] == "textual":
                for alias in node.names:
                    if alias.name == "*":
                        continue
                    ref = Ref(node.module, (alias.name,))  # as written: rustual must have it there
                    ok = resolve(ref, "rustual") is not _missing
                    self.record(f"import {ref.name}", "full" if ok else "missing")
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split(".")[0] == "textual":
                        ok = _import("rustual" + alias.name[len("textual") :]) is not _missing
                        self.record(f"import {alias.name}", "full" if ok else "missing")
        self.walk(tree, binds, {}, None)

    def walk(self, node: ast.AST, binds: dict[str, Ref], local: dict[str, Ref], cls: str | None) -> None:
        if isinstance(node, ast.ClassDef):
            for child in node.body:
                self.walk(child, binds, {}, node.name)
            return
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            local = dict(local)
            for arg in [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]:
                if arg.annotation is not None:
                    ref = self.expr_ref(arg.annotation, binds, local, cls)
                    if ref:
                        local[arg.arg] = ref
            # Locals: annotated or assigned from an expression of known type (in order).
            for sub in ast.walk(node):
                if isinstance(sub, ast.AnnAssign) and isinstance(sub.target, ast.Name):
                    ref = self.expr_ref(sub.annotation, binds, local, cls)
                    if ref:
                        local[sub.target.id] = ref
                elif isinstance(sub, ast.Assign) and len(sub.targets) == 1 and isinstance(sub.targets[0], ast.Name):
                    ref = self.expr_ref(sub.value, binds, local, cls)
                    if ref and inspect.isclass(resolve(ref, "textual")):
                        local[sub.targets[0].id] = ref
                elif isinstance(sub, ast.withitem) and isinstance(sub.optional_vars, ast.Name):
                    ref = self.expr_ref(sub.context_expr, binds, local, cls)
                    if ref and inspect.isclass(resolve(ref, "textual")):
                        local[sub.optional_vars.id] = ref
                elif isinstance(sub, (ast.For, ast.AsyncFor)) and isinstance(sub.target, ast.Name):
                    it = sub.iter
                    if isinstance(it, ast.Call) and isinstance(it.func, ast.Attribute) and it.func.attr == "query":
                        if it.args and not isinstance(it.args[0], ast.Constant):
                            ref = self.expr_ref(it.args[0], binds, local, cls)
                            if ref:
                                local[sub.target.id] = ref
            for child in node.body:
                self.walk(child, binds, local, cls)
            for deco in node.decorator_list:
                self.walk(deco, binds, local, cls)
            return
        if isinstance(node, ast.Call):
            callee = self.expr_ref(node.func, binds, local, cls)
            target = resolve(callee, "textual") if callee else _missing
            if callee and inspect.isclass(target):
                if node.keywords and callee != STYLES and not self.own_init(node.func):
                    ours = counterpart(callee)
                    if ours is _missing:
                        self.record(f"{callee.name}()", "missing")
                    else:
                        why = self.check_call(ours, node)
                        self.record(f"{callee.name}()", "partial" if why else "full", why)
            elif isinstance(node.func, ast.Attribute):
                base = self.expr_ref(node.func.value, binds, local, cls)
                if base and not inspect.ismodule(resolve(base, "textual")):
                    self.use_attr(base, node.func.attr, node)
                for child in [*node.args, *node.keywords]:
                    self.walk(child, binds, local, cls)
                self.walk(node.func.value, binds, local, cls)
                return
        elif isinstance(node, ast.Attribute):
            base = self.expr_ref(node.value, binds, local, cls)
            if base and not inspect.ismodule(resolve(base, "textual")):
                self.use_attr(base, node.attr, None)
        for child in ast.iter_child_nodes(node):
            self.walk(child, binds, local, cls)


def scan_app(app: App) -> None:
    trees = []
    for path in app.files:
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        binds = bindings(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                app.classes.setdefault(node.name, (node, binds))
        trees.append((tree, binds))
    scanner = Scanner(app)
    for tree, binds in trees:
        scanner.scan_file(tree, binds)


def corpora(corpus: Path) -> dict[str, list[App]]:
    def uses_textual(path: Path) -> bool:
        text = path.read_text(encoding="utf-8", errors="replace")
        return "textual" in text

    out: dict[str, list[App]] = {"apps": [], "examples": [], "docs": []}
    for app_dir in sorted((corpus / "apps").iterdir()):
        files = [p for p in sorted(app_dir.rglob("*.py")) if uses_textual(p)]
        if files:
            out["apps"].append(App(app_dir.name, files))
    source = corpus / "textual-src"
    for path in sorted((source / "examples").glob("*.py")):
        out["examples"].append(App(path.stem, [path]))
    for path in sorted((source / "docs" / "examples").rglob("*.py")):
        if uses_textual(path):
            out["docs"].append(App(str(path.relative_to(source / "docs" / "examples")), [path]))
    return out


def report(label: str, apps: list[App]) -> None:
    pairs: dict[tuple[str, str], str] = {}  # (app, name) -> best status
    rank = {"missing": 0, "partial": 1, "full": 2}
    occurrences = Counter(u.status for a in apps for u in a.uses)
    reasons: dict[str, Counter[str]] = defaultdict(Counter)
    for app in apps:
        for use in app.uses:
            key = (app.name, use.name)
            if key not in pairs or rank[use.status] < rank[pairs[key]]:
                pairs[key] = use.status  # the worst status the app meets
            if use.why:
                reasons[use.name][use.why] += 1
    counts = Counter(pairs.values())
    total = sum(counts.values())
    clean = sum(
        1
        for app in apps
        if all(s == "full" for (a, n), s in pairs.items() if a == app.name and n.startswith("import "))
    )
    occ_total = sum(occurrences.values())
    print(f"### {label}: {len(apps)} apps, {total} distinct (app, name) uses, {occ_total} uses in all\n")
    print("| Measure | Works | Partial | Missing |\n|---|---|---|---|")
    print(
        f"| Distinct per app | **{100 * counts['full'] / total:.0f}%** | {100 * counts['partial'] / total:.1f}% "
        f"| {100 * counts['missing'] / total:.1f}% |"
    )
    print(
        f"| Every use | {100 * occurrences['full'] / occ_total:.0f}% | {100 * occurrences['partial'] / occ_total:.1f}% "
        f"| {100 * occurrences['missing'] / occ_total:.1f}% |"
    )
    print(f"\nApps whose every `textual` import resolves: {clean}/{len(apps)}\n")
    by_name: dict[str, list[str]] = defaultdict(list)
    for (app, name), status in pairs.items():
        if status != "full":
            by_name[name].append(app)
    ranked = sorted(by_name.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    print("| Not (fully) working | Apps | Why |\n|---|---|---|")
    for name, users in ranked[:40]:
        status = "partial: " + ", ".join(reasons[name]) if reasons[name] else "missing"
        print(f"| `{name}` | {len(users)} | {status} |")
    print()


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[1] not in ("fetch", "scan"):
        print(__doc__)
        return 2
    corpus = Path(sys.argv[2])
    if sys.argv[1] == "fetch":
        fetch(corpus)
        return 0
    PUBLIC.update(_public_index())
    for label, apps in corpora(corpus).items():
        for app in apps:
            scan_app(app)
        report(label, apps)
    return 0


if __name__ == "__main__":
    sys.exit(main())
