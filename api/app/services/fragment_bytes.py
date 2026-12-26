"""Real bytes and measurements for carved fragments.

Everything here is computed from the media the session actually ingested. Nothing has a default
or an estimate: a value that cannot be measured is reported as ``None``.
"""
from __future__ import annotations

import hashlib
import math
from collections import Counter
from collections.abc import Mapping
from typing import Any

#: Structural tokens worth showing, with the label the investigator sees.
_MARKERS: tuple[tuple[bytes, str], ...] = (
    (b"%PDF-", "PDF header"),
    (b"/Type /Catalog", "Catalog"),
    (b"/Type /Pages", "Pages"),
    (b"/Type /Page ", "Page"),
    (b"/Type /Font", "Font"),
    (b"endobj", "endobj"),
    (b"endstream", "endstream"),
    (b"trailer", "trailer"),
    (b"startxref", "startxref"),
    (b"%%EOF", "EOF"),
)


def shannon_entropy(data: bytes) -> float | None:
    """Shannon entropy in bits per byte, or ``None`` for no data."""
    if not data:
        return None
    total = len(data)
    return max(0.0, -sum((n / total) * math.log2(n / total) for n in Counter(data).values()))


def byte_range(record: Mapping[str, Any]) -> tuple[int, int] | None:
    """The ``[start, end)`` source range of a fragment record, when it states a usable one."""
    raw = record.get("byte_range")
    if not isinstance(raw, Mapping):
        return None
    start, end = raw.get("start"), raw.get("end")
    if isinstance(start, int) and isinstance(end, int) and 0 <= start < end:
        return start, end
    return None


def markers(data: bytes) -> list[str]:
    found = [label for token, label in _MARKERS if token in data]
    if b"xref" in data.replace(b"startxref", b""):
        found.append("xref")
    return found


def profile(record: Mapping[str, Any], media: bytes | None) -> dict[str, Any]:
    """Measure one fragment, and check its bytes against the digest in its record."""
    recorded = record.get("bytes_sha256")
    span = byte_range(record)
    result: dict[str, Any] = {
        "fragment_id": record.get("fragment_id"),
        "offset_start": span[0] if span else None,
        "offset_end": span[1] if span else None,
        "size_bytes": span[1] - span[0] if span else None,
        "recorded_sha256": recorded,
        "computed_sha256": None,
        "digest_matches": None,
        "entropy": None,
        "markers": [],
    }
    if media is None or span is None or span[1] > len(media):
        return result
    data = media[span[0] : span[1]]
    digest = hashlib.sha256(data).hexdigest()
    entropy = shannon_entropy(data)
    result.update(
        computed_sha256=digest,
        digest_matches=(digest == recorded) if recorded else None,
        entropy=round(entropy, 4) if entropy is not None else None,
        markers=markers(data),
    )
    return result
