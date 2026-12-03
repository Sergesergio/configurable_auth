"""Architecture rules for the modular monolith (see docs/architecture.md)."""

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
APPS_DIR = ROOT / "apps"

LAYERS = ("api", "application", "domain", "infrastructure")

# Layers of the SAME module that each layer may import (besides itself).
ALLOWED_LAYER_IMPORTS = {
    "api": {"application", "domain"},
    "application": {"domain", "infrastructure"},
    "domain": set(),
    "infrastructure": {"domain"},
}

FORBIDDEN_PACKAGE_NAMES = {"common", "shared", "utils", "helpers", "core"}

MODULES = sorted(
    p.name for p in APPS_DIR.iterdir() if p.is_dir() and (p / "apps.py").is_file()
)


def python_files(module):
    return sorted((APPS_DIR / module).rglob("*.py"))


def imported_names(path):
    """Every absolute dotted name a file imports (relative imports resolved)."""
    package = ".".join(path.relative_to(ROOT).with_suffix("").parts).split(".")[:-1]
    tree = ast.parse(path.read_text(), filename=str(path))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package[: len(package) - (node.level - 1)]
                module = ".".join(base + ([node.module] if node.module else []))
            else:
                module = node.module or ""
            names.add(module)
            names.update(f"{module}.{alias.name}" for alias in node.names)
    return names


def layer_of(path, module):
    parts = path.relative_to(APPS_DIR / module).parts
    return parts[0] if parts and parts[0] in LAYERS else None


def cross_module_imports():
    """Yield (source, target, path, name) for every import of another module."""
    for module in MODULES:
        for path in python_files(module):
            for name in imported_names(path):
                parts = name.split(".")
                if (
                    len(parts) >= 2
                    and parts[0] == "apps"
                    and parts[1] in MODULES
                    and parts[1] != module
                ):
                    yield module, parts[1], path, name


def test_modules_were_discovered():
    assert MODULES


@pytest.mark.parametrize("module", MODULES)
def test_module_structure(module):
    base = APPS_DIR / module
    assert (base / "public.py").is_file(), f"{module} needs a public.py"
    for layer in LAYERS:
        assert (base / layer / "__init__.py").is_file(), f"{module} is missing {layer}/"


def test_layers_only_import_allowed_layers():
    violations = []
    for module in MODULES:
        for path in python_files(module):
            layer = layer_of(path, module)
            if layer is None:
                continue
            for name in imported_names(path):
                parts = name.split(".")
                if parts[:2] != ["apps", module] or len(parts) < 3 or parts[2] not in LAYERS:
                    continue
                target = parts[2]
                if target != layer and target not in ALLOWED_LAYER_IMPORTS[layer]:
                    violations.append(
                        f"{path.relative_to(ROOT)}: {layer} must not import {target} ({name})"
                    )
    assert not violations, "\n".join(sorted(violations))


def test_modules_only_import_each_others_public_interface():
    violations = []
    for _source, _target, path, name in cross_module_imports():
        parts = name.split(".")
        if len(parts) >= 3 and parts[2] != "public":
            violations.append(f"{path.relative_to(ROOT)}: imports {name}; use apps.<module>.public")
    assert not violations, "\n".join(sorted(set(violations)))


def test_modules_have_no_circular_dependencies():
    graph = {m: set() for m in MODULES}
    for source, target, _path, _name in cross_module_imports():
        graph[source].add(target)

    visiting, done = set(), set()

    def visit(node, trail):
        if node in done:
            return
        if node in visiting:
            pytest.fail("Circular module dependency: " + " -> ".join([*trail, node]))
        visiting.add(node)
        for nxt in sorted(graph[node]):
            visit(nxt, [*trail, node])
        visiting.discard(node)
        done.add(node)

    for module in MODULES:
        visit(module, [])


def test_no_generic_shared_packages():
    found = sorted(
        p.name for p in APPS_DIR.iterdir() if p.is_dir() and p.name in FORBIDDEN_PACKAGE_NAMES
    )
    assert not found, f"generic shared packages are not allowed: {found}"
