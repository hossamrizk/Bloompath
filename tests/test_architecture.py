import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "bloompath"
INNER_LAYERS = ["domain", "ports", "application"]
FORBIDDEN = ("fastapi", "langgraph", "langchain", "openai", "sqlite3", "sqlalchemy", "alembic", "bloompath.adapters", "bloompath.api", "bloompath.infra")


def _imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text())
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    return names


@pytest.mark.parametrize("path", [p for layer in INNER_LAYERS for p in (SRC / layer).rglob("*.py")], ids=str)
def test_inner_layers_do_not_import_frameworks_or_outer_layers(path):
    bad = [name for name in _imports(path) if name.startswith(FORBIDDEN)]
    assert bad == [], f"{path.relative_to(SRC)} imports {bad}"


def test_architecture_test_sees_files():
    assert any((SRC / "domain").rglob("*.py"))


@pytest.mark.parametrize("path", list((SRC / "api").rglob("*.py")), ids=str)
def test_api_depends_on_ports_not_adapters(path):
    bad = [name for name in _imports(path) if name.startswith(("bloompath.adapters", "bloompath.composition"))]
    assert bad == [], f"{path.relative_to(SRC)} imports {bad}"
