"""Build the generated evidence fixtures once, so the tests pass on a fresh clone."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for entry in (ROOT, ROOT / "api", ROOT / "evidence" / "src"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))


def pytest_configure(config):
    from app.services.fixtures import ensure_all

    ensure_all()
