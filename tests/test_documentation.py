"""Check local links in the guides without requiring a network connection."""

import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "documentation"


def test_local_documentation_links() -> None:
    """Check inline file links and simple GitHub heading anchors."""
    failures = []
    for page in (ROOT / "README.md", ROOT / "AGENTS.md", *DOCS.glob("*.md"), *DOCS.glob("development/*.md")):
        for link in re.findall(r"\]\(([^)\s]+)\)", page.read_text(encoding="utf-8")):
            url = urlsplit(link)
            if url.scheme or url.netloc:
                continue
            target = (page.parent / unquote(url.path)).resolve() if url.path else page
            if not target.is_relative_to(ROOT) or not target.exists():
                failures.append((page.name, link))
            elif url.fragment and target.suffix == ".md":
                headings = re.findall(r"^#+ (.+)$", target.read_text(encoding="utf-8"), re.MULTILINE)
                anchors = {re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-") for heading in headings}
                if unquote(url.fragment) not in anchors:
                    failures.append((page.name, link))
    assert not failures, failures
