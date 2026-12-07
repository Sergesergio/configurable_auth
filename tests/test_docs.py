import re
from pathlib import Path

from drf_spectacular.generators import SchemaGenerator

ROOT = Path(__file__).resolve().parent.parent
DOC_FILES = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]


def placeholder_free(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "{}", path)


def test_every_api_endpoint_is_described_in_the_integration_guide():
    schema = SchemaGenerator().get_schema(request=None, public=True)
    guide = placeholder_free((ROOT / "docs/integration-guide.md").read_text())

    paths = [p for p in schema["paths"] if not p.startswith(("/v1/schema", "/v1/docs"))]
    missing = [path for path in paths if placeholder_free(path) not in guide]

    assert paths, "the schema has no paths"
    assert not missing, f"endpoints missing from docs/integration-guide.md: {missing}"


def test_every_environment_variable_the_settings_read_is_documented():
    names = set()
    for settings_file in (ROOT / "config/settings").glob("*.py"):
        names |= set(re.findall(r'os\.environ\.get\(\s*"([A-Z0-9_]+)"', settings_file.read_text()))
    documented = (ROOT / ".env.example").read_text() + (ROOT / ".env.prod.example").read_text()

    missing = sorted(name for name in names if name not in documented)

    assert names, "no settings variables found"
    assert not missing, f"not documented in .env.example or .env.prod.example: {missing}"


def test_relative_links_in_the_documentation_point_to_real_files():
    broken = []
    for doc in DOC_FILES:
        for target in re.findall(r"\]\(([^)\s]+)\)", doc.read_text()):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            file_part = target.split("#")[0]
            if file_part and not (doc.parent / file_part).resolve().exists():
                broken.append(f"{doc.name} -> {target}")

    assert not broken, broken


def test_the_readme_links_to_every_document():
    readme = (ROOT / "README.md").read_text()

    missing = [doc.name for doc in sorted((ROOT / "docs").glob("*.md")) if doc.name not in readme]

    assert not missing, f"README.md does not mention: {missing}"
