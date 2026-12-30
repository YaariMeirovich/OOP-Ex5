"""The documents must stay true: every link opens, and every requirement leads to a test that exists."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAGES = [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]
LINK = re.compile(r"\]\(([^)\s]+)\)")
REQUIREMENT = re.compile(r"^\| (N?FR-\d+) \|(.*)$", re.M)


def headings(page: Path) -> set[str]:
    """The names that GitHub gives to the titles of a page."""
    titles = re.findall(r"^#+ (.+)$", re.sub(r"^```.*?^```", "", page.read_text(encoding="utf-8"), flags=re.M | re.S), re.M)
    titles = [re.sub(r"\[([^]]*)\]\([^)]*\)", r"\1", title) for title in titles]
    return {re.sub(r"[^\w\- ]", "", title.strip().lower()).replace(" ", "-") for title in titles}


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.name)
def test_every_link_inside_the_project_opens(page):
    for target in LINK.findall(page.read_text(encoding="utf-8")):
        if target.startswith(("http:", "https:", "mailto:")):
            continue
        path, _, part = target.partition("#")
        file = (page.parent / path).resolve() if path else page
        assert file.exists(), target
        if part and file.suffix == ".md":
            assert part in headings(file), target


def test_every_requirement_leads_to_a_use_case_the_code_and_a_test():
    project = ROOT / "docs" / "project"
    wanted = [name for name, _ in REQUIREMENT.findall((project / "srs.md").read_text(encoding="utf-8"))]
    rows = REQUIREMENT.findall((project / "traceability.md").read_text(encoding="utf-8"))
    assert sorted(name for name, _ in rows) == sorted(wanted)
    cases = set(re.findall(r"^### (UC-\w+):", (project / "use-cases-and-components.md").read_text(encoding="utf-8"), re.M))
    for name, row in rows:
        assert set(re.findall(r"UC-\w+", row)) <= cases, name
        tests = re.findall(r"\[(\w+)\]\(\.\./\.\./(tests/[\w/]+\.py)\)", row)
        assert tests, name
        for test, file in tests:
            assert re.search(rf"^def test_{test}\(", (ROOT / file).read_text(encoding="utf-8"), re.M), (name, test)


def test_every_test_that_the_documents_name_exists():
    known = {name for file in (ROOT / "tests").rglob("test_*.py") for name in re.findall(r"^def (test_\w+)", file.read_text(encoding="utf-8"), re.M)}
    named = {name for page in PAGES for name in re.findall(r"`(test_\w+)`", page.read_text(encoding="utf-8"))}
    assert named and named <= known, named - known
