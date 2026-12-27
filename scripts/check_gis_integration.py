"""Run the complete fork and consumer suites in one headless QGIS session.

Run outside the checkout with the dependencies and evidence paths specified
in the CATG workflow. Pass the writer's src directory for source checks or
the wheel installation directory for installed checks.
"""

import os
import sys
from pathlib import Path

import pyromb
import pytest
from qgis.core import QgsApplication

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    """Keep the application alive until pytest releases all adapter fixtures."""
    expected = Path(sys.argv[1]).resolve() / "pyromb" / "__init__.py"
    if Path(pyromb.__file__).resolve() != expected:
        raise RuntimeError(f"Expected {expected}, imported {pyromb.__file__}")
    print(f"Testing {expected}", flush=True)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    # This suite runs against PyRORB main. The pinned compatibility job runs separately.
    os.environ["PYROMB_CURRENT_TRANSFER_ENGINE"] = "1"
    app = QgsApplication([], False)
    app.initQgis()
    try:
        return pytest.main(
            [
                "-o",
                "addopts=",
                "--strict-markers",
                "-q",
                "-rsx",
                "-c",
                str(ROOT / "pytest.ini"),
                str(ROOT / "tests"),
                str(ROOT / "consumer/tests/test_rorb_ge_authoring.py"),
            ],
            plugins=[RequireCoverage()],
        )
    finally:
        app.exitQgis()


class RequireCoverage:
    """Ordinary skips indicate missing dependencies or evidence in this job."""

    @pytest.hookimpl(trylast=True)
    def pytest_sessionfinish(self, session: pytest.Session) -> None:
        """Keep explicitly documented expected failures separate from skips."""
        reporter = session.config.pluginmanager.get_plugin("terminalreporter")
        if reporter is None or reporter.stats.get("skipped"):
            session.exitstatus = pytest.ExitCode.TESTS_FAILED


if __name__ == "__main__":
    sys.exit(main())
