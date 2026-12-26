"""Built-in evidence fixtures: what exists, where it lives, and how to build it.

``evidence/datasets/`` is git-ignored because most of it is generated, so a fresh clone does not
contain every fixture the UI offers. The deterministic ones are rebuilt here on first use, byte
for byte. A file that already exists is never overwritten.
"""
from __future__ import annotations

import logging
import shutil
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger("trace.fixtures")

REPO_ROOT = Path(__file__).resolve().parents[3]
DATASET_DIR = REPO_ROOT / "evidence" / "datasets"
#: Used only when the repository itself is read-only (for example on a serverless host).
FALLBACK_DIR = Path(tempfile.gettempdir()) / "trace_datasets"


@dataclass(frozen=True)
class MediaFixture:
    """One raw-media fixture, with the ground truth used only to check the result."""

    media: str
    ground_truth: str | None = None
    #: Function in ``trace_evidence.dataset`` that rebuilds the files, if they can be rebuilt.
    builder: str | None = None
    #: False keeps the ground truth away from the engine and for coverage figures only.
    verify_in_engine: bool = True


MEDIA_FIXTURES: dict[str, MediaFixture] = {
    "synthetic_blob": MediaFixture(
        "blob_1337.bin", "synthetic.pdf", "write_dataset", verify_in_engine=False
    ),
    "scrambled_evidence_blob": MediaFixture(
        "TRACE_Scrambled_Evidence.bin", "TRACE_Scramble_Test_GroundTruth.pdf"
    ),
    "visible_text_blob": MediaFixture(
        "blob_visible_text.bin", "visible_text.pdf", "write_visible_dataset"
    ),
    "visible_text_missing": MediaFixture(
        "blob_visible_text_missing.bin", "visible_text.pdf", "write_visible_missing_dataset"
    ),
    "visible_text_4missing": MediaFixture(
        "blob_visible_text_4missing.bin", "visible_text.pdf", "write_visible_4missing_dataset"
    ),
    "judge_scenario_a": MediaFixture("judge_complete_shuffled.bin", "judge_groundtruth.pdf"),
    "judge_scenario_b": MediaFixture("judge_missing_fragment.bin", "judge_groundtruth.pdf"),
    "judge_scenario_c": MediaFixture("judge_corrupted_fragment.bin", "judge_groundtruth.pdf"),
    # No generator exists for this one: it is available only where the original file is present.
    "105block_one_missing": MediaFixture(
        "TRACE_105block_one_missing.bin", "reference_complete.pdf", verify_in_engine=False
    ),
}


def _find(kind: str, name: str) -> Path | None:
    for root in (DATASET_DIR, FALLBACK_DIR):
        path = root / kind / name
        if path.is_file():
            return path
    return None


def _build(builder_name: str) -> None:
    """Run a generator in a scratch directory and copy over only the files that are missing."""
    from trace_evidence import dataset

    builder: Callable[[Path], object] = getattr(dataset, builder_name)
    with tempfile.TemporaryDirectory(prefix="trace_fixture_") as scratch:
        builder(Path(scratch))
        built = [path for path in Path(scratch).rglob("*") if path.is_file()]
        for root in (DATASET_DIR, FALLBACK_DIR):
            try:
                for path in built:
                    target = root / path.relative_to(scratch)
                    if not target.exists():
                        target.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(path, target)
                return
            except OSError as exc:
                logger.warning("fixtures could not be written under %s: %s", root, exc)


def resolve(fixture_id: str) -> tuple[Path | None, Path | None]:
    """``(media, ground_truth)`` paths for a fixture, building them first when possible."""
    fixture = MEDIA_FIXTURES[fixture_id]

    def locate() -> tuple[Path | None, Path | None]:
        truth = _find("groundtruth", fixture.ground_truth) if fixture.ground_truth else None
        return _find("evidence", fixture.media), truth

    media, truth = locate()
    if fixture.builder and (media is None or truth is None):
        _build(fixture.builder)
        media, truth = locate()
    return media, truth


def is_available(fixture_id: str) -> bool:
    """True when the fixture is on disk or can be rebuilt. Non-media fixtures are committed."""
    fixture = MEDIA_FIXTURES.get(fixture_id)
    if fixture is None:
        return True
    return fixture.builder is not None or _find("evidence", fixture.media) is not None


def ensure_all() -> None:
    """Build every fixture that can be built."""
    for fixture_id, fixture in MEDIA_FIXTURES.items():
        if fixture.builder:
            resolve(fixture_id)


__all__ = ["MEDIA_FIXTURES", "MediaFixture", "ensure_all", "is_available", "resolve"]
